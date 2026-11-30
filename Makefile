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
	"$(PYTHON)" -B code/run_analysis.py --sample "$(BUNDLE)/inputs/sample.csv" --model-labels "$(BUNDLE)/inputs/model_labels.csv" --classification-manifest "$(BUNDLE)/provenance/classification/manifest.json" --replication-manifest replication/groups_13_14_20261102_173631/manifest.json --reviews "$(BUNDLE)/inputs/human_decisions.csv" --raw-dir "$(BUNDLE)/raw" --output-dir "$(OUTPUT)" --plot
	"$(PYTHON)" -B code/compare_replication_outputs.py --bundle-dir "$(BUNDLE)" --output-dir "$(OUTPUT)" --manifest replication/groups_13_14_20261102_173631/manifest.json
	@echo "PASS: all 13 reference CSVs and joint pre-period tests reproduced; both figures generated."
