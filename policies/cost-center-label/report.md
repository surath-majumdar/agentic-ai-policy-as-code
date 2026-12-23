# Cost center label for showback and chargeback

Status: **ready_for_review**

- Mandate: `cost-center-label`, owned by FinOps
- Models: architect `ollama:qwen3-coder:30b`, developer `ollama:qwen3-coder:30b`, qa `ollama:qwen3-coder:30b`
- Data boundary: http://127.0.0.1:11434, Ollama cloud off before and after the run, 0 outside connections attempted and blocked
- Rounds: 2
- Tests in the last run: 16
- Planted bugs caught: 7 of 8

## Assumptions to confirm

- The resource kind is always 'Deployment'.
- The label 'cost-center' is expected to be in the metadata.labels section.

## Planted bugs no test noticed

- line 12: condition removed: input.kind == "Deployment"

## What happened

1. **architect**: Specified 2 rule(s): CCL-1 Cost Center Label Present; CCL-2 Cost Center Label Value Format
1. **qa**: Designed 9 tests from the spec, without seeing a policy (+3 automatic, +4 from the mandate owner)
1. **developer**: Wrote the policy
1. **gate**: Rejected before testing: 1 error occurred during loading: policy.rego:14: rego_parse_error: unexpected , token: expected \n or ; or }
1. **developer**: Revised the policy
1. **gate**: All 16 tests pass. 7 of 8 planted bugs caught
1. **gate**: Ready for human review
