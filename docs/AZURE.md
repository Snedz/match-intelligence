# Deploying this on Azure

**Status, stated plainly: this project is not deployed on Azure.** There is no
Azure subscription behind it, so nothing here has been run against a live
Foundry endpoint or a live Container Apps revision. What follows is the
deployment path the code is written for, with the exact commands, so that the
gap is a missing subscription and not a missing design.

The brief for this challenge says that an in-process pipeline with
WebSocket/SSE is acceptable "if documented as the Azure-shaped design". This
page is that documentation. It is also more than that: the code already takes
a Foundry endpoint and a credential from the environment, and the credential
selection already switches to managed identity when the process is running
inside Azure.

## What is deployed, and what is not

| | Status |
|---|---|
| The pipeline, the QA guardrail, the calibration | **Working, offline, verified** — 56 tests |
| The MCP server | **Working, offline, verified** — speaks MCP over stdio |
| The static export on GitHub Pages | **Working** — the Pages workflow in `.github/workflows/pages.yml` |
| Microsoft Foundry model calls | **Written, never executed** — no project endpoint has been connected |
| Azure Container Apps | **Not deployed** — no subscription |

Nothing in the repository claims otherwise. The pitch says the same thing.

## The topology

```
                       ┌───────────────────────────────────────┐
  synthetic events ───▶│  Container Apps: match-intelligence    │
  (in-process now,     │    python -m itg.web                  │
   Event Hubs later)   │    FastAPI + the static export        │
                       └───────────────┬───────────────────────┘
                                       │  reads the shared match state
                       ┌───────────────▼───────────────────────┐
                       │  Container Apps: match-intelligence-mcp │
                       │    python -m itg.mcp   (MCP, stdio→TCP)│
                       └───────────────┬───────────────────────┘
                                       │  FoundryChatClient, managed identity
                       ┌───────────────▼───────────────────────┐
                       │  Azure AI Foundry: a gpt-4o-mini class  │
                       │  model, called only by the Story agent │
                       └───────────────────────────────────────┘
```

One image serves both roles; the command at the end of the `Dockerfile`
chooses. The MCP server is the same process shape an agent tool server runs
in, and it is the surface a judge's AI agent uses to interrogate the match.

## The commands

```bash
# 1. A resource group and a Container Apps environment
az group create -n mission-winning -l eastus
az containerapp env create -n mission-winning-env \
  -g mission-winning -l eastus

# 2. Build and publish the image
az acr create --resource-group mission-winning --name missionwinning --sku Basic
az acr build -r missionwinning -t mission-winning .
az acr import -r missionwinning -n missionwinning \
  --image mission-winning:latest --source mission-winning:latest

# 3. The web app: ingress on, no auth (the demo has to be open to judges)
az containerapp create -g mission-winning -n match-intelligence \
  --environment mission-winning-env \
  --image missionwinning.azurecr.io/mission-winning:latest \
  --registry-server missionwinning.azurecr.io \
  --target-port 8000 --ingress external --transport auto \
  --min-replicas 0 --max-replicas 2 \
  --env-vars FOUNDRY_PROJECT_ENDPOINT=<your-project-endpoint> \
              FOUNDRY_MODEL=gpt-4o-mini \
  --identity-system-assigned

# 4. The MCP server, behind internal ingress, reachable by the agent
az containerapp create -g mission-winning -n match-intelligence-mcp \
  --environment mission-winning-env \
  --image missionwinning.azurecr.io/mission-winning:latest \
  --registry-server missionwinning.azurecr.io \
  --target-port 8000 --ingress internal --transport auto \
  --min-replicas 0 --max-replicas 1 \
  --command python --args "-m,itg.mcp,--tcp"
```

The web app needs `--identity-system-assigned` so the managed identity
exists; `itg/llm.py` then picks `DefaultAzureCredential` instead of
`AzureCliCredential`, because `IDENTITY_ENDPOINT` is set inside the sandbox.
No key is ever put in an environment variable or in the image.

## Running the same thing with no Azure at all

```bash
pip install -r requirements.txt
python -m itg.web            # http://127.0.0.1:8000
python -m itg.mcp --demo     # one scripted MCP exchange, printed
```

Or in a container, if Docker is available:

```bash
docker build -t mission-winning .
docker run --rm -p 8000:8000 mission-winning
```

## If the event stream has to scale

The pipeline ingests events in-process, which is the right shape for a
hackathon and for one match. The point where it would move to Azure is the
ingest boundary: `itg/agents/data_agent.py` consumes an event iterator, so
replacing `stream(match)` with an Event Hubs consumer is a one-line change at
the call site in `itg/pipeline.py`. The rest of the pipeline reads the shared
match state and does not know where the events came from.

That is the honest statement of the scaling story: the seam exists and is
named, but it has not been exercised against Event Hubs.
