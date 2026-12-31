import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from src.ingestion.tmdb.client import TMDBClient
from src.utils.logger import setup_logging

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[3]
TMDB_DIR = PROJECT_ROOT / "data" / "raw" / "tmdb"

def extract_related(resource, endpoints, expected_count=50):
    """Extract related metadata for movies and TV shows."""

    client = TMDBClient()

    sources = [
        ("movie", "movies", "movie_*.json"),
        ("tv", "tv_shows", "show_*.json"),
    ]
    validated_sources = []

    for media_type, folder, file_pattern in sources:
        source_dir = TMDB_DIR / folder

        runs = sorted(
            path for path in source_dir.iterdir()
            if path.is_dir()
        )

        if not runs:
            raise RuntimeError(f"No runs found for {folder}")

        latest_run = runs[-1]
        files = sorted(latest_run.glob(file_pattern))

        if len(files) != expected_count:
            raise RuntimeError(
                f"Expected {expected_count} records "
                f"but found {len(files)} in {folder}"
            )

        validated_sources.append((media_type, latest_run, files))

    run_id = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )
    output_dir = TMDB_DIR / resource / run_id
    output_dir.mkdir(parents=True, exist_ok=False)

    total = 0

    for media_type, latest_run, files in validated_sources:
        media_dir = output_dir / media_type / latest_run.name
        media_dir.mkdir(parents=True, exist_ok=False)

        for file in files:

            content = json.loads(
                file.read_text(encoding="utf-8")
            )

            content_id = content["id"]

            data = client.get(
                f"{media_type}/{content_id}/"
                f"{endpoints[media_type]}"
            )

            file_path = (
                media_dir /
                f"{media_type}_{content_id}_{resource}.json"
            )

            file_path.write_text(
                json.dumps(
                    data,
                    indent=2,
                    ensure_ascii=False
                ),
                encoding="utf-8"
            )

            total += 1

            logger.info(
                "%s extracted | type=%s | id=%s | total=%s",
                resource,
                media_type,
                content_id,
                total
            )

    return output_dir
