FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ca-certificates \
    cron \
    tzdata \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install
COPY python/requirements.txt ./python/requirements.txt
RUN pip install --no-cache-dir -r python/requirements.txt

# Copy codebase
COPY python/ ./python/
COPY weeks/ ./weeks/
COPY data/ ./data/ 2>/dev/null || true

# Setup execution directories
RUN mkdir -p output data/deals logs

# Make CLI executable
RUN chmod +x python/cli.py

# Default execution runs weekly end-to-end pipeline
ENTRYPOINT ["python3", "python/cli.py"]
CMD ["run-weekly"]
