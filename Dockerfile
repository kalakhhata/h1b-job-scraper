# Slim Python base — jobspy + lxml need a few system libs
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# lxml needs libxml2/libxslt; build-essential covers the rest of the wheels
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        libxml2-dev \
        libxslt1-dev \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install deps first for layer caching
COPY requirements.txt .
RUN pip install --upgrade pip \
    && pip install pydantic \
    && pip install -r requirements.txt

# App code
COPY . .

# Data dir is created at runtime by config.py, but pre-create for clarity
RUN mkdir -p data/jobs

# Default: one-off scrape. Override with `docker run ... python main.py` for scheduled mode.
CMD ["python", "main.py", "--test"]
