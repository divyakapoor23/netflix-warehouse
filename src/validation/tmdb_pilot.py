import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
TMDB_DIR = PROJECT_ROOT / "data" / "raw" / "tmdb"


def latest_run(directory):
    runs = sorted(
        path for path in directory.iterdir()
        if path.is_dir()
    )

    if not runs:
        raise RuntimeError(f"No runs found: {directory}")

    return runs[-1]


def read_json(file):
    data = json.loads(file.read_text(encoding="utf-8"))

    if not isinstance(data, dict):
        raise ValueError(f"Invalid JSON structure: {file}")

    return data


def validate_group(directory, expected_files):
    """Validate exact file coverage and payload identifiers."""

    actual_files = {
        file.name
        for file in directory.glob("*.json")
        if file.name != "manifest.json"
    }

    if actual_files != set(expected_files):
        raise ValueError(
            f"File mismatch in {directory}\n"
            f"Missing: {set(expected_files) - actual_files}\n"
            f"Unexpected: {actual_files - set(expected_files)}"
        )

    for filename, expected_id in expected_files.items():
        data = read_json(directory / filename)

        if expected_id is not None:
            if data.get("id") != expected_id:
                raise ValueError(f"ID mismatch: {filename}")

    print(f"PASS | {directory.name} | {len(actual_files)} files")


def validate_pilot():

    sources = {}

    # Validate movie and TV title metadata
    for media_type, folder, pattern in [
        ("movie", "movies", "movie_*.json"),
        ("tv", "tv_shows", "show_*.json"),
    ]:
        run = latest_run(TMDB_DIR / folder)

        records = [
            read_json(file)
            for file in run.glob(pattern)
        ]

        ids = {record["id"] for record in records}

        if len(records) != 50 or len(ids) != 50:
            raise ValueError(
                f"Invalid {media_type} count: {len(records)}"
            )

        sources[media_type] = (run, records)

        print(f"PASS | {folder} | 50 unique records")

    # Validate title-related datasets
    for resource in [
        "credits",
        "keywords",
        "watch_providers",
        "external_ids"
    ]:
        run = latest_run(TMDB_DIR / resource)

        for media_type, (source_run, records) in sources.items():

            directory = run / media_type / source_run.name

            expected = {
                f"{media_type}_{record['id']}_{resource}.json":
                record["id"]
                for record in records
            }

            validate_group(directory, expected)

    # Validate genre reference datasets
    validate_group(
        latest_run(TMDB_DIR / "genres"),
        {
            "movie_genres.json": None,
            "tv_genres.json": None
        }
    )

    # Validate TV seasons
    tv_run, shows = sources["tv"]

    expected_seasons = {
        f"tv_{show['id']}_season_{season['season_number']}.json":
        season["id"]
        for show in shows
        for season in show["seasons"]
        if season["season_number"] != 0
    }

    validate_group(
        latest_run(TMDB_DIR / "seasons" / tv_run.name),
        expected_seasons
    )

    # Validate collections
    movie_run, movies = sources["movie"]

    expected_collections = {
        f"collection_{movie['belongs_to_collection']['id']}.json":
        movie["belongs_to_collection"]["id"]
        for movie in movies
        if movie["belongs_to_collection"] is not None
    }

    validate_group(
        latest_run(TMDB_DIR / "collections" / movie_run.name),
        expected_collections
    )

    # Validate companies and networks
    company_ids = {
        company["id"]
        for title in movies + shows
        for company in title["production_companies"]
    }

    network_ids = {
        network["id"]
        for show in shows
        for network in show["networks"]
    }

    for prefix, folder, ids in [
        ("company", "production_companies", company_ids),
        ("network", "networks", network_ids)
    ]:
        validate_group(
            latest_run(TMDB_DIR / folder),
            {
                f"{prefix}_{item_id}.json": item_id
                for item_id in ids
            }
        )

    print("\nTMDB pilot validation completed successfully.")


if __name__ == "__main__":
    validate_pilot()