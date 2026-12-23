"""Deterministic checks. No model decides whether a policy passes: OPA does."""
from __future__ import annotations

import itertools
import json
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from .models import Case, Mandate, QACase, SetField, Spec

# Generated code must be a pure function of its input, so anything that reaches
# the network, the host, or the clock is removed from OPA before it compiles.
BLOCKED_BUILTINS = {
    "http.send", "net.lookup_ip_addr", "opa.runtime", "rego.parse_module",
    "time.now_ns", "rand.intn", "uuid.rfc4122", "trace", "print",
}


class GateError(RuntimeError):
    pass


@dataclass
class Suite:
    """Tests by origin. Agents may only change the `qa` part."""

    acceptance: list[Case]
    automatic: list[QACase]
    qa: list[QACase] = field(default_factory=list)

    def named(self) -> dict[str, Case]:
        out: dict[str, Case] = {}
        for origin, cases in (("acceptance", self.acceptance), ("automatic", self.automatic), ("qa", self.qa)):
            for case in cases:
                name = base = f"test_{origin}_{case.slug()}"
                n = 2
                while name in out:
                    name, n = f"{base}_{n}", n + 1
                out[name] = case
        return out


@dataclass
class Result:
    stage: str  # compile | tests | mutation | passed
    detail: str = ""
    failures: list[str] = field(default_factory=list)
    total: int = 0
    mutants: int = 0
    killed: int = 0
    survivors: list[str] = field(default_factory=list)
    witnesses: list[Case] = field(default_factory=list)  # resources that expose the survivors
    harmless: list[str] = field(default_factory=list)  # changes that alter no verdict, not counted

    @property
    def score(self) -> float:
        return self.killed / self.mutants if self.mutants else 1.0


