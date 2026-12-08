# Multi-Agent Banking

This prototype provides independent deposit, loan, and manager agents through Google ADK and A2A. It uses fictional customer data.

## Prerequisites

- Python 3.12, the version used for the recorded evaluation.
- Google Cloud CLI and credentials with access to Vertex AI and the PDF objects in Cloud Storage.
- A Google Cloud project with billing, the Vertex AI API, and available Gemini model quota.
- A Cloud SQL for MySQL instance with the `bank` database and the sample data from `docs/deposit.sql` and `docs/loan.sql`.
- A direct connection to the Cloud SQL public IP on port `3306`, with your client IP authorized.
- A Cloud Storage bucket with `docs/loan-policy.pdf` and `docs/loan-customer-info.pdf` uploaded as separate objects.
- MCP Toolbox for Databases on your `PATH`, with support for `--configs` and `--enable-api`.

The commands assume that the database and bucket already exist. The project uses a direct MySQL connection.

## Prepare the local environment

Open a terminal in this submission folder. Create the virtual environment:

```bash
python3.12 -m venv .venv
```

Activate the virtual environment:

```bash
source .venv/bin/activate
```

Install the dependencies and the dotenv command interface:

```bash
python -m pip install -r requirements.txt 'python-dotenv[cli]>=1,<2'
```

If `.env` does not exist, create it from the template:

```bash
cp -n .env-sample .env
```

Edit `.env` with your resource values. Preserve existing values that already match your environment.

| Variables | Required values |
| --- | --- |
| `GOOGLE_GENAI_USE_VERTEXAI` | `TRUE` |
| `GOOGLE_CLOUD_PROJECT` | Your Google Cloud project ID |
| `GOOGLE_CLOUD_LOCATION`, `GEMINI_MODEL` | An endpoint and model available to your project; the template uses `global` and `gemini-3.1-pro-preview` |
| `GEMINI_THINKING_LEVEL` | `LOW` for the template model |
| `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_DATABASE` | Cloud SQL public IP, `3306`, and `bank` |
| `MYSQL_USER`, `MYSQL_PASSWORD` | Your MySQL credentials |
| `LOAN_POLICY_GCS_URI`, `CUSTOMER_PROFILE_GCS_URI` | The two uploaded PDF object URIs, each with a `gs://` prefix |
| Toolbox and agent URLs | Retain the template values for local use |

Keep `.env` out of the submission archive.

Authenticate Application Default Credentials:

```bash
gcloud auth application-default login
```

## Start the agents

Use three terminals in this submission folder. Activate the virtual environment in each terminal with `source .venv/bin/activate`.

In terminal 1, start the deposit Toolbox service:

```bash
python -m dotenv run -- toolbox --configs deposit/tools.yaml --enable-api --port 5001
```

In terminal 2, start the loan Toolbox service:

```bash
python -m dotenv run -- toolbox --configs loan/tools.yaml --enable-api --port 5002
```

In terminal 3, start ADK Web and all three A2A endpoints:

```bash
python -m dotenv run -- adk web --a2a --host 127.0.0.1 --port 8001
```

Keep all three processes active. Open [ADK Web](http://127.0.0.1:8001) and select `manager` for general customer requests. Select `loan` to examine a direct loan assessment and its final state.

Try “What loans do I have?” or “Can I get a personal loan for $100?” Press `Ctrl+C` in each terminal to stop its process.

The board report, `test_results.*` files, `screenshots/`, and `evidence/` contain the recorded evaluation. The board report explains the validation scope.
