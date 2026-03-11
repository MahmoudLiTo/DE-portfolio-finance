import argparse
import gzip
import json
import time
from datetime import datetime, timezone
from typing import Optional

import requests

from extract.common.config import get_env
from extract.common.minio_client import put_bytes, object_exists

FINNHUB_BASE = "https://finnhub.io/api/v1"


def parse_args():
    parser = argparse.ArgumentParser(description="Extract Finnhub datasets into MinIO bronze.")
    parser.add_argument(
        "--dataset",
        required=True,
        choices=["news", "profile", "basics"],
        help="Which Finnhub dataset to extract: news | profile | basics",
    )
    parser.add_argument("--date", required=True, help="Extraction date in YYYY-MM-DD (used for partitioning)")
    parser.add_argument("--tickers", required=True, help="Comma-separated tickers, e.g. AAPL,MSFT,TSLA")
    parser.add_argument("--force", action="store_true", help="Overwrite existing bronze objects if present")
    return parser.parse_args()


def _request_json(path: str, params: dict, max_retries: int = 5) -> dict:
    """
    Generic Finnhub request helper with retries on 429/5xx.
    """
    url = f"{FINNHUB_BASE}{path}"

    for attempt in range(1, max_retries + 1):
        r = requests.get(url, params=params, timeout=30)

        if r.status_code in (429, 500, 502, 503, 504):
            wait_s = min(2 ** (attempt - 1), 30)
            print(f"[WARN] Finnhub {r.status_code} {path}. Attempt {attempt}/{max_retries}. Retrying in {wait_s}s...")
            time.sleep(wait_s)
            continue

        if r.status_code != 200:
            raise RuntimeError(f"Finnhub API error {r.status_code} {path}: {r.text}")

        return r.json()

    raise RuntimeError(f"Finnhub API retries exhausted for {path}")


def fetch_company_news(ticker: str, date_str: str, api_key: str) -> list:
    """
    Company news for a ticker in a date window [date_str, date_str].
    Returns a list (possibly empty).
    """
    params = {"symbol": ticker, "from": date_str, "to": date_str, "token": api_key}
    data = _request_json("/company-news", params=params)
    if not isinstance(data, list):
        # Finnhub normally returns a list here
        raise RuntimeError(f"Unexpected response for company-news: {data}")
    return data


def fetch_company_profile(ticker: str, api_key: str) -> dict:
    """
    Company profile (slow-changing reference data).
    """
    params = {"symbol": ticker, "token": api_key}
    return _request_json("/stock/profile2", params=params)


def fetch_company_basic_financials(ticker: str, api_key: str) -> dict:
    """
    Company basic financials/metrics (slow-changing but rich).
    """
    params = {"symbol": ticker, "metric": "all", "token": api_key}
    return _request_json("/stock/metric", params=params)


def wrap_with_metadata(source: str, dataset: str, ticker: str, date_str: str, endpoint: str, data) -> dict:
    return {
        "source": source,
        "dataset": dataset,
        "endpoint": endpoint,
        "params": {"ticker": ticker, "date": date_str},
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "data": data,
    }


def to_gzip_bytes(obj: dict) -> bytes:
    raw = json.dumps(obj).encode("utf-8")
    return gzip.compress(raw)

def main():
    args = parse_args()

    api_key = get_env("FINNHUB_API_KEY")
    dataset = args.dataset
    date_str = args.date
    tickers = [t.strip().upper() for t in args.tickers.split(",") if t.strip()]

    for ticker in tickers:
        key = f"finnhub/{dataset}/ticker={ticker}/date={date_str}/payload.json.gz"

        if not args.force and object_exists("bronze", key):
            print(f"[INFO] Already exists, skipping: s3://bronze/{key} (use --force to overwrite)")
            continue

        # Route to the right extractor
        if dataset == "news":
            data = fetch_company_news(ticker, date_str, api_key)
            endpoint = "/company-news"
        elif dataset == "profile":
            data = fetch_company_profile(ticker, api_key)
            endpoint = "/stock/profile2"
        elif dataset == "basics":
            data = fetch_company_basic_financials(ticker, api_key)
            endpoint = "/stock/metric"
        else:
            raise RuntimeError(f"Unsupported dataset: {dataset}")

        # For news, empty list is normal. For profile/basics, empty dict might happen for unsupported tickers.
        if data is None:
            print(f"[WARN] No data returned for {dataset} {ticker} {date_str}")
            continue

        record = wrap_with_metadata("finnhub", dataset, ticker, date_str, endpoint, data)
        gz = to_gzip_bytes(record)

        put_bytes("bronze", key, gz, content_type="application/gzip")
        print(f"[OK] Wrote s3://bronze/{key}")


if __name__ == "__main__":
    main()