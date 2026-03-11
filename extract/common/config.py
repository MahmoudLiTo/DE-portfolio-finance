import os
from dotenv import load_dotenv

# Load .env once when this module is imported
load_dotenv()


def get_env(name: str) -> str:
    value = os.environ.get(name)
    if value is None:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value