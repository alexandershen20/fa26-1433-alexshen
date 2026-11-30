"""Preview, estimate, or run the approved PSC classifier through EDSL.

Obtain separate execution approval before running any of these commands:
    .venv/bin/python code/classify_exposure.py
    .venv/bin/python code/classify_exposure.py --estimate
    .venv/bin/python code/classify_exposure.py --run

Use --input for a selected PSC CSV, --prompt for the shared instructions, and
--runs-dir for a separate saved-run root. These options do not authorize calls;
--run is still required for classification. Defaults preserve the pilot paths.

Default: validate local inputs and preview the workload; no network, file writes,
EDSL import, or credential access. --estimate uses Expected Parrot's pricing
service but makes no model calls. --run uses Expected Parrot's hosted execution
and can spend Expected Parrot credits; no separate OpenAI API key is required.
No procurement outcomes are read. Each PSC receives a suitability question and
a justification question. Labels are candidates pending human review; this
script does not map suitability to binary regression exposure.

Completed matching runs are reused without network access. New runs preserve
inputs, prompts, hashes, settings, timestamps, EDSL results, and response cache
under data/derived/exposure_runs/<run hash>/. Incomplete runs stop rather than
automatically spending again. No automatic refresh or integration with run_pilot.
"""

import argparse
import contextlib
import csv
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import io
import json
from pathlib import Path
import re
import sys

from classification_provenance import verify_label_bytes


ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "data/derived/psc_classification_inputs.csv"
PROMPT = ROOT / "code/prompts/classify_exposure.md"
RUNS = ROOT / "data/derived/exposure_runs"
MODEL = "gpt-5.6-sol"
SERVICE = "openai"
# Starting cost/quality settings; review before authorizing model calls.
PARAMETERS = {"reasoning_effort": "low", "max_tokens": 2048, "temperature": 1}
FIELDS = ["psc", "suitability", "justification"]
OPTIONS = ["High suitability", "Low suitability", "Needs review"]
TEMPLATE = (
    "\n\n## PSC to classify\n"
    "PSC code: {{ scenario.psc }}\n"
    "Title: {{ scenario.title }}\n"
    "Definition: {{ scenario.definition }}\n"
)
SUITABILITY_TASK = "\n\nFor this question only, select the suitability label. Justification is requested separately."
JUSTIFICATION_TASK = (
    "\n\nSelected suitability: {{ suitability.answer }}\n"
    "For this question only, briefly justify that classification using the rubric. "
    "For Needs review, explain what prevents a clear classification."
)
JUSTIFICATION_INSTRUCTIONS = "Return only the brief justification as plain text."


def digest(content):
    return hashlib.sha256(content).hexdigest()


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def read_inputs(input_path=INPUT, prompt_path=PROMPT, runs_dir=RUNS):
    input_bytes, prompt_bytes = input_path.read_bytes(), prompt_path.read_bytes()
    prompt = prompt_bytes.decode("utf-8").strip()
    if not prompt:
        raise ValueError("Classification prompt is empty")
    reader = csv.DictReader(io.StringIO(input_bytes.decode("utf-8"), newline=""))
    if reader.fieldnames != ["psc", "title", "definition"]:
        raise ValueError("Input columns must be exactly psc,title,definition")
    rows, seen = [], set()
    for line, row in enumerate(reader, 2):
        if None in row or any(not row[field] or not row[field].strip() for field in reader.fieldnames):
            raise ValueError(f"Input line {line}: missing or extra fields")
        code = row["psc"]
        if not re.fullmatch(r"[A-Z0-9]{4}", code) or code in seen:
            raise ValueError(f"Input line {line}: malformed or duplicate PSC")
        seen.add(code)
        rows.append(row)
    if not rows:
        raise ValueError("Input CSV contains no PSCs")
    settings = {
        "model": MODEL, "service": SERVICE, "parameters": PARAMETERS,
        "iterations": 1, "edsl_version": version("edsl"),
        "input_sha256": digest(input_bytes), "prompt_sha256": digest(prompt_bytes),
        "question_template": TEMPLATE, "output_fields": FIELDS,
        "questions": [
            {"name": "suitability", "type": "multiple_choice", "options": OPTIONS,
             "task": SUITABILITY_TASK, "include_comment": False, "use_code": False},
            {"name": "justification", "type": "free_text", "task": JUSTIFICATION_TASK,
             "answering_instructions": JUSTIFICATION_INSTRUCTIONS},
        ],
        "use_api_proxy": False, "offload_execution": True,
        "remote_inference_results_visibility": "private",
        "disable_remote_cache": True, "skip_retry": True,
    }
    run_id = digest(json.dumps(settings, sort_keys=True).encode("utf-8"))
    # Record code provenance without making comment-only edits invalidate reuse.
    settings["script_sha256"] = digest(Path(__file__).read_bytes())
    settings["input_source"] = str(input_path.resolve())
    settings["prompt_source"] = str(prompt_path.resolve())
    return rows, prompt, input_bytes, prompt_bytes, settings, runs_dir / run_id


