import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from src.ingestion.tmdb.client import TMDBClient
from src.utils.logger import setup_logging


logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[3]

TMDB_DIR = PROJECT_ROOT / "data" / "raw" / "tmdb"
TV_DIR = TMDB_DIR / "tv_shows"
RAW_DIR = TMDB_DIR / "seasons"


def extract_seasons():
    """Extract season metadata from previously collected TV shows."""

    client = TMDBClient()

    # Find the latest TV show extraction run
    tv_runs = sorted(
        path for path in TV_DIR.iterdir()
        if path.is_dir()
    )

    if not tv_runs:
        raise RuntimeError("No TV show extraction runs found")

    latest_run = tv_runs[-1]

    tv_files = sorted(latest_run.glob("show_*.json"))

    if len(tv_files) != 50:
        raise RuntimeError(
            f"Expected 50 TV shows, found {len(tv_files)}"
        )

    run_id = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )

    output_dir = RAW_DIR / latest_run.name / run_id
    output_dir.mkdir(parents=True, exist_ok=False)

    extracted_seasons = set()

    for tv_file in tv_files:
        show = json.loads(
            tv_file.read_text(encoding="utf-8")
        )

        show_id = show["id"]

        for season in show["seasons"]:
            season_number = season["season_number"]

            # Exclude specials from the initial pilot
            if season_number == 0:
                continue

            season_key = (show_id, season_number)

            if season_key in extracted_seasons:
                continue

            details = client.get(
                f"tv/{show_id}/season/{season_number}"
            )

            file_path = (
                output_dir /
                f"tv_{show_id}_season_{season_number}.json"
            )

            file_path.write_text(
                json.dumps(details, indent=2, ensure_ascii=False),
                encoding="utf-8"
            )

            extracted_seasons.add(season_key)

            logger.info(
                "Season extracted | show_id=%s | "
                "season=%s | total=%s",
                show_id,
                season_number,
                len(extracted_seasons)
            )

    logger.info(
        "Season extraction completed | total=%s",
        len(extracted_seasons)
    )

    return output_dir


if __name__ == "__main__":
    setup_logging()

    output_dir = extract_seasons()

    print(f"Extraction completed: {output_dir}")