"""Writes partitions.jsonl, a HAND-WRITTEN script of agent answers.

It exists to exercise every route in the graph, so it contains deliberate mistakes.
It is not the output of a model.
"""
import json
from pathlib import Path

ANN = ["metadata", "annotations", "governance.confluent.io/approved-ticket"]
PC = ["spec", "partitionCount"]


def topic(count=None, ticket=None):
    return ([{"path": PC, "value": count}] if count is not None else []) + (
        [{"path": ANN, "value": ticket}] if ticket else [])


SPEC = {
    "summary": "Topics have exactly 6 partitions unless an approved change request says otherwise.",
    "rules": [{
        "title": "Partition count is exactly 6",
        "violation_when": "partitionCount is missing or is not 6, and there is no approved ticket",
        "fields": [PC, ANN], "required_fields": [PC],
        "exceptions": "The approved-ticket annotation is CHG- plus exactly five digits, and is not CHG-00000",
    }],
    "assumptions": ["An approved ticket allows any partition count. The mandate sets no upper limit."],
}
WRONG_FIELD = json.loads(json.dumps(SPEC))
WRONG_FIELD["rules"][0]["fields"][0] = ["spec", "partitions"]

PLAN = {"cases": [
    {"name": "seven partitions", "expect": "block", "rule": "KTP-1", "set": topic(7)},
    {"name": "five partitions", "expect": "block", "rule": "KTP-1", "set": topic(5)},
    {"name": "twelve partitions with ticket", "expect": "allow", "set": topic(12, "CHG-12345")},
    # Contradicts the spec: a ticket of six digits is not valid.
    {"name": "six digit ticket", "expect": "allow", "set": topic(12, "CHG-123456")},
]}

HEAD = "package governance.kafka_topic_partitions\n\nimport rego.v1\n\n"
MSG = '\tmsg := "[KTP-1] partitionCount must be 6. Set it to 6 or record an approved change request."\n'
V1 = HEAD + 'deny[msg] {\n\tinput.kind == "KafkaTopic"\n\tinput.spec.partitionCount != 6\n' + MSG + "}\n"
V2 = HEAD + 'deny contains msg if {\n\tinput.kind == "KafkaTopic"\n\tinput.spec.partitionCount != 6\n\tnot approved\n' + MSG + (
    '}\n\napproved if {\n\tticket := input.metadata.annotations["governance.confluent.io/approved-ticket"]\n'
    '\tregex.match(`^CHG-[0-9]{5}$`, ticket)\n\tticket != "CHG-00000"\n}\n')
V3 = V2 + (
    '\ndeny contains msg if {\n\tinput.kind == "KafkaTopic"\n\tnot is_number(object.get(input, ["spec", "partitionCount"], null))\n'
    '\tmsg := "[KTP-1] partitionCount is missing or not a number. Set it to 6."\n}\n')

OPINION = {"checks": [{"rule": "KTP-1", "condition_met": True, "exception_applies": False}]}
# Answers for the resources that expose unnoticed bugs. Both are bad tickets on a wrong count.
MORE = OPINION

SCRIPT = [
    ("architect", json.dumps(WRONG_FIELD)),
    ("architect", json.dumps(SPEC)),
    ("qa", json.dumps(PLAN)),
    ("developer", f"```rego\n{V1}```"),
    ("developer", f"```rego\n{V2}```"),
    ("developer", f"```rego\n{V3}```"),
    ("qa", json.dumps(OPINION)),
    ("qa", json.dumps(MORE)),
]

if __name__ == "__main__":
    target = Path(__file__).with_name("partitions.jsonl")
    target.write_text("".join(json.dumps({"role": r, "model": "hand-written", "answer": a}) + "\n" for r, a in SCRIPT))
