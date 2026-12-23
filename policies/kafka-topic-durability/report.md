# Durability settings for Kafka topics

Status: **ready_for_review**

- Mandate: `kafka-topic-durability`, owned by Kafka platform team
- Models: architect `ollama:qwen3-coder:30b`, developer `ollama:qwen3-coder:30b`, qa `ollama:qwen3-coder:30b`
- Data boundary: http://127.0.0.1:11434, Ollama cloud off before and after the run, 0 outside connections attempted and blocked
- Rounds: 5
- Tests in the last run: 18
- Planted bugs caught: 16 of 16

## Assumptions to confirm

- Values in spec.configs are strings.
- The KafkaTopic resource follows the standard Kubernetes object structure.

## What happened

1. **architect**: Specified 2 rule(s): KTD-1 Replica Count Minimum; KTD-2 Min Insync Replicas Configuration
1. **qa**: 2 unusable test(s) were left out
1. **qa**: Designed 8 tests from the spec, without seeing a policy (+5 automatic, +5 from the mandate owner)
1. **developer**: Wrote the policy
1. **gate**: Rejected before testing: 1 error occurred during loading: policy.rego:14: rego_parse_error: unexpected , token: expected \n or ; or }
1. **developer**: Revised the policy
1. **gate**: Rejected before testing: 1 error occurred during loading: policy.rego:27: rego_parse_error: unexpected identifier token: expected \n or ; or } (hint: `import future.keywords.or` for `x or y` expressions)
1. **developer**: Revised the policy
1. **gate**: Rejected before testing: 1 error occurred during loading: policy.rego:27: rego_parse_error: unexpected identifier token: expected \n or ; or } (hint: `import future.keywords.or` for `x or y` expressions)
1. **developer**: Started over, because the last two attempts failed the same way
1. **gate**: Rejected before testing: 1 error occurred during loading: policy.rego:27: rego_parse_error: unexpected identifier token: expected \n or ; or } (hint: `import future.keywords.or` for `x or y` expressions)
1. **developer**: Started over, because the last two attempts failed the same way
1. **gate**: All 18 tests pass. 16 of 16 planted bugs caught
1. **gate**: Ready for human review
