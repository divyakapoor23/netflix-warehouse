import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from src.ingestion.tmdb.client import TMDBClient
from src.utils.logger import setup_logging

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[3]
RAW_DIR = PROJECT_ROOT / "data" / "raw" / "tmdb" / "genres"

def extract_genres():
    """Extract official movie and TV genre reference data."""

    client = TMDBClient()
    run_id = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )
    output_dir = RAW_DIR/run_id
    output_dir.mkdir(parents=True, exist_ok=False)

    for media_type in ["movie", "tv"]:
        data = client.get(
            f"genre/{media_type}/list",
            params={"language": "en"}
        )
        file_path = output_dir / f"{media_type}_genres.json"
        file_path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )

        logger.info(
            "Genres extracted | media_type=%s | total=%s",
            media_type,
            len(data["genres"])
        )

    return output_dir


if __name__ == "__main__":
    setup_logging()

    output_dir = extract_genres()
    print(f"Extraction completed: {output_dir}")