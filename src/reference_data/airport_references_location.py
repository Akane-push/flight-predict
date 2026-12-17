import os
from pathlib import Path

from dotenv import load_dotenv

AIRPORT_REFERENCES_FILE = "airports_references.parquet"


def airport_references_path() -> Path:
    """The references live in the shared data folder, outside the repository."""
    load_dotenv()
    folder = os.getenv("REFERENCE_PATH")
    if not folder:
        raise ValueError("REFERENCE_PATH is not set")
    return Path(folder) / AIRPORT_REFERENCES_FILE
