import argparse
import gzip
import json
import time
from datetime import datetime, timezone
from typing import Dict, Any

import requests

from extract.common.config import get_env
from extract.common.minio_client import put_bytes, object_exists

FRED_BASE = "https://api.stlouisfed.org/fred"


def parse_args():
    parser = argparse.ArgumentParser(description="Extract FRED series observations into MinIO bronze.")
    parser.add_argument("--date", required=True, help="Extraction date in YYYY-MM-DD")
    parser.add_argument("--series", required=True, help="Comma-separated series ids, e.g. FEDFUNDS,CPIAUCSL,UNRATE")
    parser.add_argument("--force", action="store_true", help="Overwrite existing bronze objects if present")
    return parser.parse_args()


def _request_json(path: str, params: Dict[str, Any], max_retries: int = 5) -> Dict[str, Any]:
    """
    Generic FRED request helper with retries on 429/5xx.
    """
    url = f"{FRED_BASE}{path}"

    for attempt in range(1, max_retries + 1):
        r = requests.get(url, params=params, timeout=30)

        if r.status_code in (429, 500, 502, 503, 504):
            wait_s = min(2 ** (attempt - 1), 30)
            print(f"[WARN] FRED {r.status_code} {path}. Attempt {attempt}/{max_retries}. Retrying in {wait_s}s...")
            time.sleep(wait_s)
            continue

        if r.status_code != 200:
            raise RuntimeError(f"FRED API error {r.status_code} {path}: {r.text}")

        return r.json()

    raise RuntimeError(f"FRED API retries exhausted for {path}")


def fetch_series_observations(series_id: str, date_str: str, api_key: str) -> Dict[str, Any]:
    """
    Pull observations for a single date window [date_str, date_str].
    """
    params = {
        "series_id": series_id,
        "api_key": api_key,
        "file_type": "json",
        "observation_start": date_str,
        "observation_end": date_str,
    }
    return _request_json("/series/observations", params=params)


def wrap_with_metadata(series_id: str, date_str: str, data: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "source": "fred",
        "dataset": "series_observations",
        "endpoint": "/fred/series/observations",
        "params": {"series_id": series_id, "date": date_str},
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "data": data,
    }


def to_gzip_bytes(obj: Dict[str, Any]) -> bytes:
    raw = json.dumps(obj).encode("utf-8")
    return gzip.compress(raw)


def make_key(series_id: str, date_str: str) -> str:
    return f"fred/series_observations/series={series_id}/date={date_str}/payload.json.gz"


def main():
    args = parse_args()

    api_key = get_env("FRED_API_KEY")
    date_str = args.date
    series_list = [s.strip().upper() for s in args.series.split(",") if s.strip()]

    for series_id in series_list:
        key = make_key(series_id, date_str)

        if not args.force and object_exists("bronze", key):
            print(f"[INFO] Already exists, skipping: s3://bronze/{key} (use --force to overwrite)")
            continue

        data = fetch_series_observations(series_id, date_str, api_key)
        record = wrap_with_metadata(series_id, date_str, data)
        gz = to_gzip_bytes(record)

        put_bytes("bronze", key, gz, content_type="application/gzip")
        print(f"[OK] Wrote s3://bronze/{key}")


if __name__ == "__main__":
    main()