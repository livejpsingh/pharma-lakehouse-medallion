FROM python:3.11-slim

# Install Java runtime (default-jre-headless), procps, and curl
RUN apt-get update && apt-get install -y --no-install-recommends \
    default-jre-headless \
    procps \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create a non-root user for secure container execution
RUN groupadd --gid 1000 appuser \
    && useradd --uid 1000 --gid 1000 --create-home --shell /bin/bash appuser

WORKDIR /workspace

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=appuser:appuser scripts ./scripts
COPY --chown=appuser:appuser data/raw ./data/raw

# Ensure Spark/Ivy cache directory is writable by appuser
RUN mkdir -p /home/appuser/.ivy2 /data/delta /data/exports \
    && chown -R appuser:appuser /home/appuser /data /workspace

USER appuser

ENV HOME=/home/appuser

CMD ["python", "scripts/run_all.py"]
