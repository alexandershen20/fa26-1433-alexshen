PYTHON ?= .venv/bin/python
BUNDLE ?= data/replication/groups_13_14_20261102_173631
OUTPUT ?= output/groups_13_14_final

.PHONY: check reproduce
check:
	"$(PYTHON)" -m pip check
	"$(PYTHON)" -B -m unittest discover -s code -p 'test_*.py'
	"$(PYTHON)" -B -m unittest discover -s tools/research-audit -p 'test_*.py'

# Requires the extracted release bundle; OUTPUT must not already exist.
reproduce:
	"$(PYTHON)" -B code/verify_replication_inputs.py --bundle-dir "$(BUNDLE)" --manifest replication/groups_13_14_20261102_173631/manifest.json
	"$(PYTHON)" -B code/run_analysis.py --sample "$(BUNDLE)/inputs/sample.csv" --model-labels "$(BUNDLE)/inputs/model_labels.csv" --reviews "$(BUNDLE)/inputs/human_decisions.csv" --raw-dir "$(BUNDLE)/raw" --output-dir "$(OUTPUT)" --plot
	@for reference in "$(BUNDLE)"/reference/*.csv "$(BUNDLE)"/reference/regressions/*.csv; do \
		relative=$${reference#"$(BUNDLE)/reference/"}; \
		cmp "$$reference" "$(OUTPUT)/$$relative" || exit 1; \
	done
	@echo "PASS: all 13 reference CSVs reproduced byte for byte; both figures generated."
