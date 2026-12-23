"""Everything here runs real OPA. Only the agents' answers are scripted."""
import json
import shutil
from pathlib import Path

import pytest

from pac_swarm import cli, gates
from pac_swarm.graph import Settings
from pac_swarm.llm import ReplayModel
from pac_swarm.models import Case, Mandate, QACase, Rule, Spec
from pac_swarm.runs import PromoteError, promote, run

ROOT = Path(__file__).parent.parent
MANDATE = ROOT / "mandates/kafka-topic-partitions.yaml"
SCRIPT = ROOT / "tests/fixtures/partitions.jsonl"

pytestmark = pytest.mark.skipif(not shutil.which("opa"), reason="needs opa")

PC = ["spec", "partitionCount"]
SPEC = Spec(summary="", rules=[Rule(id="KTP-1", title="", violation_when="", fields=[PC], required_fields=[PC])])
GOOD = [json.loads(x)["answer"] for x in SCRIPT.read_text().splitlines() if json.loads(x)["role"] == "developer"][-1]
GOOD = GOOD.removeprefix("```rego\n").removesuffix("```")


def suite():
    mandate = Mandate.load(MANDATE)
    return mandate, gates.Suite(mandate.acceptance, gates.automatic_cases(mandate, SPEC))


def scripted(tmp_path, **settings):
    replay = ReplayModel(SCRIPT)
    folder = run(MANDATE, dict.fromkeys(("architect", "developer", "qa"), replay), Settings(**settings), tmp_path / "out")
    return folder, json.loads((folder / "evidence.json").read_text())


def test_mistakes_are_found_and_corrected(tmp_path):
    _, ev = scripted(tmp_path, min_mutation=0.8)
    assert ev["status"] == "ready_for_review"
    said = " | ".join(e["what"] for e in ev["events"])
    assert "Rejected before testing" in said and "tests failed" in said
    assert [w["test"] for w in ev["withdrawn_tests"]] == ["test_qa_six_digit_ticket"]


def test_unnoticed_bugs_send_qa_back_to_work(tmp_path):
    _, ev = scripted(tmp_path)
    assert ev["status"] == "ready_for_review"
    assert any(e["who"] == "qa" and e["what"].startswith("Judged") for e in ev["events"])


def test_the_swarm_stops_and_asks_for_help(tmp_path):
    folder, ev = scripted(tmp_path, max_rounds=2)
    assert ev["status"] == "needs_human"
    with pytest.raises(PromoteError, match="needs_human"):
        promote(folder, tmp_path / "policies", "A Reviewer", "CHG-00015")


def test_a_wrong_specification_goes_back_to_the_architect(tmp_path):
    """The first specification is what qwen3-coder:30b really wrote on the first local run.

    Its rule 1 ignores the approved ticket. The other answers are hand-written.
    """
    transcript = ROOT / "tests/fixtures/real_architect_answer.jsonl"
    replay = ReplayModel(transcript)
    folder = run(MANDATE, dict.fromkeys(("architect", "developer", "qa"), replay), Settings(), tmp_path / "out")
    ev = json.loads((folder / "evidence.json").read_text())
    assert ev["status"] == "ready_for_review", ev["events"]
    assert any(e["what"].startswith("Corrected the specification") for e in ev["events"])


@pytest.mark.parametrize("path", sorted((ROOT / "mandates").glob("*.yaml")), ids=lambda p: p.stem)
def test_mandates_are_consistent(path):
    mandate = Mandate.load(path)
    assert {c.expect for c in mandate.acceptance} == {"block", "allow"}
    for case in mandate.acceptance:
        assert all(p in mandate.catalogue() for p in case.paths()), case.name
        assert case.expect == "allow" or case.build(mandate.compliant_example) != mandate.compliant_example


def test_a_policy_that_never_blocks_fails():
    mandate, tests = suite()
    lazy = GOOD.replace('"KafkaTopic"', '"Nothing"')
    assert gates.evaluate(mandate, SPEC, tests, lazy, 0.5).stage == "tests"


def test_the_mistake_in_the_first_real_policy_is_caught():
    """Written by qwen3-coder:30b. It passed 19 tests, but a ticket excused a missing partition count."""
    mandate, tests = suite()
    policy = (ROOT / "tests/fixtures/first_real_policy.rego").read_text()
    result = gates.evaluate(mandate, SPEC, tests, policy, 0.5)
    assert "test_acceptance_a_ticket_does_not_replace_the_partition_count" in result.failures
    # The automatic cases find it too, without the owner's help.
    assert any(n.startswith("test_automatic_missing") for n in result.failures)


