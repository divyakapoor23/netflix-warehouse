import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from src.ingestion.tmdb.client import TMDBClient
from src.utils.logger import setup_logging


logger = logging.getLogger("src.ingestion.tmdb.credits")

PROJECT_ROOT = Path(__file__).resolve().parents[3]

TMDB_DIR = PROJECT_ROOT / "data" / "raw" / "tmdb"
RAW_DIR = TMDB_DIR / "credits"


def extract_credits():
    """Extract movie and TV show cast and crew."""

    client = TMDBClient()

    sources = [
        ("movie", "movies", "credits", "movie_*.json"),
        ("tv", "tv_shows", "aggregate_credits", "show_*.json"),
    ]

    validated_sources = []
    for media_type, folder, endpoint, file_pattern in sources:
        source_dir = TMDB_DIR / folder
        runs = sorted(
            path for path in source_dir.iterdir()
            if path.is_dir()
        )

        if not runs:
            raise RuntimeError(
                f"No extraction runs found for {folder}"
            )

        latest_run = runs[-1]
        files = sorted(latest_run.glob(file_pattern))
        if len(files) != 50:
            raise RuntimeError(
                f"Expected 50 {media_type} records, "
                f"found {len(files)}"
            )

        validated_sources.append(
            (media_type, endpoint, latest_run, files)
        )

    run_id = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )
    output_dir = RAW_DIR / run_id
    output_dir.mkdir(parents=True, exist_ok=False)

    total = 0

    for media_type, endpoint, latest_run, files in validated_sources:
        media_dir = output_dir / media_type / latest_run.name
        media_dir.mkdir(parents=True, exist_ok=False)

        for file in files:

            content = json.loads(
                file.read_text(encoding="utf-8")
            )

            content_id = content["id"]

            credits = client.get(
                f"{media_type}/{content_id}/{endpoint}"
            )

            file_path = (
                media_dir /
                f"{media_type}_{content_id}_credits.json"
            )

            file_path.write_text(
                json.dumps(
                    credits,
                    indent=2,
                    ensure_ascii=False
                ),
                encoding="utf-8"
            )

            total += 1

            logger.info(
                "Credits extracted | type=%s | id=%s | total=%s",
                media_type,
                content_id,
                total
            )

    return output_dir


if __name__ == "__main__":
    setup_logging()

    output_dir = extract_credits()

    print(f"Extraction completed: {output_dir}")