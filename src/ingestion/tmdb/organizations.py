import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from src.ingestion.tmdb.client import TMDBClient
from src.utils.logger import setup_logging


logger = logging.getLogger("src.ingestion.tmdb.organizations")

PROJECT_ROOT = Path(__file__).resolve().parents[3]
TMDB_DIR = PROJECT_ROOT / "data" / "raw" / "tmdb"


def extract_organizations():
    """Extract unique production companies and TV networks."""

    client = TMDBClient()

    company_ids = set()
    network_ids = set()

    sources = [
        ("movie", "movies", "movie_*.json"),
        ("tv", "tv_shows", "show_*.json"),
    ]

    source_runs = {}

    # Collect unique organization IDs
    for media_type, folder, file_pattern in sources:

        source_dir = TMDB_DIR / folder

        runs = sorted(
            path for path in source_dir.iterdir()
            if path.is_dir()
        )

        if not runs:
            raise RuntimeError(f"No runs found for {folder}")

        latest_run = runs[-1]
        source_runs[media_type] = latest_run.name

        files = sorted(latest_run.glob(file_pattern))

        if len(files) != 50:
            raise RuntimeError(
                f"Expected 50 {media_type} records, "
                f"found {len(files)}"
            )

        for file in files:

            content = json.loads(
                file.read_text(encoding="utf-8")
            )

            for company in content["production_companies"]:
                company_ids.add(company["id"])

            if media_type == "tv":
                for network in content["networks"]:
                    network_ids.add(network["id"])

    run_id = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )

    resources = [
        ("company", "production_companies", company_ids),
        ("network", "networks", network_ids)
    ]

    # Extract detailed organization metadata
    for endpoint, folder, ids in resources:

        output_dir = TMDB_DIR / folder / run_id
        output_dir.mkdir(parents=True, exist_ok=False)

        for organization_id in sorted(ids):

            data = client.get(
                f"{endpoint}/{organization_id}"
            )

            file_path = (
                output_dir /
                f"{endpoint}_{organization_id}.json"
            )

            file_path.write_text(
                json.dumps(
                    data,
                    indent=2,
                    ensure_ascii=False
                ),
                encoding="utf-8"
            )

            logger.info(
                "%s extracted | id=%s",
                endpoint,
                organization_id
            )

        manifest = {
            "run_id": run_id,
            "source_runs": source_runs,
            "record_count": len(ids)
        }

        (output_dir / "manifest.json").write_text(
            json.dumps(manifest, indent=2),
            encoding="utf-8"
        )

    logger.info(
        "Extraction completed | companies=%s | networks=%s",
        len(company_ids),
        len(network_ids)
    )

    return run_id


if __name__ == "__main__":
    setup_logging()

    run_id = extract_organizations()

    print(f"Extraction completed: {run_id}")