def validate_labels(labels, codes):
    seen = set()
    for label in labels:
        if not isinstance(label, dict) or set(label) != set(FIELDS):
            raise ValueError("Response must contain exactly psc, suitability, justification")
        code = label["psc"]
        if not isinstance(code, str) or code not in codes or code in seen:
            raise ValueError("Response has unexpected or duplicate PSC")
        if label["suitability"] not in OPTIONS:
            raise ValueError(f"PSC {code}: suitability must be one of the three permitted labels")
        if not isinstance(label["justification"], str) or not label["justification"].strip():
            raise ValueError(f"PSC {code}: justification must be nonempty text")
        seen.add(code)
    if seen != codes:
        raise ValueError("Responses do not cover exactly the submitted PSCs")


def write_json(path, value, secret=""):
    text = json.dumps(value, indent=2, ensure_ascii=False) + "\n"
    if secret:
        text = text.replace(secret, "[REDACTED]")
    path.write_text(text, encoding="utf-8")


def build_job(rows, prompt):
    # Imports stay outside preview mode. Credentials are loaded only for API modes.
    from dotenv import dotenv_values
    key = dotenv_values(ROOT / ".env").get("EXPECTED_PARROT_API_KEY")
    if not key or not key.strip():
        raise ValueError("Expected Parrot key is missing from .env")
    from edsl import Cache, Coop, Model, QuestionMultipleChoice, QuestionFreeText, Scenario, ScenarioList, Survey
    Coop._class_api_key = key
    suitability = QuestionMultipleChoice(
        question_name="suitability", question_text=prompt + TEMPLATE + SUITABILITY_TASK,
        question_options=OPTIONS, include_comment=False, use_code=False,
    )
    justification = QuestionFreeText(
        question_name="justification", question_text=prompt + TEMPLATE + JUSTIFICATION_TASK,
        answering_instructions=JUSTIFICATION_INSTRUCTIONS,
    )
    model = Model(MODEL, service_name=SERVICE, **PARAMETERS)
    job = Survey([suitability, justification]).by(ScenarioList([Scenario(row) for row in rows])).by(model)
    return job, Cache(), key


