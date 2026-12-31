from src.ingestion.tmdb.related import extract_related
from src.utils.logger import setup_logging


def extract_watch_providers():
    """Extract regional streaming provider information."""

    return extract_related(
        resource="watch_providers",
        endpoints={
            "movie": "watch/providers",
            "tv": "watch/providers"
        }
    )


if __name__ == "__main__":
    setup_logging()

    output_dir = extract_watch_providers()

    print(f"Extraction completed: {output_dir}")