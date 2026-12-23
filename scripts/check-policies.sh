#!/usr/bin/env bash
# For every promoted policy: its tests pass, the good sample passes, the bad sample is blocked.
set -euo pipefail
cd "$(dirname "$0")/.."
found=0
for dir in policies/*/; do
  [ -f "${dir}policy.rego" ] || continue
  found=1
  id=$(basename "$dir")
  bad="samples/noncompliant/$id.yaml"
  echo "== $id"
  opa test "$dir"
  conftest test samples/compliant.yaml -p "${dir}policy.rego" --all-namespaces
  if [ ! -f "$bad" ]; then echo "Add $bad, so CI can prove that the policy blocks"; exit 1; fi
  # Exit code 1 means blocked. Anything else, such as a parse error, is a failure here.
  code=0
  conftest test "$bad" -p "${dir}policy.rego" --all-namespaces || code=$?
  report=$(conftest test "$bad" -p "${dir}policy.rego" --all-namespaces -o json || true)
  if [ "$code" -ne 1 ] || ! grep -q '"failures"' <<<"$report"; then
    echo "$bad was not blocked"; exit 1
  fi
  echo "blocked, as expected"
done
[ "$found" = 1 ] || echo "No promoted policies yet"
