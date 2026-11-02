# Output

Store generated figures, tables, and other results here. Do not edit generated output by hand.

`run_analysis.py --output-dir ...` creates a new run directory with sample and
reviewed-label snapshots, four outcome CSVs, a run manifest, and regression
coefficients/summary. It refuses an existing directory and preserves partial
results on failure. Expanded execution and regression verification are pending.

Parent-review and matching CSVs are exploratory reports, not verified ownership
crosswalks. They are not used by the concentration or regression workflows.
Record human decisions in separate input files rather than editing reports.