def main():
    parser = argparse.ArgumentParser(description="Classify PSC suitability using the approved rubric")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--estimate", action="store_true", help="Request cost estimate; no model calls")
    mode.add_argument("--run", action="store_true", help="Explicitly authorize a potentially paid run")
    parser.add_argument("--input", type=Path, default=INPUT, help="PSC code/title/definition CSV")
    parser.add_argument("--prompt", type=Path, default=PROMPT, help="Shared classification prompt")
    parser.add_argument("--runs-dir", type=Path, default=RUNS, help="Root for versioned classification runs")
    args = parser.parse_args()
    rows, prompt, input_bytes, prompt_bytes, settings, directory = read_inputs(
        args.input, args.prompt, args.runs_dir)
    codes = {row["psc"] for row in rows}
    print(f"Model: {MODEL}; service: {SERVICE}; EDSL: {settings['edsl_version']}")
    print(f"Settings: {json.dumps(PARAMETERS, sort_keys=True)}")
    print(f"Workload: {len(rows)} PSCs, two questions each ({2 * len(rows)} model responses, excluding retries).")
    print(f"PSCs: {', '.join(sorted(codes))}")
    print(f"Saved-run directory: {directory}")
    if not args.run and not args.estimate:
        print("Preview only: no API access, model calls, credential reads, or file writes.")
        return

    if args.run and directory.exists():
        manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
        if manifest.get("status") != "complete":
            raise ValueError("Existing run is incomplete; review it before any new paid attempt")
        label_bytes = (directory / "labels.csv").read_bytes()
        verify_label_bytes(manifest, label_bytes)
        with io.StringIO(label_bytes.decode("utf-8"), newline="") as source:
            reader = csv.DictReader(source)
            if reader.fieldnames != FIELDS:
                raise ValueError("Saved label columns must be exactly psc,suitability,justification")
            labels = list(reader)
        validate_labels(labels, codes)
        print(f"Reused {len(labels)} saved classifications; no API calls.")
        print(f"Candidate labels: {directory / 'labels.csv'}")
        return

    # Suppress third-party logs and exception text so credentials cannot enter logs.
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        job, cache, key = build_job(rows, prompt)
        if args.estimate:
            estimate = job.estimate_job_cost(iterations=1)
        else:
            directory.mkdir(parents=True, exist_ok=False)
            manifest = {**settings, "started_at_utc": utc_now(), "status": "started"}
            write_json(directory / "manifest.json", manifest)
            (directory / "inputs.csv").write_bytes(input_bytes)
            (directory / "prompt.md").write_bytes(prompt_bytes)
            try:
                results = job.run(
                    n=1, cache=cache, use_api_proxy=False, offload_execution=True,
                    expected_parrot_api_key=key,
                    remote_inference_results_visibility="private",
                    disable_remote_cache=True, skip_retry=True, max_concurrency=1,
                    stop_on_exception=True, raise_validation_errors=True,
                    progress_bar=False, verbose=False, print_exceptions=False,
                )
                if results is None:
                    raise ValueError("Hosted execution returned no results")
                write_json(directory / "results.json", results.to_dict(offload_scenarios=False), key)
                # Hosted execution does not populate the local cache supplied above.
                results.initialize_cache_from_results()
                cache = results.cache
                labels = []
                for result in results:
                    labels.append({"psc": result["scenario"]["psc"],
                                   "suitability": result["answer"]["suitability"],
                                   "justification": result["answer"]["justification"]})
                validate_labels(labels, codes)
                labels.sort(key=lambda label: label["psc"])
                with (directory / "labels.csv").open("w", encoding="utf-8", newline="") as target:
                    writer = csv.DictWriter(target, fieldnames=FIELDS)
                    writer.writeheader()
                    writer.writerows(labels)
                label_bytes = (directory / "labels.csv").read_bytes()
                manifest["outputs"] = {"labels": {"sha256": digest(label_bytes), "bytes": len(label_bytes)}}
                manifest["status"] = "complete"
            finally:
                # Preserve available responses even if execution/validation fails.
                write_json(directory / "cache.json", cache.to_dict(), key)
                manifest["finished_at_utc"] = utc_now()
                if manifest["status"] != "complete":
                    manifest["status"] = "incomplete"
                write_json(directory / "manifest.json", manifest)

    if args.estimate:
        safe_fields = ["estimated_total_cost_usd", "total_credits_hold",
                       "estimated_total_input_tokens", "estimated_total_output_tokens"]
        print(json.dumps({field: estimate.get(field) for field in safe_fields}, indent=2))
        print("Estimate only, not a spending cap; reasoning and retries can affect actual costs.")
    else:
        print(f"Saved {len(labels)} candidate classifications -> {directory / 'labels.csv'}")
        print("Review adherence to the historical rubric before freezing or merging labels.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        # Do not expose provider exceptions, which may include request information.
        print(f"Classification stopped ({type(error).__name__}); no automatic rerun.", file=sys.stderr)
        sys.exit(1)