def opa(*args: str) -> subprocess.CompletedProcess[str]:
    if not shutil.which("opa"):
        raise GateError("opa is not on your PATH. On a Mac: brew install opa conftest")
    try:
        return subprocess.run(["opa", *args], capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired as exc:
        raise GateError(f"opa {args[0]} timed out") from exc


@lru_cache(maxsize=1)
def capabilities() -> str:
    caps = json.loads(opa("capabilities", "--current").stdout)
    caps["builtins"] = [b for b in caps["builtins"] if b["name"] not in BLOCKED_BUILTINS]
    caps["allow_net"] = []
    return json.dumps(caps)


def is_number(value: object) -> bool:
    """True for 3 and for "3", because config files often hold numbers as text."""
    if isinstance(value, bool):
        return False
    try:
        float(value)  # type: ignore[arg-type]
        return True
    except (TypeError, ValueError):
        return False


def value_at(doc: object, path: list[str]) -> object:
    for key in path:
        if not isinstance(doc, dict):
            return None
        doc = doc.get(key)
    return doc


def automatic_cases(mandate: Mandate, spec: Spec) -> list[QACase]:
    """Cases nobody has to remember. No agent can change them."""
    base = mandate.compliant_example
    cases = []
    required = [path for rule in spec.rules for path in rule.required_fields]
    for i, path in enumerate(required):
        changed = Case(name="x", expect="block", remove=[path]).build(base)
        # Any rule may block it, because two rules can read the same field.
        if path not in required[:i] and changed != base:
            name = f"missing {' '.join(path)}"
            cases.append(QACase(name=name, expect="block", remove=[path]))
            # Required means required, also where an exception allows something else.
            for ok in mandate.acceptance:
                if ok.expect == "allow" and ok.paths():
                    cases.append(QACase(name=f"{name} in {ok.name}", expect="block",
                                        set=[s for s in ok.set if s.path != path], remove=[*ok.remove, path]))
    # Text in a number field is never valid. In Rego, to_number("abc") is undefined, so a
    # comparison with it silently does not match and the resource would be allowed.
    read = [path for rule in spec.rules for path in rule.fields]
    for i, path in enumerate(read):
        if path not in read[:i] and is_number(value_at(base, path)):
            # Also where an exception allows another value: it allows another number, not any text.
            for ok in [None, *(c for c in mandate.acceptance if c.expect == "allow" and c.paths())]:
                where = " ".join(path) + (f" in {ok.name}" if ok else "")
                rest = [s for s in ok.set if s.path != path] if ok else []
                removed = [p for p in ok.remove if p != path] if ok else []
                for label, text in (("text", "abc"), ("nothing", "")):
                    cases.append(QACase(name=f"{label} instead of a number in {where}", expect="block",
                                        set=[*rest, SetField(path=path, value=text)], remove=removed))
                cases.append(QACase(name=f"null instead of a number in {where}", expect="block",
                                    set=rest, remove=removed, null=[path]))
    # The same violations in another kind of resource are none of this policy's business.
    for broken in [*mandate.acceptance, *cases]:
        if broken.expect == "block":
            cases = [*cases, QACase(
                name=f"other kinds are ignored in {broken.name}", expect="allow", remove=broken.remove, null=broken.null,
                set=[*broken.set, SetField(path=["kind"], value="SomethingElse")],
            )]
    return cases


def render_tests(mandate: Mandate, suite: Suite) -> str:
    lines = [f"package {mandate.package}_test", "", "import rego.v1", "", f"import data.{mandate.package} as policy", ""]
    for name, case in suite.named().items():
        doc = json.dumps(case.build(mandate.compliant_example), indent="\t")
        if case.why:
            lines.append("# " + " ".join(case.why.split()))
        lines.append(f"{name} if {{")
        rule = getattr(case, "rule", "")
        if case.expect == "allow":
            lines.append(f"\tcount(policy.deny) == 0 with input as {doc}".replace("\n", "\n\t"))
        elif rule:
            lines.append(f"\tsome msg in policy.deny with input as {doc}".replace("\n", "\n\t"))
            lines.append(f'\tstartswith(msg, "[{rule}]")')
        else:
            lines.append(f"\tcount(policy.deny) > 0 with input as {doc}".replace("\n", "\n\t"))
        lines += ["}", ""]
    return "\n".join(lines)


HINTS = [
    ("var undefined is unsafe", "Rego has no value called undefined. To test for a missing field write: not input.a.b"),
    ("re_match", "re_match no longer exists. Write: regex.match(pattern, value)"),
    ("is unsafe", "A variable is used before it has a value. Assign it with := in the same body first."),
    ("`if` keyword is required", "Write every rule as: deny contains msg if { ... }"),
    ("unexpected , token", "A message with %v needs sprintf: msg := sprintf(\"... %v ...\", [value])"),
    ("import future.keywords.or", "Rego has no 'or'. Write one helper rule for the valid state, and use: not helper"),
    ("rego_recursion_error", "A rule must not have the name of a built-in function, such as is_number, "
                             "or use itself. Delete that rule and call the built-in directly."),
    ("undefined function", "This function does not exist or is not allowed here. Use another way."),
]


def explain(error: str, rego: str) -> str:
    """OPA's messages are written for people who know Rego. Add the line and what to do."""
    lines, out = rego.splitlines(), []
    for message in error.splitlines():
        out.append(message)
        at = re.search(r"policy\.rego:(\d+)", message)
        if at and 0 < int(at.group(1)) <= len(lines):
            out.append(f"  The line is: {lines[int(at.group(1)) - 1].strip()}")
        hint = next((h for sign, h in HINTS if sign in message), "")
        if hint:
            out.append(f"  How to fix it: {hint}")
    return "\n".join(out)


def check_policy(mandate: Mandate, spec: Spec, rego: str) -> str:
    """Return a problem description, or an empty string when the policy is well formed."""
    code = strip_comments(rego)
    if not re.search(rf"^package {re.escape(mandate.package)}\s*$", code, re.M):
        return f"The file must start with: package {mandate.package}"
    missing = [r.id for r in spec.rules if f"[{r.id}]" not in rego]
    if missing:
        return "No deny message starts with: " + ", ".join(f"[{m}]" for m in missing)
    with tempfile.TemporaryDirectory() as tmp:
        policy, caps = Path(tmp, "policy.rego"), Path(tmp, "capabilities.json")
        policy.write_text(rego)
        caps.write_text(capabilities())
        done = opa("check", "--strict", "--v1-compatible", "--capabilities", str(caps), str(policy))
        if done.returncode:
            return explain((done.stderr or done.stdout).replace(tmp + "/", "").strip(), rego)
        parsed = json.loads(opa("parse", "--format", "json", "--v1-compatible", str(policy)).stdout)
    denies = [r for r in parsed.get("rules", []) if r["head"].get("name") == "deny" or
              [p.get("value") for p in r["head"].get("ref", [])] == ["deny"]]
    if not denies or any("key" not in r["head"] for r in denies):
        return "Every decision must have the form: deny contains msg if { ... }"
    return ""


def run_tests(mandate: Mandate, suite: Suite, rego: str) -> dict[str, bool] | None:
    """Test name -> passed. None when OPA cannot run the suite at all."""
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp, "policy.rego").write_text(rego)
        Path(tmp, "policy_test.rego").write_text(render_tests(mandate, suite))
        Path(tmp, "caps").mkdir()
        caps = Path(tmp, "caps", "capabilities.json")
        caps.write_text(capabilities())
        done = opa("test", "--format", "json", "--v1-compatible", "--capabilities", str(caps),
                   str(Path(tmp, "policy.rego")), str(Path(tmp, "policy_test.rego")))
    try:
        rows = json.loads(done.stdout)
    except json.JSONDecodeError:
        return None
    if not isinstance(rows, list):
        return None
    outcome = {r["name"]: not (r.get("fail") or r.get("error")) for r in rows}
    # A test that OPA did not report is a failure, never a silent pass.
    return {name: outcome.get(name, False) for name in suite.named()}


