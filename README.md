# FDE Textbook Companion Code

Companion code for *AI Forward Deployed Engineering*, organized by textbook chapter. The examples follow the fictional Hezhong Telecom operations case and cover evaluation, enterprise data integration, controlled querying, evidence processing, agent workflows, impact measurement, and adoption.

## Chapter guide

| Directory | Topics | Starting point |
| --- | --- | --- |
| [CH05](CH05/) | Evaluation datasets, graders, confidence intervals, acceptance gates, and self-tests | [Chapter notes](CH05/README.md) |
| [CH07](CH07/) | Model calls, prompt versions, structured outputs, validation, and fault injection | [Chapter notes](CH07/README.md) |
| [CH08](CH08/) | A first runnable service, business rules, evaluation gates, feedback, and version tracking | [Chapter notes](CH08/README.md) |
| [CH09](CH09/) | Data quality, dictionaries, ingestion contracts, compatibility, and semantic definitions | `hezhong_ops/docs/` and `tests/` |
| [CH10](CH10/) | Controlled database queries, read-only execution, auditing, and adversarial evaluation | `hezhong_ops/query/` |
| [CH11](CH11/) | Document parsing, OCR, structured extraction, evidence validation, and review routing | [Chapter notes](CH11/README.md) |
| [CH12](CH12/) | Knowledge registries, verification, conflicts, retrieval visibility, and maintenance | [Chapter notes](CH12/README.md) |
| [CH13](CH13/) | Chunking, filtered hybrid retrieval, citation checks, refusal, and retrieval evaluation | [Chapter notes](CH13/README.md) |
| [CH14](CH14/) | Entity resolution, time normalization, event processing, routing, and evidence checks | [Chapter notes](CH14/README.md) |
| [CH15](CH15/) | Tool contracts, idempotency, MCP servers, authorization, description pinning, and tool tests | [Chapter notes](CH15/README.md) |
| [CH16](CH16/) | Agent loops, gates, parallel tasks, retries, approvals, state machines, and sagas | [Chapter notes](CH16/README.md) |
| [CH23](CH23/) | Statistical power, estimator simulations, interrupted time series, and exercise calculations | [Script guide](CH23/README.txt) |
| [CH24](CH24/scripts/) | Adoption metrics, reliance, autonomy levels, rollout gates, and process improvement | [Chapter notes](CH24/scripts/README.md) |

Chapter numbering matches the textbook. Only chapters with companion code in this distribution are included. Existing chapter notes, comments, and example text may be in Chinese.

## Setup

Use Python 3.10 or newer and a virtual environment. From the repository root:

```sh
python -m venv .venv
```

Activate it on Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Or on macOS/Linux:

```sh
source .venv/bin/activate
```

Install the shared Python dependencies:

```sh
python -m pip install -r requirements.txt
```

Run each chapter from its own directory. Several chapters use the same `hezhong_ops` package name for separate teaching examples; they should be run in separate Python processes.

## Run examples and tests

### Chapter 5

```sh
cd CH05
python -m pytest tests
python -c "from hezhong_ops.evals import controls, dataset; controls.selftest('hezhong_ops/evals/thresholds.yaml', dataset.load_tickets())"
```

### Chapter 7

```sh
cd CH07
python -m pytest -q tests
python -m hezhong_ops.evals.run_swap --run R0 --fault-tests passed
```

Use `--fault-tests passed` only after the tests pass. R0 uses a stand-in to exercise the pipeline and failure paths; its agreement rate does not measure model quality. Reports and call records are written to `out/`. See the [chapter notes](CH07/README.md) for cloud and local model configuration.

### Chapter 8

```sh
cd CH08
python -m pytest -q tests
python -m hezhong_ops.evals.runner --split synthetic
python -m hezhong_ops.evals.runner --split dev --must-pass hezhong_ops/evals/must_pass.txt
python -m hezhong_ops.service.daily_list
python ci/check_temp_items.py 2027-06-01
```

