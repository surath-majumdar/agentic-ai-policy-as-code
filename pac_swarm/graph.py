"""The swarm: who works when, and what sends work back."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Callable, TypedDict

from langgraph.graph import END, START, StateGraph

from . import prompts
from .gates import Result, Suite, automatic_cases, evaluate, formatted
from .llm import Desk, strip_fence
from .models import Case, Mandate, QACase, Rule, SecondOpinion, Spec, SpecDraft, TestPlan


@dataclass(kw_only=True)  # by name only: two of these numbers were once swapped
class Settings:
    max_rounds: int = 10
    max_spec_revisions: int = 2
    min_mutation: float = 0.8


class State(TypedDict, total=False):
    spec: Spec
    suite: Suite
    rego: str
    result: Result | None
    feedback: str
    rounds: int
    stuck: bool  # the last two rounds failed in the same way
    fixed_failures: int  # rounds in a row in which a test failed that agents cannot change
    spec_revisions: int
    strengthened: bool  # QA has already answered unnoticed bugs once
    withdrawn: list[dict[str, Any]]
    status: str


Log = Callable[[str, str], None]


def signature(result: Result | None) -> tuple:
    """What failed, without line numbers, to notice when nothing changes."""
    if result is None:
        return ()
    errors = [line for line in result.detail.splitlines() if "_error" in line] or [result.detail]
    return result.stage, tuple(re.sub(r"\d+", "", e) for e in errors), tuple(result.failures)


def show(value: Any) -> str:
    return json.dumps(value, indent=2)


def build(mandate: Mandate, desk: Desk, settings: Settings, log: Log):
    catalogue = mandate.catalogue()
    present = [p for p in catalogue if p not in mandate.optional_fields]
    context = (
        f"Mandate {mandate.id}: {mandate.title}\n{mandate.statement.strip()}\n\n"
        f"Compliant resource:\n{show(mandate.compliant_example)}\n\nField list:\n"
        + "\n".join(json.dumps(p) for p in catalogue)
    )

    def spec_text(spec: Spec) -> str:
        return show(spec.model_dump())

    def check_spec(draft: SpecDraft) -> None:
        for rule in draft.rules:
            for path in rule.fields + rule.required_fields:
                if path not in catalogue:
                    raise ValueError(f"{path} is not in the field list")

    def problem(case: QACase, ids: set[str]) -> str:
        unknown = [p for p in case.paths() if p not in catalogue]
        if unknown:
            return f"case {case.name!r}: {unknown[0]} is not in the field list"
        if case.expect == "block" and case.rule not in ids:
            return f"case {case.name!r}: rule must be one of {sorted(ids)}"
        if case.expect == "block" and case.build(mandate.compliant_example) == mandate.compliant_example:
            return f"case {case.name!r} changes nothing, so it cannot be blocked"
        return ""

    def ask_for_tests(system: str, user: str, spec: Spec, needs: set[str]) -> list[QACase]:
        """Keep the usable cases. One bad case does not cost QA the whole plan."""
        ids = {r.id for r in spec.rules}

        def usable(plan: TestPlan) -> list[QACase]:
            return [c for c in (d.case() for d in plan.cases) if not problem(c, ids)]

        def check(plan: TestPlan) -> None:
            if not usable(plan) or not needs <= {c.expect for c in usable(plan)}:
                found = [p for p in (problem(d.case(), ids) for d in plan.cases) if p]
                raise ValueError("\n".join(found) or f"include cases for: {sorted(needs)}")

        plan = desk.structured("qa", system, user, TestPlan, check)
        cases = usable(plan)
        if len(cases) < len(plan.cases):
            log("qa", f"{len(plan.cases) - len(cases)} unusable test(s) were left out")
        return cases

    # --- agents -------------------------------------------------------------

    def architect(state: State) -> State:
        revising = "spec" in state
        system, user = prompts.ARCHITECT, context
        if revising:
            system += prompts.ARCHITECT_REVISE
            user += f"\n\nYour specification:\n{spec_text(state['spec'])}\n\nCases it breaks:\n{state['feedback']}"
        spec = to_spec(desk.structured("architect", system, user, SpecDraft, check_spec))
        rules = spec.rules
        log("architect", f"{'Corrected the specification:' if revising else 'Specified'} {len(rules)} rule(s): "
                         + "; ".join(f"{r.id} {r.title}" for r in rules))
        if revising:
            return {"spec": spec, "feedback": "", "result": None, "fixed_failures": 0, "spec_revisions": state["spec_revisions"] + 1}
        return {"spec": spec, "rounds": 0, "withdrawn": [], "fixed_failures": 0, "spec_revisions": 0}

    def to_spec(draft: SpecDraft) -> Spec:
        rules = []
        for i, rule in enumerate(draft.rules, 1):
            # An optional field cannot be required, whatever the model says.
            rule.required_fields = [p for p in rule.required_fields if p in present]
            rules.append(Rule(id=f"{mandate.prefix}-{i}", **rule.model_dump()))
        return Spec(summary=draft.summary, rules=rules, assumptions=draft.assumptions)

    def qa_design(state: State) -> State:
        spec = state["spec"]
        user = f"{context}\n\nSpecification:\n{spec_text(spec)}"
        cases = ask_for_tests(prompts.QA_DESIGN, user, spec, {"block", "allow"})
        suite = Suite(mandate.acceptance, automatic_cases(mandate, spec), cases)
        log("qa", f"Designed {len(cases)} tests from the spec, without seeing a policy "
                  f"(+{len(suite.automatic)} automatic, +{len(suite.acceptance)} from the mandate owner)")
        return {"suite": suite}

    def developer(state: State) -> State:
        user = f"Package line: package {mandate.package}\n\nSpecification:\n{spec_text(state['spec'])}"
        user += f"\n\nCompliant resource:\n{show(mandate.compliant_example)}"
        feedback, stuck = state.get("feedback"), state.get("stuck", False)
        if feedback and stuck:
            # Seeing the same wrong policy again makes a model repeat it, so leave it out.
            user += f"\n\nEarlier attempts kept failing for this reason. Write the policy in a different way.\n{feedback}"
        elif feedback:
            user += f"\n\nYour previous policy:\n```rego\n{state['rego']}\n```\n\nIt was rejected:\n{feedback}"
        answer = strip_fence(desk.text("developer", prompts.DEVELOPER, user, temperature=0.7 if stuck else 0))
        log("developer", "Started over, because the last two attempts failed the same way" if feedback and stuck
            else "Revised the policy" if feedback else "Wrote the policy")
        return {"rego": formatted(answer + "\n"), "feedback": ""}

    def gates(state: State) -> State:
        result = evaluate(mandate, state["spec"], state["suite"], state["rego"], settings.min_mutation)
        if result.stage == "compile":
            lines = result.detail.splitlines()
            first = next((line for line in lines if "_error" in line), lines[0])
            log("gate", f"Rejected before testing: {first}")
            feedback = result.detail
        elif result.stage == "tests":
            log("gate", f"{len(result.failures)} of {result.total} tests failed: " + ", ".join(result.failures))
            feedback = failing_cases(state["suite"], result.failures)
        else:
            log("gate", f"All {result.total} tests pass. {result.killed} of {result.mutants} planted bugs caught"
                        + (f" ({len(result.harmless)} harmless ones not counted)" if result.harmless else ""))
            feedback = ""
        fixed = any(not n.startswith("test_qa_") for n in result.failures)
        return {"result": result, "feedback": feedback, "rounds": state["rounds"] + 1,
                "stuck": bool(feedback) and signature(result) == signature(state.get("result")),
                "fixed_failures": state["fixed_failures"] + 1 if fixed else 0}

    def failing_cases(suite: Suite, names: list[str]) -> str:
        named = suite.named()
        return "\n\n".join(
            f"{name}: expected {named[name].expect}"
            + (f" by {named[name].rule}" if getattr(named[name], "rule", "") else "")
            + f", for input:\n{show(named[name].build(mandate.compliant_example))}"
            for name in names
        )

    def qa_triage(state: State) -> State:
        """Judge each disputed resource afresh. QA sees neither its old verdict nor the policy,
        because a model that sees both tends to defend the test it wrote."""
        spec, suite = state["spec"], state["suite"]
        named, wrong, right = suite.named(), [], []
        relabelled: dict[int, QACase] = {}
        for name in state["result"].failures:
            case = named[name]
            opinion = judge(spec, case)
            if opinion.verdict != case.expect:
                wrong.append(name)
            elif case.expect == "block" and case.rule not in opinion.violated:
                # The verdict is right but the test waits for the wrong rule. It still has to block.
                relabelled[id(case)] = case.model_copy(update={"rule": opinion.violated[0]})
                log("qa", f"Corrected the rule in its own test from {case.rule} to {opinion.violated[0]}: {name}")
            else:
                right.append(name)
        update: State = {}
        drop = [id(named[n]) for n in wrong]
        kept = [relabelled.get(id(c), c) for c in suite.qa if id(c) not in drop]
        if relabelled:
            update["suite"] = Suite(suite.acceptance, suite.automatic, kept)
        if wrong:
            log("qa", f"Withdrew {len(wrong)} of its own tests after a second look at the spec: " + ", ".join(wrong))
            update["suite"] = Suite(suite.acceptance, suite.automatic, kept)
            update["withdrawn"] = state["withdrawn"] + [
                {"test": n, "case": named[n].model_dump(),
                 "reason": f"a second look at the spec says {'allow' if named[n].expect == 'block' else 'block'}"}
                for n in wrong]
        if right:
            log("qa", f"Confirmed {len(right)} test(s), so the policy is wrong: " + ", ".join(right))
        update["feedback"] = failing_cases(suite, right)
        return update

    def check_opinion(spec: Spec):
        def check(opinion: SecondOpinion) -> None:
            if {c.rule for c in opinion.checks} != {r.id for r in spec.rules}:
                raise ValueError(f"checks must cover exactly these rules: {[r.id for r in spec.rules]}")
        return check

    def qa_strengthen(state: State) -> State:
        """The program finds a resource where an unnoticed bug would change the verdict. QA
        decides the right verdict from the spec, without seeing the policy or the bug."""
        spec, suite, result = state["spec"], state["suite"], state["result"]
        cases = []
        for witness in result.witnesses:
            if any(s.path == ["kind"] for s in witness.set):
                # The spec doesn't speak about other kinds. They are never this policy's business.
                cases.append(QACase(name="planted bug in another kind", expect="allow", set=witness.set,
                                    remove=witness.remove, null=witness.null))
                continue
            opinion = judge(spec, witness)
            changes = [f"{s.path[-1]} {s.value!r}" for s in witness.set] + [f"no {p[-1]}" for p in witness.remove]
            changes += [f"{p[-1]} null" for p in witness.null]
            cases.append(QACase(name="planted bug " + ", ".join(changes or ["unchanged"]), expect=opinion.verdict,
                                rule=(opinion.violated or [""])[0], set=witness.set, remove=witness.remove, null=witness.null))
        log("qa", f"Judged {len(cases)} resource(s) that expose {len(result.survivors)} unnoticed bug(s), "
                  "and added them as tests")
        return {"suite": Suite(suite.acceptance, suite.automatic, suite.qa + cases), "strengthened": True}

    def judge(spec: Spec, case: Case) -> SecondOpinion:
        user = f"Specification:\n{spec_text(spec)}\n\nResource:\n{show(case.build(mandate.compliant_example))}"
        return desk.structured("qa", prompts.QA_SECOND_OPINION, user, SecondOpinion, check_opinion(spec))

    def ready(state: State) -> State:
        log("gate", "Ready for human review")
        return {"status": "ready_for_review"}

    def escalate(state: State) -> State:
        log("gate", f"Stopped after {state['rounds']} rounds. A person has to look at this")
        return {"status": "needs_human"}

    # --- routing ------------------------------------------------------------

    def after_gates(state: State) -> str:
        result = state["result"]
        # QA always gets one chance to cover unnoticed bugs, also when the score is good enough.
        if result.stage == "passed" and (not result.survivors or state.get("strengthened")
                                         or state["rounds"] >= settings.max_rounds):
            return "ready"
        if state["rounds"] >= settings.max_rounds:
            return "escalate"
        if result.stage == "compile":
            return "developer"
        if result.stage in ("passed", "mutation"):
            return "qa_strengthen"
        # These cases are always right. If the Developer cannot satisfy them on the second try, the specification is probably wrong, so the Architect corrects it.
        if state["fixed_failures"] >= 2 and state["spec_revisions"] < settings.max_spec_revisions:
            return "architect"
        if any(not n.startswith("test_qa_") for n in result.failures):
            return "developer"
        return "qa_triage"

    def after_triage(state: State) -> str:
        return "developer" if state["feedback"] else "gates"

    graph = StateGraph(State)
    for node in (architect, qa_design, developer, gates, qa_triage, qa_strengthen, ready, escalate):
        graph.add_node(node.__name__, node)
    graph.add_edge(START, "architect")
    graph.add_edge("architect", "qa_design")
    graph.add_edge("qa_design", "developer")
    graph.add_edge("developer", "gates")
    graph.add_conditional_edges("gates", after_gates, ["architect", "developer", "qa_triage", "qa_strengthen", "ready", "escalate"])
    graph.add_conditional_edges("qa_triage", after_triage, ["developer", "gates"])
    graph.add_edge("qa_strengthen", "gates")
    graph.add_edge("ready", END)
    graph.add_edge("escalate", END)
    return graph.compile()