def strip_comments(rego: str) -> str:
    return "\n".join("" if line.lstrip().startswith("#") else line for line in rego.splitlines())


SWAPS = [("==", "!="), ("!=", "=="), (">=", ">"), ("<=", "<"), (">", ">="), ("<", "<=")]


def mutate(rego: str) -> list[tuple[str, str]]:
    """Small deliberate bugs. A good test suite notices every one of them."""
    lines, out = rego.splitlines(), []

    def add(i: int, new: str, note: str) -> None:
        if new != lines[i]:
            changed = lines[:i] + [new] + lines[i + 1:]
            out.append((f"line {i + 1}: {note}: {lines[i].strip()}", "\n".join(changed) + "\n"))

    for i, line in enumerate(lines):
        body = line.strip()
        if not body or body.startswith(("#", "package", "import", "msg :=")):
            continue
        # Look only outside strings, so messages and keys are never mutated.
        spans = [m.span() for m in re.finditer(r'"(?:\\.|[^"\\])*"|`[^`]*`', line)]
        outside = lambda pos: not any(a <= pos < b for a, b in spans)
        for m in re.finditer(r"==|!=|>=|<=|(?<![:=!<>])[<>](?!=)", line):
            if outside(m.start()):
                new = dict(SWAPS)[m.group()]
                add(i, line[:m.start()] + new + line[m.end():], f"{m.group()} became {new}")
        for m in re.finditer(r"(?<![\w.\[])\d+(?![\w.\]])", line):
            if outside(m.start()):
                add(i, line[:m.start()] + str(int(m.group()) + 1) + line[m.end():], "number raised by 1")
        m = re.match(r"(\s*)not (.+)", line)
        if m:
            add(i, m.group(1) + m.group(2), "'not' removed")
        if line[:1].isspace() and not body.endswith(("{", "[", "(", ",")) and body[0] not in "}])" and ":=" not in body:
            add(i, "", "condition removed")
    return out


MAX_PROBES = 4000


def variants(value: object, base: object) -> list[object]:
    """Values close to `value`, where a wrong comparison or pattern shows itself."""
    out: list[object] = [value]
    if is_number(value):
        near = [int(float(value)) + d for d in (-1, 0, 1)]  # type: ignore[arg-type]
        out += [str(n) for n in near] if isinstance(base, str) else near
    elif isinstance(value, str) and value:
        out += [value[:-1], value + "0", value + "x", "x" + value, value.swapcase(), value[:-1] + "x"]
    return out


