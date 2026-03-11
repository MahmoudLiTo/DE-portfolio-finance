cat > scripts/spark_submit.sh <<'EOF'
#!/usr/bin/env bash
set -euo pipefail

# One Spark submit wrapper for all jobs.
#
# Usage:
#   ./scripts/spark_submit.sh spark/jobs/smoke_minio.py
#   WITH_POSTGRES=true ./scripts/spark_submit.sh spark/jobs/smoke_postgres.py
#   ./scripts/spark_submit.sh spark/jobs/my_job.py -- --date 2026-02-28 --tickers SPY,AAPL
#
# Everything after `--` is passed to the Python script.

JOB_PATH="${1:-}"
shift || true

if [[ -z "$JOB_PATH" ]]; then
  echo "ERROR: Missing job path."
  echo "Usage: $0 <path-to-job.py> [-- <job-args>...]"
  exit 1
fi

if [[ ! -f "$JOB_PATH" ]]; then
  echo "ERROR: File not found: $JOB_PATH"
  exit 1
fi

# Load env vars from .env (host-side) so we can pass them into the container command.
if [[ -f ".env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
else
  echo "ERROR: .env not found in repo root."
  exit 1
fi

SPARK_MASTER_CONTAINER="$(docker compose ps -q spark-master)"
if [[ -z "$SPARK_MASTER_CONTAINER" ]]; then
  echo "ERROR: spark-master container not found. Did you run: docker compose up -d ?"
  exit 1
fi

MASTER_URL="${SPARK_MASTER_URL:-spark://spark-master:7077}"

# Job args after `--`
JOB_ARGS=()
if [[ "${1:-}" == "--" ]]; then
  shift
  JOB_ARGS=("$@")
fi

# Required for MinIO auth (s3a access/secret keys)
: "${MINIO_ROOT_USER:?MINIO_ROOT_USER is required in .env}"
: "${MINIO_ROOT_PASSWORD:?MINIO_ROOT_PASSWORD is required in .env}"

WITH_POSTGRES="${WITH_POSTGRES:-false}"

# Build optional Postgres flags
PG_FLAGS=""
PG_PACKAGES=""
if [[ "$WITH_POSTGRES" == "true" ]]; then
  : "${POSTGRES_DB:?POSTGRES_DB is required in .env}"
  : "${POSTGRES_USER:?POSTGRES_USER is required in .env}"
  : "${POSTGRES_PASSWORD:?POSTGRES_PASSWORD is required in .env}"

  # Add JDBC driver (needed for df.write.jdbc / spark.read.jdbc)
  PG_PACKAGES="--packages org.postgresql:postgresql:42.7.3"

  # Pass DB info as Spark conf so jobs can read from spark.conf.get(...)
  PG_FLAGS="--conf spark.postgres.db=$POSTGRES_DB --conf spark.postgres.user=$POSTGRES_USER --conf spark.postgres.password=$POSTGRES_PASSWORD"
fi

echo "Submitting Spark job:"
echo "  Job:          $JOB_PATH"
echo "  Master:       $MASTER_URL"
echo "  WITH_POSTGRES $WITH_POSTGRES"
if [[ ${#JOB_ARGS[@]} -gt 0 ]]; then
  echo "  Args:         ${JOB_ARGS[*]}"
fi

# Run spark-submit inside the spark-master container.
# spark-defaults.conf already contains:
# - S3A endpoint, path-style, SSL off
# - Ivy directory
# - Hadoop AWS packages (for s3a://)
# So here we only pass secret creds (and optional Postgres JDBC).
docker exec -it "$SPARK_MASTER_CONTAINER" bash -lc "
  /opt/spark/bin/spark-submit \
    --master '$MASTER_URL' \
    --conf spark.hadoop.fs.s3a.access.key='$MINIO_ROOT_USER' \
    --conf spark.hadoop.fs.s3a.secret.key='$MINIO_ROOT_PASSWORD' \
    $PG_PACKAGES \
    $PG_FLAGS \
    /workspace/$JOB_PATH ${JOB_ARGS[*]:-}
"
EOF

chmod +x scripts/spark_submit.sh