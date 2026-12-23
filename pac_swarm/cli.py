from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from rich.console import Console

from .gates import GateError
from .graph import Settings
from .llm import LocalModel, ModelError, ReplayModel
from .local_only import LocalOnlyError, guard, verify
from .runs import PromoteError, promote, run

ROLES = ("architect", "developer", "qa")
COLOURS = {"architect": "cyan", "developer": "yellow", "qa": "magenta", "gate": "green", "model": "red"}
DEFAULT_MODEL = "qwen3-coder:30b"


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="pac-swarm", description="Turn a governance mandate into a tested Rego policy")
    sub = p.add_subparsers(dest="command", required=True)
    r = sub.add_parser("run", help="Run the swarm on one mandate")
    r.add_argument("mandate", type=Path)
    r.add_argument("--model", default=os.getenv("PAC_MODEL", DEFAULT_MODEL), help="Ollama model for all agents")
    for role in ROLES:
        r.add_argument(f"--{role}-model", help=f"Use another model for the {role} agent")
    r.add_argument("--replay", type=Path, help="Replay recorded answers instead of calling a model")
    r.add_argument("--max-rounds", type=int, default=10)
    r.add_argument("--min-mutation", type=float, default=0.8, help="Share of planted bugs the tests must catch")
    r.add_argument("--output", type=Path, default=Path("output"))
    c = sub.add_parser("check", help="Show that the model and its data stay on this machine")
    c.add_argument("--model", default=os.getenv("PAC_MODEL", DEFAULT_MODEL))
    a = sub.add_parser("promote", help="Approve a run and copy its policy into policies/")
    a.add_argument("run", type=Path)
    a.add_argument("--approved-by", required=True)
    a.add_argument("--change", required=True, help="Approved change request, e.g. CHG-00015")
    a.add_argument("--policies", type=Path, default=Path("policies"))
    return p


def show_boundary(out: Console, facts: dict) -> None:
    models = ", ".join(f"{name} ({m['size_gb']} GB)" for name, m in facts["models"].items())
    out.print("[bold green]Local only[/]")
    for line in (f"Endpoint       {facts['endpoint']} (this machine)",
                 f"Ollama cloud   off, version {facts['ollama_version']}",
                 f"Model on disk  {models}",
                 "Network        connections to any other machine are blocked for this process"):
        out.print("  " + line, markup=False, soft_wrap=True)
    out.print()


def main(argv: list[str] | None = None) -> int:
    args, out = parser().parse_args(argv), Console(highlight=False)

    def event(who: str, what: str) -> None:
        out.print(f"[bold {COLOURS[who]}]{who:>10}[/]  ", end="")
        out.print(what, markup=False, soft_wrap=True)

    guard.start()
    try:
        if args.command == "check":
            show_boundary(out, verify({LocalModel(args.model).name}))
            return 0
        if args.command == "promote":
            target = promote(args.run, args.policies, args.approved_by, args.change)
            out.print(f"Promoted to {target}", markup=False)
            return 0
        if args.replay:
            replay = ReplayModel(args.replay)
            models = {role: replay for role in ROLES}
            out.print("[bold]Replay:[/] the agents' answers are recorded. OPA runs for real.")
        else:
            models = {role: LocalModel(getattr(args, f"{role}_model") or args.model) for role in ROLES}
            show_boundary(out, verify({m.name for m in models.values()}))
        folder = run(args.mandate, models, Settings(max_rounds=args.max_rounds, min_mutation=args.min_mutation), args.output, event)
        status = json.loads((folder / "evidence.json").read_text())["status"]
        out.print(f"\n{status}: {folder}/report.md", markup=False, soft_wrap=True)
        return {"ready_for_review": 0, "needs_human": 2}.get(status, 1)
    except (GateError, LocalOnlyError, ModelError, PromoteError, OSError, ValueError) as exc:
        out.print("[bold red]Error[/] ", end="")
        out.print(str(exc), markup=False)
        return 1