def probes(mandate: Mandate, spec: Spec, suite: Suite, rego: str) -> list[Case]:
    """Many resources around the interesting values, those with the fewest changes first."""
    base = mandate.compliant_example
    cases = [*suite.acceptance, *suite.automatic, *suite.qa]
    catalogue = mandate.catalogue()
    # Not only the fields the Architect listed: it can forget one that only an exception uses.
    used = [p for c in cases for p in c.paths()] + [p for rule in spec.rules for p in rule.fields]
    leaves = [p for p in used if p != ["kind"] and not any(q[:len(p)] == p and q != p for q in catalogue)]
    options: list[list[tuple[str, list[str], object]]] = []
    for path in {tuple(p): p for p in leaves}.values():
        now = value_at(base, path)
        seen = [s.value for c in cases for s in c.set if s.path == path]
        if now is not None:
            seen.append(now)
        if is_number(now):
            seen += [int(n) for n in re.findall(r"(?<![\w.\[{])\d+(?![\w.\]}])", strip_comments(rego))]
        values: list[object] = []
        for value in [v for s in seen for v in variants(s, now)] + ["abc", ""]:
            # Compare with the type, because in Python 1 == True and in Rego "6" is not 6.
            if value != now and (type(value), value) not in [(type(v), v) for v in values]:
                values.append(value)
        options.append([("set", path, v) for v in values] + ([("remove", path, None)] if now is not None else []))
    found = [Case(name="probe", expect="block", set=c.set, remove=c.remove, null=c.null) for c in cases]
    other = SetField(path=["kind"], value="SomethingElse")
    found += [Case(name="probe", expect="block", set=[s for s in c.set if s.path != ["kind"]] + [other], remove=c.remove,
                   null=c.null)
              for c in cases]
    for size in range(1, min(3, len(options)) + 1):
        for group in itertools.combinations(options, size):
            for picks in itertools.product(*group):
                if len(found) >= MAX_PROBES:
                    return found
                found.append(Case(
                    name="probe", expect="block",
                    set=[SetField(path=p, value=v) for kind, p, v in picks if kind == "set"],
                    remove=[p for kind, p, _ in picks if kind == "remove"]))
    return found


def verdicts(mandate: Mandate, rego: str, docs: list[dict]) -> list[frozenset[str]] | None:
    """The rules that block each resource. None when OPA cannot evaluate the policy."""
    query = f"[ids | some doc in data.probes; ids := {{m | some m in data.{mandate.package}.deny with input as doc}}]"
    with tempfile.TemporaryDirectory() as tmp:
        policy, data = Path(tmp, "policy.rego"), Path(tmp, "probes.json")
        policy.write_text(rego)
        data.write_text(json.dumps({"probes": docs}))
        done = opa("eval", "--v1-compatible", "--format", "json", "-d", str(policy), "-d", str(data), query)
    try:
        rows = json.loads(done.stdout)["result"][0]["expressions"][0]["value"]
    except (json.JSONDecodeError, KeyError, IndexError):
        return None
    # The rule ids count, not the wording: a changed number in a message changes no verdict.
    return [frozenset(m.split("]")[0] for m in row) for row in rows]


def evaluate(mandate: Mandate, spec: Spec, suite: Suite, rego: str, threshold: float) -> Result:
    problem = check_policy(mandate, spec, rego)
    if problem:
        return Result("compile", detail=problem)
    outcome = run_tests(mandate, suite, rego)
    if outcome is None:
        return Result("compile", detail="OPA could not evaluate the policy against the test suite.")
    failures = [n for n, ok in outcome.items() if not ok]
    if failures:
        return Result("tests", failures=failures, total=len(outcome))
    mutants = killed = 0
    survivors, witnesses, harmless = [], [], []
    tried: list[Case] = []
    normal: list[frozenset[str]] | None = None
    for note, code in mutate(rego):
        verdict = run_tests(mandate, suite, code)
        if verdict is None:  # the mutant does not compile, so it proves nothing
            continue
        if not all(verdict.values()):
            mutants, killed = mutants + 1, killed + 1
            continue
        if not tried:
            tried = probes(mandate, spec, suite, rego)
            docs = [c.build(mandate.compliant_example) for c in tried]
            normal = verdicts(mandate, rego, docs)
        changed = verdicts(mandate, code, docs)
        if normal is not None and changed == normal:
            harmless.append(note)
            continue
        mutants += 1
        survivors.append(note)
        if normal is not None and changed is not None:
            witness = next(c for c, a, b in zip(tried, normal, changed) if a != b)
            if witness not in witnesses:
                witnesses.append(witness)
    result = Result("passed", total=len(outcome), mutants=mutants, killed=killed, survivors=survivors,
                    witnesses=witnesses, harmless=harmless)
    if result.score < threshold:
        result.stage = "mutation"
    return result


def formatted(rego: str) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp, "p.rego")
        path.write_text(rego)
        done = opa("fmt", "--v1-compatible", str(path))
    return done.stdout if done.returncode == 0 and done.stdout else rego