def test_a_stuck_developer_gets_a_hint_and_a_fresh_start(tmp_path):
    """The model gave this policy ten times in a row, because OPA's error did not say what to do."""
    stuck = (ROOT / "tests/fixtures/stuck_developer.rego").read_text()
    good = """package governance.cost_center_label
import rego.v1
deny contains "[CCL-1] Add the label cost-center, CC- and four digits." if {
    input.kind == "Deployment"
    not regex.match("^CC-[0-9]{4}$", object.get(input, ["metadata", "labels", "cost-center"], ""))
}"""
    label = ["metadata", "labels", "cost-center"]
    spec = {"summary": "", "rules": [{"title": "Label", "violation_when": "missing or malformed",
                                      "fields": [label], "required_fields": [label]}]}
    plan = {"cases": [{"expect": "allow", "name": "fine"},
                      {"remove": [label], "expect": "block", "rule": "CCL-1", "name": "gone"}]}
    calls = []

    class Scripted:
        label = "scripted"

        def ask(self, role, system, user, schema, temperature=0):
            if role == "developer":
                calls.append((user, temperature))
                return good if temperature else stuck
            return json.dumps(spec if role == "architect" else plan)

    folder = run(ROOT / "mandates/cost-center-label.yaml", dict.fromkeys(("architect", "developer", "qa"), Scripted()),
                 Settings(), tmp_path / "out")
    assert json.loads((folder / "evidence.json").read_text())["status"] == "ready_for_review"
    assert len(calls) == 3
    assert "Rego has no value called undefined" in calls[1][0]
    assert "Your previous policy" not in calls[2][0]


def test_text_in_a_number_field_is_caught():
    """Written by qwen3-coder:30b. It passed 22 tests, but allowed "abc" as a number."""
    mandate = Mandate.load(ROOT / "mandates/kafka-topic-durability.yaml")
    fields = [["spec", "replicas"], ["spec", "configs", "min.insync.replicas"]]
    spec = Spec(summary="", rules=[Rule(id=f"KTD-{i}", title="", violation_when="", fields=[f], required_fields=[f])
                                   for i, f in enumerate(fields, 1)])
    tests = gates.Suite(mandate.acceptance, gates.automatic_cases(mandate, spec))
    policy = (ROOT / "tests/fixtures/real_policy_accepts_text.rego").read_text()
    failed = gates.evaluate(mandate, spec, tests, policy, 0).failures
    assert "test_automatic_text_instead_of_a_number_in_spec_configs_min_insync_replicas" in failed


def test_a_test_that_names_the_wrong_rule_is_corrected(tmp_path):
    """Real answers from a run that got stuck for ten rounds, because QA's test waited for rule 2
    where rule 1 applies. The second policy and the last answer are hand-written."""
    replay = ReplayModel(ROOT / "tests/fixtures/real_wrong_rule_in_test.jsonl")
    folder = run(MANDATE, dict.fromkeys(("architect", "developer", "qa"), replay), Settings(), tmp_path / "out")
    ev = json.loads((folder / "evidence.json").read_text())
    assert any("from KTP-2 to KTP-1" in e["what"] for e in ev["events"]), ev["events"]
    assert ev["status"] == "ready_for_review" and not ev["withdrawn_tests"]


def test_harmless_changes_are_not_held_against_the_policy():
    """A real run stopped at 15 of 20 planted bugs. Three of the five missed ones change no verdict."""
    real = json.loads((ROOT / "tests/fixtures/real_run_stopped_at_75_percent.json").read_text())
    mandate = Mandate.load(MANDATE)
    tests = gates.Suite([Case(**c) for c in real["suite"]["acceptance"]],
                        [QACase(**c) for c in real["suite"]["automatic"]], [QACase(**c) for c in real["suite"]["qa"]])
    spec = Spec(**real["spec"])
    result = gates.evaluate(mandate, spec, tests, real["policy"], 0.8)
    assert (result.stage, result.killed, result.mutants, len(result.harmless)) == ("passed", 15, 17, 3)
    # The two real gaps come with a resource that shows them. As tests, they catch both bugs.
    right = {7: ("allow", ""), 10: ("block", "KTP-1")}
    for i, w in enumerate(result.witnesses):
        expect, rule = right[next(s.value for s in w.set if s.path == PC)]
        tests.qa.append(QACase(name=f"witness {i}", expect=expect, rule=rule, set=w.set))
    better = gates.evaluate(mandate, spec, tests, real["policy"], 0.8)
    assert (better.killed, better.mutants) == (17, 17)


