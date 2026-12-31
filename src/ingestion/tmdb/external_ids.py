from src.ingestion.tmdb.related import extract_related
from src.utils.logger import setup_logging


def extract_external_ids():
    """Extract external identifiers for movies and TV shows."""

    return extract_related(
        resource="external_ids",
        endpoints={
            "movie": "external_ids",
            "tv": "external_ids"
        }
    )


if __name__ == "__main__":
    setup_logging()

    output_dir = extract_external_ids()

    print(f"Extraction completed: {output_dir}")