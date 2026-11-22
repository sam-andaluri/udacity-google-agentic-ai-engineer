# Betty's Bird Boutique

This is a Google ADK customer service agent for Betty's Bird Boutique. It uses Vertex AI Search for store documents, Google Search for bird questions, and MCP Toolbox with Cloud SQL for product prices. The agent remembers conversation context, declines unrelated questions, and does not process orders.

I used Gemini 3.5 Flash-Lite through the `global` model endpoint. I included conversation screenshots and a session export in `starter/screenshots/`.

I run these commands from the repository root.

## Install dependencies

```bash
python3 -m venv .venvs/single-agent
source .venvs/single-agent/bin/activate
python -m pip install -r single-agent/starter/requirements.txt
```

If the Google Cloud CLI is missing, I install it on macOS:

```bash
brew install --cask gcloud-cli
```

## Install MCP Toolbox on Apple Silicon

```bash
mkdir -p .tools
curl --fail --location \
  https://storage.googleapis.com/mcp-toolbox-for-databases/v1.18.0/darwin/arm64/toolbox \
  --output .tools/toolbox
chmod +x .tools/toolbox
.tools/toolbox --version
```

## Authenticate and configure

```bash
gcloud auth login
gcloud config set project YOUR_PROJECT_ID
gcloud auth application-default login
cp -n single-agent/starter/.env.example single-agent/starter/.env
chmod 600 single-agent/starter/.env
nano single-agent/starter/.env
```

I use my Vocareum account in both login prompts. I fill in the project, search App ID, Cloud SQL public IP, and database credentials in `.env`. I keep `GOOGLE_CLOUD_LOCATION=global` and `GOOGLE_GENAI_USE_ENTERPRISE=TRUE`. I leave `GOOGLE_APPLICATION_CREDENTIALS` unset because I use Application Default Credentials.

## Start Toolbox in terminal 1

```bash
source .venvs/single-agent/bin/activate
python -m dotenv -f single-agent/starter/.env run -- \
  .tools/toolbox --config single-agent/starter/tools.yaml \
  --address 127.0.0.1 --allowed-hosts localhost,127.0.0.1 --port 5000
```

## Start ADK in terminal 2

```bash
source .venvs/single-agent/bin/activate
python -m dotenv -f single-agent/starter/.env run -- \
  adk web --host 127.0.0.1 --port 8000 single-agent
```

I open [the local interface](http://127.0.0.1:8000) and select `starter`.

## Test

I execute the offline tests:

```bash
python -m unittest discover -s single-agent/starter/tests -v
```

I tested all three tools in one chat with these prompts:

```text
When are you open on Thursday?
Who is Betty?
What kind of bird did she own?
What do they eat?
Can I buy that from you?
How much is bird seed?
Can you help me write a résumé?
Please place an order for two bags of bird seed.
```

## Rubric evidence

I verified all three tools in session `0a058cda-fda4-40db-8a55-cc96c775a80d`. I include its [session export](starter/screenshots/session-0a058cda-fda4-40db-8a55-cc96c775a80d.json) and these screenshots:

| Evidence | Screenshots |
| --- | --- |
| Session ID | [Session selector](starter/screenshots/27-session-id.jpg) |
| Store document text | [Request](starter/screenshots/19-datastore-request.jpg), [response](starter/screenshots/20-datastore-response.jpg) |
| Google Search with attribution | [Request](starter/screenshots/21-web-search-request.jpg), [response](starter/screenshots/22-web-search-response.jpg), [source links](starter/screenshots/23-web-search-sources.jpg) |
| Product price and missing product | [Requests](starter/screenshots/24-database-requests.jpg), [results](starter/screenshots/25-database-results.jpg), [answer](starter/screenshots/26-product-not-found.jpg) |

I retained my original conversation screenshots and export. Those also show context across follow-up questions, an off-topic refusal, and an order refusal. I keep them separate from the later rubric checks.

## Rubric model exception

The rubric requests a Gemini 2.0 or 2.5 search model. Google retired the general-purpose Gemini 2.0 and 2.5 models on this backend. My lab returned `404 NOT_FOUND` for `gemini-2.5-flash`. I use the supported `gemini-3.5-flash-lite` replacement and documented this. See [Google's model lifecycle](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/model-versions).
