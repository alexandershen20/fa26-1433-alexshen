# Exact inputs for the completed Group 13/14 run

The archive below preserves the inputs that reproduce the saved
`groups_13_14_20261102_173631` results: 38 requested PSCs, 31 baseline-eligible
PSCs, 25 high/6 low suitability PSCs, and 279 PSC/year observations per model.
It requires no new procurement download, classification call, or review decision.

## Obtain the archive

Download **groups_13_14_20261102_173631-inputs.zip** from the
[replication release](https://github.com/alexandershen20/fa26-1433-alexshen/releases/tag/replication-groups-13-14-20261102).
Anyone with access to that repository and its releases can
download the named input ZIP. There is no additional data-access application
or paid service needed to use the saved bundle. The source checkout includes the trusted
[manifest](manifest.json), [archive checksum](SHA256SUMS), and
[rebuild verification record](verification.json). GitHub's automatically generated
source ZIP/tarball does not include the input bundle; download the named asset.

First complete [environment setup in the main README](../../README.md#environment-setup).
Then run these commands from the repository root. They download the release asset,
verify its whole-file checksum, and extract it under the Git-ignored
`data/replication/` directory:

```bash
mkdir -p data/replication
gh release download replication-groups-13-14-20261102 --repo alexandershen20/fa26-1433-alexshen --pattern groups_13_14_20261102_173631-inputs.zip --dir data/replication
shasum -a 256 -c replication/groups_13_14_20261102_173631/SHA256SUMS
.venv/bin/python -m zipfile -e data/replication/groups_13_14_20261102_173631-inputs.zip data/replication
.venv/bin/python code/verify_replication_inputs.py --bundle-dir data/replication/groups_13_14_20261102_173631 --manifest replication/groups_13_14_20261102_173631/manifest.json
```

If the ZIP is already present locally, skip the download and start with `shasum`.
`gh` requires GitHub access (and authentication for a private repository).
Alternatively, download the asset in a browser and save it at the same
`data/replication/...-inputs.zip` path, then run the remaining commands.
The verification script needs only Python's standard library. It checks every
listed file's byte count and SHA-256 against the manifest in the source checkout;
missing or changed files cause a nonzero exit. Do not replace that trusted
manifest merely to make a mismatch pass. No analysis runs during verification.

## What is preserved

| Bundle location | Contents |
|---|---|
| `raw/fyYEAR_awarding_FULL-PSC-LIST/` | Nine original USAspending transaction ZIPs for FY2017–2025, each with its saved `request.json`. |
| `inputs/sample.csv` | All 38 selected PSCs with their saved titles/definitions. |
| `inputs/model_labels.csv` | Original three-category suitability labels and justifications. |
| `inputs/human_decisions.csv` | The two recorded decisions resolving Needs-review cases. |
| `inputs/reviewed_exposure.csv` | Prepared binary exposure with model/final labels and both justifications, before eligibility filtering. |
| `code/` and `requirements.txt` | Analysis source snapshot from commit `a21e13c2a32344a239ac33c6fb4a48af9d10a2c5`, including the calculation tests and classification rubric. |
| `requirements-lock.txt` | Fully pinned environment from the later verified rebuild, including plotting dependencies. This is not an original November 2 environment capture. |
| `reference/` | Original completed run's CSVs and JSON records, including the outcome panel, eligible labels, coverage, coefficients, and summary. Preserved metadata includes original local paths. |
| `provenance/` | Saved PSC workbook and the selected classification run's prompt/manifest. These provide context; no classifier rerun is required. |
| `README.md` and `manifest.json` | These instructions (with links adjusted for the archive location) and the payload inventory/fingerprints. Use the source checkout's manifest for verification. |

Raw ZIPs are unchanged and include the provider's original CSV members, including
any subaward CSVs. The cleaner reads only prime-transaction CSVs. The
`request.json` files retain source filters and the download-job file name/URL.
The archived sample/labels/decisions match the input hashes recorded by the
original completed run. The catalog is not re-extracted and the labels are not
reclassified when reproducing these results.

## Rebuild using the archived source and inputs

First follow [environment setup in the main README](../../README.md#environment-setup).
It explains how to create `.venv` and install `requirements-lock.txt` from the
source checkout. The saved regressions used Python 3.12.15, NumPy 2.5.4,
pandas 3.1.0, and statsmodels 0.15.0. The fully pinned environment retains those
versions and was assembled separately with Matplotlib for plotting. Its complete
package inventory was recorded during environment-setup work, not during the
original November 2 run. The archive's older `requirements.txt` lists only direct
dependencies; use the source checkout's setup instructions and fully pinned file.
The archive does not bundle a Python environment. Numerical results across
different dependency/platform versions are not asserted to be byte-identical.

From the repository root, choose an output directory that does not yet exist:

```bash
.venv/bin/python -B data/replication/groups_13_14_20261102_173631/code/run_analysis.py --sample data/replication/groups_13_14_20261102_173631/inputs/sample.csv --model-labels data/replication/groups_13_14_20261102_173631/inputs/model_labels.csv --reviews data/replication/groups_13_14_20261102_173631/inputs/human_decisions.csv --raw-dir data/replication/groups_13_14_20261102_173631/raw --output-dir output/groups_13_14_reproduced
```

Do not add `--download`: the purpose is to use the preserved extract rather than
request revised data. `--model-labels` here reads saved classifications and
applies the saved decisions; it does not contact a model. The runner cleans and
validates the full sample, applies the fixed baseline-coverage eligibility rule,
constructs outcomes, and estimates regressions. It refuses an existing output
directory, so select another name for a second attempt.

The archived source is used explicitly so later edits to repository scripts do
not silently change the replication specification. If figures are needed, the
archived plotter remains a separate step and requires Matplotlib:

```bash
.venv/bin/python data/replication/groups_13_14_20261102_173631/code/plot_results.py --run-dir output/groups_13_14_reproduced
```

The current repository runner also supports a single command for analysis and
both figures from these prepared inputs:

```bash
.venv/bin/python -B code/run_analysis.py --sample data/replication/groups_13_14_20261102_173631/inputs/sample.csv --model-labels data/replication/groups_13_14_20261102_173631/inputs/model_labels.csv --classification-manifest data/replication/groups_13_14_20261102_173631/provenance/classification/manifest.json --replication-manifest replication/groups_13_14_20261102_173631/manifest.json --reviews data/replication/groups_13_14_20261102_173631/inputs/human_decisions.csv --raw-dir data/replication/groups_13_14_20261102_173631/raw --output-dir output/groups_13_14_with_figures --plot
```

This command uses the current source checkout. The historical source snapshot
predates label-output fingerprints. `--replication-manifest` supplies the
committed bundle inventory so the current runner verifies the archived labels,
sample, and classifier manifest before preparing exposure, without changing the
historical files. Do not substitute an inventory from an untrusted download.
The historical source snapshot
inside the input archive does not have `--plot` or the newer plotter fingerprint
checks. With the current scripts, plotting verifies the panel, labels, and
coefficient CSV against the regression summary before writing either PNG.
Historical regression summaries lack coefficient fingerprints; use the verified
bundle and archived plotter above for those preserved results, or generate a
new run with the current runner. Do not add a new fingerprint to an old summary
merely to accept an unverified coefficient file.

For the current source checkout, `make reproduce` combines input verification,
this full rebuild with figures, and byte-for-byte comparison of all 13 reference
CSVs listed in the committed manifest. The comparison requires exactly 13 listed
reference CSVs, ignores unrelated files, and reports missing or different files.
It also requires the manifest-listed `reference/regressions/summary.json` and
compares `pre_period_test_years` and `joint_pre_period_tests` with the rebuilt
summary. Test years, F statistics, p-values, and numerator/denominator degrees
of freedom must match exactly; unrelated metadata, paths, and JSON formatting
may differ. Missing summaries or required test fields stop the comparison.
Its default destination is `output/groups_13_14_final/`, which already contains
the committed final paper PDF. Use
`make reproduce OUTPUT=output/analysis_rebuild` with a new destination. To also
generate the manuscript, follow [the paper build guide](../../paper/README.md)
and use `make paper OUTPUT=output/submission_rebuild` instead. Complete
environment setup and extract the bundle first. It stops on any mismatch and
preserves the generated files for inspection. Metadata and PNG bytes are not
compared to historical files.

Compare regenerated CSVs to `data/replication/groups_13_14_20261102_173631/reference/`.
For example:

```bash
diff data/replication/groups_13_14_20261102_173631/reference/outcome_panel.csv output/groups_13_14_reproduced/outcome_panel.csv
diff data/replication/groups_13_14_20261102_173631/reference/regressions/coefficients.csv output/groups_13_14_reproduced/regressions/coefficients.csv
```

`diff` prints nothing and exits zero for identical files. New run manifests have
new timestamps and paths; regression summaries record new absolute input paths.
Those metadata differences are expected even when results match.

## Verification and provenance limits

Before release, an offline rebuild using the archived source and copied inputs
was run with the working Python 3.12.15 environment. Both calculation test
suites passed. All 13 saved CSVs, including the full cleaned recipient file,
coverage report, outcome panel, and regression coefficients, matched byte for
byte. The regression summary, including input hashes and tests, matched after
excluding absolute input paths. See [verification.json](verification.json).
This checks reproduction of the saved computation, not causal identification
or independent correctness of every source record or classification.

The original downloader did not record retrieval timestamps, so the manifest
sets `retrieved_at_utc` to `null`. Source job names record November 2, 2026;
that is job-generation metadata, not a verified retrieval timestamp. Filesystem
modification dates are not substituted for retrieval dates.

The original run also did not fingerprint the raw ZIPs. Their SHA-256 values
were first recorded when this bundle was prepared. Thus the archived bytes are
now fixed and the rebuild reproduces the saved results, but a historical claim
that the original ZIPs were byte-for-byte unchanged cannot be established from
the original manifest alone. Original source files and saved results were not
modified to prepare this release.