The default rules-based examples use synthetic data and do not call a model. Temporary-item deadlines use a fictional project timeline; the explicit date above makes the teaching check reproducible. Generated reports are written to `out/`.

Chapter 8 also includes an optional merge-check script, `ci/check.sh`, requiring a Linux/macOS shell, Git, and the chapter's locked dependencies. Its lock file was generated with Python 3.13; see the [chapter notes](CH08/README.md) before running the full checks in a separate environment.

### Chapter 9

```sh
cd CH09
python -m pytest tests
```

### Chapter 10

The database examples require a local PostgreSQL instance and the teaching roles, permissions, and databases expected by the scripts. Python dependencies alone do not provide this database setup. The example connection settings use localhost and demonstration passwords.

`hezhong_ops/data/seed.py` recreates the `hz_main` and `hz_trap` teaching databases; use a disposable local database environment. Review the script before running it.

The comparison unit tests can run without PostgreSQL:

```sh
cd CH10
python -m hezhong_ops.tests.test_compare
```

### Chapter 11

```sh
cd CH11
python -m pip install -r requirements.txt
python -m pytest -q tests
python -m hezhong_ops.docs.synth_docs
python -m hezhong_ops.docs.evaluate
```

OCR requires a separate Tesseract installation with Simplified Chinese language data (`chi_sim`). Check availability with `tesseract --list-langs`. Generating scanned samples also requires a Chinese font; candidate paths are listed in `synth_docs.FONTS`. Generated samples go to `data/`, and evaluation reports go to `out/`.

The extraction model is a regex-based stand-in. Results describe the pipeline's behavior on synthetic documents and do not measure a real model or OCR engine's quality. See the [chapter notes](CH11/README.md) for the separate, single-run holdout evaluation procedure.

### Chapter 12

```sh
cd CH12
python -m pip install -r requirements.txt
python -m pytest -q tests
python -m hezhong_ops.docs.registry
```

The bundled `data/` directory contains synthetic knowledge records and source documents. Additional modules cover `scan`, `conflicts`, `reconcile`, `gaps`, `ingest`, and `metrics`. The scripts use a fictional reference date of 2026-12-01; see the [chapter notes](CH12/README.md) for date overrides and regeneration with `hezhong_ops.docs.build`.

### Chapter 13

```sh
cd CH13
python -m pip install -r requirements.txt
python -m pytest -q tests
python -m hezhong_ops.retrieval.run_eval
```

Embedding and generation are offline stand-ins, so the reported metrics only show that the scripts run. See the [chapter notes](CH13/README.md).

### Chapters 14 and 16

In `CH14`, `python synth.py` followed by `python report.py` produces a sample evidence-linked review draft from synthetic data. `python eval_gold.py` scores the chapter's linking and resolution code against the constructed annotation sets in `CH14/data/gold/`.

Run the following in `CH14` or `CH16`:

```sh
python -m pytest .
```

### Chapter 15

Chapter 15 pins its own dependencies, including the MCP Python SDK.

```sh
cd CH15
python -m pip install -r requirements.txt
python -m pytest -q .
```

### Chapter 23

```sh
cd CH23
python power.py
python its_fit.py
python hw_check.py
```

`sim233.py` and `final_sim.py` provide additional simulations. These scripts use NumPy, SciPy, and statsmodels.

### Chapter 24

```sh
cd CH24/scripts
python -m hezhong_ops.adoption.report
python -m hezhong_ops.adoption.report_reliance
python -m hezhong_ops.adoption.report_plan
python -m unittest hezhong_ops.adoption.tests.test_adoption hezhong_ops.adoption.tests.test_reliance hezhong_ops.adoption.tests.test_process_plan
```

Run these commands from `CH24/scripts` so the default YAML configuration paths resolve correctly.

## Example data

The bundled teaching datasets and simulations are fictional or synthetic. Reported thresholds and numerical results illustrate the textbook methods and are not measurements of a real telecommunications company. Chapter-specific data notes describe generation and annotation conventions.

## Feedback

When reporting a problem, include the chapter, command, Python version, and error output. Keep real customer records and credentials out of issue reports.
