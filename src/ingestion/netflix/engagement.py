import re
import pandas as pd
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]

RAW_DIR = (
    PROJECT_ROOT / "data" / "raw" / "netflix" / "engagement"
)

OUTPUT_DIR = (
    PROJECT_ROOT / "data" / "processed" / "netflix"
)


COLUMN_MAPPING = {
    "Title": "raw_title",
    "Available Globally?": "available_globally",
    "Release Date": "release_date",
    "Hours Viewed": "hours_viewed",
    "Runtime": "runtime",
    "Views": "views"
}


MEDIA_TYPES = {
    "TV": "tv",
    "Shows": "tv",
    "Film": "movie",
    "Movies": "movie",
    "Engagement": "unknown"
}


def get_reporting_period(filename):

    match = re.search(
        r"(20\d{2})(Jan-Jun|Jul-Dec)",
        filename
    )

    if not match:
        raise ValueError(
            f"Cannot identify reporting period: {filename}"
        )

    year, period = match.groups()

    half = "H1" if period == "Jan-Jun" else "H2"

    return f"{year}_{half}"


def combine_engagement_reports():

    files = sorted(
        file for file in RAW_DIR.glob("*.xlsx")
        if not file.name.startswith("~$")
    )

    if len(files) != 7:
        raise ValueError(f"Expected 7 reports, found {len(files)}")

    frames = []
    rejected_frames = []

    for file in files:

        period = get_reporting_period(file.name)

        with pd.ExcelFile(file) as workbook:

            for sheet in workbook.sheet_names:

                if sheet not in MEDIA_TYPES:
                    raise ValueError(f"Unexpected sheet: {sheet}")

                data = pd.read_excel(
                    workbook,
                    sheet_name=sheet,
                    header=5
                )

                # Remove empty Excel spacer columns
                data = data.loc[
                    :, ~data.columns.astype(str).str.startswith("Unnamed")
                ]

                data = data.rename(columns=COLUMN_MAPPING)

                required = [
                    "raw_title",
                    "available_globally",
                    "release_date",
                    "hours_viewed"
                ]

                missing = set(required) - set(data.columns)

                if missing:
                    raise ValueError(
                        f"Missing columns in {file.name}: {missing}"
                    )

                # Preserve unavailable historical attributes
                for column in ["runtime", "views"]:
                    if column not in data.columns:
                        data[column] = pd.NA

                # Preserve data lineage
                data["reporting_period"] = period
                data["media_type"] = MEDIA_TYPES[sheet]
                data["source_file"] = file.name
                data["source_sheet"] = sheet
                data["source_row"] = data.index + 7

                # Standardize numeric attributes
                for column in ["hours_viewed", "views"]:
                    data[column] = pd.to_numeric(
                        data[column].astype("string").str.replace(
                            ",", "", regex=False
                        ),
                        errors="coerce"
                    )

                # Remove entirely empty rows
                data = data.dropna(
                    subset=["raw_title", "hours_viewed"],
                    how="all"
                )

                # Quarantine rows missing essential information
                invalid = (
                    data["raw_title"].isna()
                    | data["hours_viewed"].isna()
                )

                rejected_frames.append(data[invalid].copy())
                valid_data = data[~invalid].copy()

                frames.append(valid_data)

                print(
                    f"{period} | {sheet} | "
                    f"Valid: {len(valid_data)} | "
                    f"Rejected: {invalid.sum()}"
                )

    combined = pd.concat(frames, ignore_index=True)
    rejected = pd.concat(rejected_frames, ignore_index=True)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    combined.to_csv(
        OUTPUT_DIR / "engagement_combined.csv",
        index=False
    )

    rejected.to_csv(
        OUTPUT_DIR / "engagement_rejected.csv",
        index=False
    )

    print("\nTotal valid records:", len(combined))
    print("Total rejected records:", len(rejected))

    print("\nRecords by reporting period:")
    print(combined["reporting_period"].value_counts().sort_index())

    print("\nRecords by media type:")
    print(combined["media_type"].value_counts())

    return combined


if __name__ == "__main__":
    combine_engagement_reports()