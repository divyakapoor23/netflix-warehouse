import pandas as pd
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]

RAW_DIR = (
    PROJECT_ROOT / "data" / "raw" / "netflix" / "engagement"
)


def profile_engagement():

    files = sorted(
        file for file in RAW_DIR.glob("*.xlsx")
        if not file.name.startswith("~$")
    )

    print(f"Total Excel files: {len(files)}")

    for file in files:

        print(f"\n{'=' * 70}")
        print(f"File: {file.name}")

        with pd.ExcelFile(file) as workbook:

            for sheet in workbook.sheet_names:

                print(f"\nSheet: {sheet}")

                preview = pd.read_excel(
                    workbook,
                    sheet_name=sheet,
                    header=None,
                    nrows=12
                )

                for index, row in preview.iterrows():

                    values = [
                        str(value).strip()
                        for value in row
                        if pd.notna(value)
                    ]

                    if any(
                        value.lower() == "title"
                        for value in values
                    ):
                        print(f"Header row: {index}")
                        print(f"Columns: {values}")
                        print("\nSample titles:")

                        print(
                            preview.iloc[index + 1:index + 4, :3]
                            .to_string(index=False, header=False)
                        )

                        break

                else:
                    print("Title header not detected")


if __name__ == "__main__":
    profile_engagement()