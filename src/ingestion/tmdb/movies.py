import json 
import logging 
from datetime import datetime, timezone
from pathlib import Path

from src.ingestion.tmdb.client import TMDBClient
from src.utils.logger import setup_logging

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[3]
RAW_DIR = PROJECT_ROOT / "data" / "raw" / "tmdb" / "movies"

def extract_movies(limit=50):
    """Extract and store raw movie metadata."""

    client = TMDBClient()

    run_id = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )

    output_dir = RAW_DIR / run_id
    output_dir.mkdir(parents=True, exist_ok=False)

    extracted_ids = set()

    for page in client.paginate(
        "discover/movie",
        params={
            "sort_by": "popularity.desc",
            "include_adult": "false"
        },
        max_pages=5
    ):
        # Preserve the original discovery response
        discovery_file = (
            output_dir / f"discovery_page_{page['page']}.json"
        )

        discovery_file.write_text(
            json.dumps(page, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )

        for movie in page["results"]:
            movie_id = movie["id"]

            if movie_id in extracted_ids:
                continue

            # Extract detailed movie metadata
            details = client.get(f"movie/{movie_id}")

            # Save the raw response
            file_path = output_dir / f"movie_{movie_id}.json"

            file_path.write_text(
                json.dumps(details, indent=2, ensure_ascii=False),
                encoding="utf-8"
            )

            extracted_ids.add(movie_id)

            logger.info(
                "Movie extracted | id=%s | progress=%s/%s",
                movie_id,
                len(extracted_ids),
                limit
            )

            if len(extracted_ids) >= limit:
                return output_dir

    # This must be outside BOTH loops
    raise RuntimeError(
        f"Expected {limit} movies but extracted "
        f"{len(extracted_ids)}"
    )

if __name__ == "__main__":
    setup_logging()

    output_dir = extract_movies(limit=50)

    print(f"Extraction completed: {output_dir}")