# Finance Portfolio

Local data engineering portfolio project for ingesting market and macroeconomic data, landing raw payloads in object storage, processing with Spark, and preparing a warehouse-serving layer in Postgres.

## Architecture

The project is structured around a simple lakehouse-style flow:

1. Extract data from external APIs.
2. Store raw payloads in MinIO buckets using bronze-style object keys.
3. Use Spark for validation and transformation jobs.
4. Load curated outputs into Postgres for serving and downstream analytics.
5. Reserve dbt and warehouse directories for modeling and consumption layers.

Current sources:

- Polygon for market OHLCV data
- Finnhub for company news, profiles, and basic financials
- FRED for macroeconomic series observations

## Repository Layout

```text
.
|-- docker-compose.yml         # Local platform: MinIO, Postgres, Spark, Jupyter, pgAdmin
|-- requirements.txt          # Python dependencies for host-side extract jobs
|-- extract/
|   |-- common/               # Shared config and MinIO client helpers
|   |-- polygon/              # Polygon extractor
|   |-- finnhub/              # Finnhub extractor
|   `-- fred/                 # FRED extractor
|-- spark/
|   |-- conf/                 # Spark defaults and connector config
|   |-- jobs/                 # Smoke tests and Spark jobs
|   `-- notebooks/            # Local exploration notebooks
|-- scripts/                  # Helper scripts
|-- dbt/                      # Reserved for dbt models and transformations
`-- warehouse/                # Reserved for serving-layer assets
```

## Local Stack

The Docker stack in docker-compose.yml starts:

- MinIO on port 9000 with console on 9001
- Postgres on port 5432
- pgAdmin on port 5050
- Spark master on 7077 with UI on 8080
- Spark worker UI on 8081
- Jupyter on port 8888

MinIO buckets are initialized automatically:

- bronze
- silver
- gold

## Prerequisites

- Docker Desktop with Compose support
- Python 3.11
- API keys for Polygon, Finnhub, and FRED

## Getting Started

### 1. Create your environment file

Copy .env.example to .env and fill in the required secrets.

Required values:

- MINIO_ROOT_USER
- MINIO_ROOT_PASSWORD
- POSTGRES_PASSWORD
- PGADMIN_DEFAULT_PASSWORD
- POLYGON_API_KEY
- FRED_API_KEY
- FINNHUB_API_KEY

### 2. Create and activate a virtual environment

PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Start the local platform

```powershell
docker compose up -d
```

### 4. Verify service endpoints

- MinIO API: http://localhost:9000
- MinIO console: http://localhost:9001
- Postgres: localhost:5432
- pgAdmin: http://localhost:5050
- Spark master UI: http://localhost:8080
- Spark worker UI: http://localhost:8081
- Jupyter: http://localhost:8888

## Running Extract Jobs

Run extractors from the repository root with the virtual environment activated.

### Polygon

```powershell
python -m extract.polygon.run --date 2026-03-01 --tickers SPY,AAPL,MSFT
```

### Finnhub

```powershell
python -m extract.finnhub.run --dataset news --date 2026-03-01 --tickers AAPL,MSFT
python -m extract.finnhub.run --dataset profile --date 2026-03-01 --tickers AAPL,MSFT
python -m extract.finnhub.run --dataset basics --date 2026-03-01 --tickers AAPL,MSFT
```

### FRED

```powershell
python -m extract.fred.run --date 2026-03-01 --series FEDFUNDS,CPIAUCSL,UNRATE
```

Extractors write compressed raw payloads into MinIO bronze objects such as:

- s3://bronze/polygon/ticker=SPY/date=2026-03-01/payload.json.gz
- s3://bronze/finnhub/news/ticker=AAPL/date=2026-03-01/payload.json.gz
- s3://bronze/fred/series_observations/series=FEDFUNDS/date=2026-03-01/payload.json.gz

## Spark Validation

Current Spark jobs are smoke tests that validate infrastructure wiring.

### MinIO smoke test

Writes Parquet to the silver bucket and reads it back:

```powershell
docker compose exec spark-master /opt/spark/bin/spark-submit /workspace/spark/jobs/smoke_minio.py
```

### Postgres smoke test

Writes a small DataFrame into Postgres and reads it back:

```powershell
docker compose exec spark-master /opt/spark/bin/spark-submit \
	--packages org.postgresql:postgresql:42.7.3 \
	--conf spark.postgres.db=analytics \
	--conf spark.postgres.user=analytics_user \
	--conf spark.postgres.password=<your-password> \
	/workspace/spark/jobs/smoke_postgres.py
```

## Jupyter

Jupyter runs in the same Docker network as Spark and MinIO. It is intended for exploration, ad hoc Spark checks, and early transformation work.

Access it at http://localhost:8888.

## Current Project Status

Implemented:

- Local platform orchestration with Docker Compose
- Host-side Python extractors for three data sources
- Bronze object landing in MinIO
- Spark smoke tests for MinIO and Postgres connectivity

Planned or placeholder areas:

- dbt models in dbt/
- Curated warehouse assets in warehouse/
- Additional Spark transformation jobs beyond smoke tests
- Formal tests and orchestration

## Safe GitHub Publishing

This repository is prepared to publish with:

- .env ignored
- .venv ignored
- Python caches ignored
- notebook checkpoints ignored
- future dbt build artifacts ignored

Before pushing, sanity check:

```powershell
git status
```

If you previously staged local environment files, unstage them before pushing.

## Next Steps

Recommended improvements after the initial GitHub push:

- Add dbt models for silver and gold layers
- Add a reproducible Spark submit wrapper for local jobs
- Add tests for extractor helpers and API response handling
- Add a sample analytics question and final dashboard or notebook walkthrough
