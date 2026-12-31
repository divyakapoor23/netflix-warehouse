import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from src.ingestion.tmdb.client import TMDBClient
from src.utils.logger import setup_logging


logger = logging.getLogger("src.ingestion.tmdb.collections")

PROJECT_ROOT = Path(__file__).resolve().parents[3]

TMDB_DIR = PROJECT_ROOT / "data" / "raw" / "tmdb"
MOVIE_DIR = TMDB_DIR / "movies"
RAW_DIR = TMDB_DIR / "collections"


def extract_collections():
    """Extract unique movie collections and franchises."""

    client = TMDBClient()

    runs = sorted(
        path for path in MOVIE_DIR.iterdir()
        if path.is_dir()
    )

    if not runs:
        raise RuntimeError("No movie extraction runs found")

    latest_run = runs[-1]

    movie_files = sorted(
        latest_run.glob("movie_*.json")
    )

    if len(movie_files) != 50:
        raise RuntimeError(
            f"Expected 50 movies, found {len(movie_files)}"
        )

    run_id = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )

    output_dir = RAW_DIR / latest_run.name / run_id
    output_dir.mkdir(parents=True, exist_ok=False)

    collection_ids = set()

    for movie_file in movie_files:

        movie = json.loads(
            movie_file.read_text(encoding="utf-8")
        )

        collection = movie["belongs_to_collection"]

        # Standalone movies do not have a collection
        if collection is None:
            continue

        collection_id = collection["id"]

        # Avoid duplicate collection requests
        if collection_id in collection_ids:
            continue

        details = client.get(
            f"collection/{collection_id}"
        )

        file_path = (
            output_dir /
            f"collection_{collection_id}.json"
        )

        file_path.write_text(
            json.dumps(details, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )

        collection_ids.add(collection_id)

        logger.info(
            "Collection extracted | id=%s | total=%s",
            collection_id,
            len(collection_ids)
        )

    logger.info(
        "Collection extraction completed | total=%s",
        len(collection_ids)
    )

    return output_dir


if __name__ == "__main__":
    setup_logging()

    output_dir = extract_collections()

    print(f"Extraction completed: {output_dir}")