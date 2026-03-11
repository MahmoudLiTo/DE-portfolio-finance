import argparse
import gzip
import json
import time
from datetime import datetime, timezone
from typing import Optional

import requests

from extract.common.config import get_env
from extract.common.minio_client import put_bytes, object_exists

POLYGON_BASE = "https://api.polygon.io"


def parse_args():
    parser = argparse.ArgumentParser(description="Extract daily OHLCV from Polygon into MinIO bronze.")
    parser.add_argument("--date", required=True, help="Date to extract in YYYY-MM-DD format")
    parser.add_argument("--tickers", required=True, help="Comma-separated tickers, e.g. SPY,AAPL,MSFT")
    parser.add_argument("--force", action="store_true", help="Overwrite existing bronze objects if present")
    return parser.parse_args()


def fetch_open_close(ticker: str, date_str: str, api_key: str, max_retries: int = 5) -> Optional[dict]:
    """
    Calls Polygon endpoint:
      /v1/open-close/{ticker}/{date}
    Returns JSON as dict, or None if data is not available (404 / non-OK status).
    Retries on 429 and transient 5xx errors.
    """
    url = f"{POLYGON_BASE}/v1/open-close/{ticker}/{date_str}"
    params = {"adjusted": "true", "apiKey": api_key}

    for attempt in range(1, max_retries + 1):
        r = requests.get(url, params=params, timeout=30)

        # Normal missing-data scenario (weekend/holiday/future date)
        if r.status_code == 404:
            print(f"[WARN] No data for {ticker} on {date_str} (404)")
            return None

        # Rate limit / transient server issues -> retry
        if r.status_code in (429, 500, 502, 503, 504):
            wait_s = min(2 ** (attempt - 1), 30)  # 1,2,4,8,16,30...
            print(f"[WARN] Polygon {r.status_code} for {ticker} {date_str}. Attempt {attempt}/{max_retries}. "
                  f"Retrying in {wait_s}s...")
            time.sleep(wait_s)
            continue

        # Anything else non-200 is a real failure
        if r.status_code != 200:
            raise RuntimeError(f"Polygon API error {r.status_code} for {ticker} {date_str}: {r.text}")

        data = r.json()

        # Some APIs return a non-OK status even with 200
        if isinstance(data, dict) and data.get("status") and data.get("status") != "OK":
            print(f"[WARN] Polygon returned status={data.get('status')} for {ticker} on {date_str}")
            return None

        return data

    raise RuntimeError(f"Polygon API retries exhausted for {ticker} {date_str}")


def wrap_with_metadata(source: str, ticker: str, date_str: str, endpoint: str, data: dict) -> dict:
    return {
        "source": source,
        "endpoint": endpoint,
        "params": {"ticker": ticker, "date": date_str, "adjusted": True},
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "data": data,
    }


def to_gzip_bytes(obj: dict) -> bytes:
    raw = json.dumps(obj).encode("utf-8")
    return gzip.compress(raw)


def main():
    args = parse_args()

    api_key = get_env("POLYGON_API_KEY")
    date_str = args.date
    tickers = [t.strip().upper() for t in args.tickers.split(",") if t.strip()]

    for ticker in tickers:
        key = f"polygon/ticker={ticker}/date={date_str}/payload.json.gz"

        # Idempotency: skip if already extracted
        if not args.force and object_exists("bronze", key):
            print(f"[INFO] Already exists, skipping: s3://bronze/{key} (use --force to overwrite)")
            continue

        data = fetch_open_close(ticker, date_str, api_key)
        if data is None:
            continue

        record = wrap_with_metadata("polygon", ticker, date_str, "v1/open-close", data)
        gz = to_gzip_bytes(record)

        put_bytes("bronze", key, gz, content_type="application/gzip")
        print(f"[OK] Wrote s3://bronze/{key}")


if __name__ == "__main__":
    main()