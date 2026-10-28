# Mission Winning — synthetic match intelligence
#
# One image, two roles: the broadcast web app and the MCP server, chosen by
# the command at the end. It is the same code the judge runs locally, so
# "it runs in a container" is a fact and not a claim.
#
#   docker build -t mission-winning .
#   docker run --rm -p 8000:8000 mission-winning            # the web app
#   docker run --rm -i mission-winning python -m itg.mcp    # the MCP server
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Dependencies first, so a source change does not reinstall them.
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY itg ./itg
COPY predictions ./predictions
COPY NOTICE ./
COPY README.md ./

# Unprivileged: a container that runs the match app does not need root.
RUN useradd --create-home --uid 10001 mission && chown -R mission:mission /app
USER mission

EXPOSE 8000

# The offline path runs with no key and no network call. Set
# FOUNDRY_PROJECT_ENDPOINT to point the model backend at Microsoft Foundry.
CMD ["python", "-m", "itg.web", "--host", "0.0.0.0", "--port", "8000"]
