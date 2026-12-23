"""Run a mandate, write the evidence, and promote an approved policy."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

from .gates import Suite, evaluate, formatted, render_tests
from .graph import Settings, build
from .llm import ChatModel, Desk, LocalModel, ModelError
from .local_only import LocalOnlyError, guard, verify
from .models import Case, Mandate, QACase, Spec


class PromoteError(RuntimeError):
    pass


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def run(mandate_path: Path, models: dict[str, ChatModel], settings: Settings, output: Path, on_event=None) -> Path:
    mandate = Mandate.load(mandate_path)
    folder = output / f"{mandate.id}-{datetime.now(timezone.utc):%Y%m%dT%H%M%S%f}"
    folder.mkdir(parents=True)
    shutil.copy(mandate_path, folder / "mandate.yaml")
    events: list[dict[str, str]] = []

    def log(who: str, what: str) -> None:
        events.append({"at": now(), "who": who, "what": what})
        if on_event:
            on_event(who, what)

    guard.start()
    guard.blocked.clear()
    local = {m.name for m in models.values() if isinstance(m, LocalModel)}
    boundary: dict = {}
    state: dict = {}
    error = ""
    desk = Desk(models, folder / "transcript.jsonl")
    try:
        if local:
            verify(local)
        graph = build(mandate, desk, settings, log)
        for step in graph.stream({}, {"recursion_limit": 200}, stream_mode="values"):
            state = step
        if local:  # again, in case a setting changed during the run
            boundary = verify(local)
    except (LocalOnlyError, ModelError) as exc:
        error = str(exc)
        log("model", error)

    status = "failed" if error else state.get("status", "failed")
    boundary["blocked_connections"] = list(guard.blocked)
    if "rego" in state:
        (folder / "policy.rego").write_text(state["rego"])
    if "suite" in state:
        suite: Suite = state["suite"]
        (folder / "policy_test.rego").write_text(formatted(render_tests(mandate, suite)))
        (folder / "suite.json").write_text(json.dumps(
            {k: [c.model_dump() for c in getattr(suite, k)] for k in ("acceptance", "automatic", "qa")}, indent=2))
    if "spec" in state:
        (folder / "spec.json").write_text(state["spec"].model_dump_json(indent=2))
    result = state.get("result")
    evidence = {
        "mandate": mandate.id,
        "status": status,
        "error": error,
        "models": {role: m.label for role, m in models.items()},
        "data_boundary": boundary,
        "rounds": state.get("rounds", 0),
        "tests": result.total if result else 0,
        "planted_bugs": result.mutants if result else 0,
        "planted_bugs_caught": result.killed if result else 0,
        "planted_bugs_missed": result.survivors if result else [],
        "harmless_changes_not_counted": result.harmless if result else [],
        "min_mutation": settings.min_mutation,
        "assumptions": state["spec"].assumptions if "spec" in state else [],
        "withdrawn_tests": state.get("withdrawn", []),
        "sha256": {n: digest(folder / n) for n in ("mandate.yaml", "spec.json", "suite.json", "policy.rego", "policy_test.rego")
                   if (folder / n).exists()},
        "events": events,
    }
    (folder / "evidence.json").write_text(json.dumps(evidence, indent=2))
    (folder / "report.md").write_text(report(mandate, evidence))
    return folder


def boundary_line(facts: dict) -> str:
    if not facts.get("ollama_cloud_disabled"):
        return "no model run was verified"
    return (f"{facts['endpoint']}, Ollama cloud off before and after the run, "
            f"{len(facts['blocked_connections'])} outside connections attempted and blocked")


def report(mandate: Mandate, ev: dict) -> str:
    lines = [f"# {mandate.title}", "", f"Status: **{ev['status']}**", "",
             f"- Mandate: `{mandate.id}`, owned by {mandate.owner}",
             "- Models: " + ", ".join(f"{k} `{v}`" for k, v in ev["models"].items()),
             "- Data boundary: " + boundary_line(ev["data_boundary"]),
             f"- Rounds: {ev['rounds']}", f"- Tests in the last run: {ev['tests']}",
             f"- Planted bugs caught: {ev['planted_bugs_caught']} of {ev['planted_bugs']}", ""]
    for title, items in (("Assumptions to confirm", ev["assumptions"]),
                         ("Planted bugs no test noticed", ev["planted_bugs_missed"]),
                         ("Planted changes that alter no verdict, so they were not counted", ev["harmless_changes_not_counted"]),
                         ("Tests QA withdrew", [f"`{w['test']}`: {w['reason']}" for w in ev["withdrawn_tests"]])):
        if items:
            lines += [f"## {title}", ""] + [f"- {i}" for i in items] + [""]
    lines += ["## What happened", ""] + [f"1. **{e['who']}**: {e['what']}" for e in ev["events"]]
    return "\n".join(lines) + "\n"


def promote(folder: Path, policies: Path, approved_by: str, change: str) -> Path:
    """Copy a reviewed policy into the enforced folder. Only a person runs this."""
    if not approved_by.strip():
        raise PromoteError("Name the person who reviewed the policy")
    if not re.fullmatch(r"CHG-?\d{5,}", change):
        raise PromoteError("The change request must look like CHG-00015")
    evidence = json.loads((folder / "evidence.json").read_text())
    if evidence["status"] != "ready_for_review":
        raise PromoteError(f"This run ended as {evidence['status']}, so it cannot be promoted")
    if any(label.startswith("replay:") for label in evidence["models"].values()):
        raise PromoteError("This run replayed recorded answers. Promote a run made with a real model")
    if not evidence["data_boundary"].get("ollama_cloud_disabled"):
        raise PromoteError("This run was not verified as local only")
    for name, expected in evidence["sha256"].items():
        if digest(folder / name) != expected:
            raise PromoteError(f"{name} changed after the run. Run the swarm again")
    mandate = Mandate.load(folder / "mandate.yaml")
    spec = Spec.model_validate_json((folder / "spec.json").read_text())
    raw = json.loads((folder / "suite.json").read_text())
    suite = Suite([Case(**c) for c in raw["acceptance"]], [QACase(**c) for c in raw["automatic"]],
                  [QACase(**c) for c in raw["qa"]])
    result = evaluate(mandate, spec, suite, (folder / "policy.rego").read_text(), evidence["min_mutation"])
    if result.stage != "passed":
        raise PromoteError("The policy no longer passes its gates with the installed OPA version")
    target = policies / mandate.id
    target.mkdir(parents=True, exist_ok=True)
    for name in ("policy.rego", "policy_test.rego", "report.md"):
        shutil.copy(folder / name, target / name)
    record = {"mandate": mandate.id, "run": folder.name, "approved_by": approved_by, "change_request": change,
              "promoted_at": now(), "models": evidence["models"],
              "data_boundary": evidence["data_boundary"], "sha256": evidence["sha256"]}
    (target / "approval.json").write_text(json.dumps(record, indent=2) + "\n")
    return target
