# Small Python image that runs run_etl.py, so you don't need Python on your PC.
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Copilot agent packages in their own layer: changing them does not re-download the base packages.
# The pip cache mount keeps finished downloads if a slow connection makes the build fail half-way.
COPY requirements-agent.txt .
#   xxhash (needed by langgraph) is installed first on its own: on a flaky connection pip
#   otherwise reports a failed xxhash download as "ResolutionImpossible".
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --retries 10 --timeout 120 "xxhash>=3.5" && \
    pip install --retries 10 --timeout 120 -r requirements-agent.txt
# The project folder is mounted at /app by docker-compose, so code and data stay on your PC.
ENTRYPOINT ["python", "run_etl.py"]