def test_a_ticket_does_not_excuse_text_or_null():
    """Written by qwen3-coder:30b. It passed 28 tests, but any text was fine with an approved ticket."""
    mandate, tests = suite()
    policy = (ROOT / "tests/fixtures/real_policy_ticket_excuses_text.rego").read_text()
    policy = policy.replace("[KTP-2]", "[KTP-1]")
    failed = gates.evaluate(mandate, SPEC, tests, policy, 0).failures
    where = "instead_of_a_number_in_spec_partitioncount_in_ten_partitions_with_an_approved_ticket"
    assert {f"test_automatic_text_{where}", f"test_automatic_null_{where}"} <= set(failed)
    assert gates.evaluate(mandate, SPEC, tests, GOOD, 0).stage == "passed"


def test_the_architect_gets_a_second_chance(tmp_path):
    """Real answers from a run that stopped after ten rounds. The Architect should have been asked
    twice, but two settings were swapped. From the second correction on, the answers are hand-written."""
    replay = ReplayModel(ROOT / "tests/fixtures/real_run_with_one_correction.jsonl")
    folder = run(MANDATE, dict.fromkeys(("architect", "developer", "qa"), replay), Settings(), tmp_path / "out")
    ev = json.loads((folder / "evidence.json").read_text())
    assert ev["status"] == "ready_for_review", ev["events"]
    assert sum(e["what"].startswith("Corrected the specification") for e in ev["events"]) == 2


def test_the_command_line_passes_every_setting(monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setattr(cli, "run", lambda *a: seen.update(settings=a[2]) or scripted(tmp_path)[0])
    cli.main(["run", str(MANDATE), "--replay", str(SCRIPT), "--max-rounds", "7", "--min-mutation", "0.9"])
    assert seen["settings"] == Settings(max_rounds=7, min_mutation=0.9, max_spec_revisions=2)


def test_the_first_version_of_this_repo_fails():
    """It compared spec.partitions, a field that CFK topics do not have."""
    mandate, tests = suite()
    old = GOOD.replace("input.spec.partitionCount != 6", "input.spec.partitions != 6")
    assert "test_acceptance_ten_partitions_without_a_ticket" in gates.evaluate(mandate, SPEC, tests, old, 0.5).failures


@pytest.mark.parametrize("call", [
    'http.send({"method": "get", "url": "http://example.com"}).status_code == 200',
    'opa.runtime().env.HOME != ""', "time.now_ns() > 0"])
def test_generated_code_cannot_reach_the_outside(call):
    mandate = Mandate.load(MANDATE)
    assert "undefined function" in gates.check_policy(mandate, SPEC, GOOD.replace("not approved", f"not approved\n\t{call}"))


def test_wrong_package_and_default_allow_are_rejected():
    mandate = Mandate.load(MANDATE)
    assert "must start with" in gates.check_policy(mandate, SPEC, GOOD.replace("package governance", "package other"))
    boolean = GOOD.replace("deny contains msg if", "deny if").replace("\tmsg :=", "\t_ :=")
    assert gates.check_policy(mandate, SPEC, boolean)


def real_run(tmp_path):
    folder, ev = scripted(tmp_path)
    ev["models"] = dict.fromkeys(ev["models"], "ollama:test")  # promotion refuses replays
    ev["data_boundary"]["ollama_cloud_disabled"] = True
    (folder / "evidence.json").write_text(json.dumps(ev))
    return folder


def test_promotion(tmp_path):
    policies = tmp_path / "policies"
    replayed, _ = scripted(tmp_path)
    with pytest.raises(PromoteError, match="replayed"):
        promote(replayed, policies, "A Reviewer", "CHG-00015")
    folder = real_run(tmp_path)
    with pytest.raises(PromoteError, match="change request"):
        promote(folder, policies, "A Reviewer", "soon")
    target = promote(folder, policies, "A Reviewer", "CHG-00015")
    assert json.loads((target / "approval.json").read_text())["change_request"] == "CHG-00015"


def test_an_edited_policy_cannot_be_promoted(tmp_path):
    folder = real_run(tmp_path)
    policy = folder / "policy.rego"
    policy.write_text(policy.read_text().replace("!= 6", "!= 60"))
    with pytest.raises(PromoteError, match="changed after the run"):
        promote(folder, tmp_path / "policies", "A Reviewer", "CHG-00015")
