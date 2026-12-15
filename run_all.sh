#!/usr/bin/env bash
# Runs every step in order and saves a log per step in logs/. Raw files must be in data/raw (see data/README.md).
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p logs
for s in s0_verify_data s1_aws_prices s2_usage_panel s3_customer_provider s4_scenarios s5_posthoc s7_robustness s8_exact_checks s9_extensions s6_figures; do
  echo "== $s"
  (cd code && python3 "$s.py") > "logs/$s.log" 2>&1
done
python3 -m pytest -q tests | tee logs/tests.log
# Compare the CSV, JSON and text outputs with the committed checksums (figures are excluded: PNG bytes depend on the
# Matplotlib build). After an intended change, regenerate with: (cd output && shasum -a 256 *.csv *.json *.txt > SHA256SUMS)
if command -v shasum >/dev/null 2>&1; then sha="shasum -a 256"; else sha="sha256sum"; fi
(cd output && $sha -c SHA256SUMS)
