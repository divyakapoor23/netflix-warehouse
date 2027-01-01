import pandas as pd
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]

RAW_DIR = (
    PROJECT_ROOT / "data" / "raw" / "netflix" / "top10"
)

OUTPUT_DIR = (
    PROJECT_ROOT / "data" / "processed" / "netflix"
)


def build_title_inventory():

    global_data = pd.read_csv(
        RAW_DIR / "all-weeks-global.tsv",
        sep="\t"
    )

    country_data = pd.read_csv(
        RAW_DIR / "all-weeks-countries.tsv",
        sep="\t"
    )

    columns = [
        "show_title",
        "season_title",
        "category"
    ]

    global_titles = global_data[columns].copy()
    country_titles = country_data[columns].copy()

    global_titles["source"] = "global"
    country_titles["source"] = "country"

    combined = pd.concat(
        [global_titles, country_titles],
        ignore_index=True
    )

    # Identify movies and TV shows
    combined["media_type"] = combined["category"].map(
        lambda category:
        "movie" if category.startswith("Films")
        else "tv" if category.startswith("TV")
        else "unknown"
    )

    if (combined["media_type"] == "unknown").any():
        raise ValueError("Unexpected Netflix category")

    combined["season_title"] = (
        combined["season_title"].fillna("")
    )

    inventory = (
        combined[
            ["show_title", "season_title", "media_type"]
        ]
        .drop_duplicates()
        .sort_values(
            ["media_type", "show_title", "season_title"]
        )
        .reset_index(drop=True)
    )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    inventory.to_csv(
        OUTPUT_DIR / "top10_title_inventory.csv",
        index=False
    )

    print("Global records:", len(global_data))
    print("Country records:", len(country_data))
    print("Inventory records:", len(inventory))
    print("\nMedia type distribution:")
    print(inventory["media_type"].value_counts())

    return inventory


if __name__ == "__main__":
    build_title_inventory()