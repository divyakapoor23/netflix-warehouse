from src.ingestion.tmdb.related import extract_related
from src.utils.logger import setup_logging


def extract_keywords():
    return extract_related(
        resource="keywords",
        endpoints={
            "movie": "keywords",
            "tv": "keywords"
        }
    )


if __name__ == "__main__":
    setup_logging()

    output_dir = extract_keywords()

    print(f"Extraction completed: {output_dir}")