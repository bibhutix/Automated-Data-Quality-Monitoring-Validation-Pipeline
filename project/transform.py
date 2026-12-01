
import pandas as pd
import math

from pathlib import Path
from datetime import datetime


# --------------------------------------------------
# 1. PROJECT CONFIGURATION
# --------------------------------------------------

RAW_DATA_DIR = Path("data/raw") 
PROCESSED_DATA_DIR = Path("data/processed")

PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)

COMMODITIES = {
    "DCOILBRENTEU": {
        "name": "Brent Crude Oil",
        "unit": "USD/barrel"
    },
    "DCOILWTICO": {
        "name": "WTI Crude Oil",
        "unit": "USD/barrel"
    },
    "DHHNGSP": {
        "name": "Henry Hub Natural Gas",
        "unit": "USD/MMBtu"
    }
}


# --------------------------------------------------
# 2. DATA TRANSFORMATION FUNCTION
# --------------------------------------------------

def transform_commodity_data(series_id, commodity_info):

    commodity_name = commodity_info["name"]
    unit = commodity_info["unit"]

    file_path = RAW_DATA_DIR / f"{series_id}.csv"

    print("\n" + "=" * 55)
    print(f"Processing: {commodity_name}")
    print("=" * 55)

    # Check whether raw file exists

    if not file_path.exists():

        raise FileNotFoundError(
            f"Raw data file not found: {file_path}"
        )

    # Read original CSV

    df = pd.read_csv(
        file_path,
        dtype=str,
        keep_default_na=False
    )

    # Validate source columns

    required_columns = [
        "observation_date",
        series_id
    ]

    if not all(col in df.columns for col in required_columns):

        raise ValueError(
            f"Unexpected columns in {file_path}. "
            f"Expected: {required_columns}"
        )

    # --------------------------------------------------
    # Standardize column names and add metadata
    # --------------------------------------------------

    df = df.rename(
        columns={
            series_id: "source_value"
        }
    )

    df["commodity"] = commodity_name
    df["unit"] = unit
    df["source_series_id"] = series_id

    # Keep original source values for auditing

    df["source_value"] = df["source_value"].astype(str).str.strip()

    # --------------------------------------------------
    # Convert dates
    # --------------------------------------------------

    df["observation_date"] = pd.to_datetime(
        df["observation_date"],
        errors="coerce"
    )

    # --------------------------------------------------
    # Convert prices into numeric values
    # --------------------------------------------------

    df["price"] = pd.to_numeric(
        df["source_value"],
        errors="coerce"
    )

    # --------------------------------------------------
    # Identify data quality issues
    # --------------------------------------------------

    missing_price = (
        df["source_value"].isin(["", "."])
    )

    invalid_date = (
        df["observation_date"].isna()
    )

    invalid_price = (
        ~missing_price & df["price"].isna()
    )

    # Exclude infinite numeric values

    infinite_price = df["price"].apply(
        lambda x: pd.notna(x) and not math.isfinite(x)
    )

    invalid_price = invalid_price | infinite_price

    # Create a rejection reason for each record

    df["rejection_reason"] = ""

    df.loc[
        missing_price,
        "rejection_reason"
    ] = "Missing price"

    df.loc[
        invalid_date,
        "rejection_reason"
    ] = df.loc[
        invalid_date,
        "rejection_reason"
    ].apply(
        lambda x: f"{x}; Invalid date" if x else "Invalid date"
    )

    df.loc[
        invalid_price,
        "rejection_reason"
    ] = df.loc[
        invalid_price,
        "rejection_reason"
    ].apply(
        lambda x: f"{x}; Invalid price" if x else "Invalid price"
    )

    # --------------------------------------------------
    # Separate initially invalid records
    # --------------------------------------------------

    rejected = df[
        df["rejection_reason"] != ""
    ].copy()

    valid = df[
        df["rejection_reason"] == ""
    ].copy()

    # --------------------------------------------------
    # Check duplicate records
    # --------------------------------------------------

    duplicate_mask = valid.duplicated(
        subset=[
            "observation_date",
            "commodity"
        ],
        keep="first"
    )

    duplicates = valid[duplicate_mask].copy()

    duplicates["rejection_reason"] = (
        "Duplicate commodity-date record"
    )

    # Keep the first occurrence of each commodity-date pair

    valid = valid[~duplicate_mask].copy()

    # Add duplicates to rejected records

    rejected = pd.concat(
        [rejected, duplicates],
        ignore_index=True
    )

    # --------------------------------------------------
    # Prepare final clean dataset
    # --------------------------------------------------

    clean_columns = [
        "observation_date",
        "commodity",
        "price",
        "unit",
        "source_series_id"
    ]

    clean_df = valid[clean_columns].copy()

    clean_df = clean_df.sort_values(
        by="observation_date"
    )

    clean_df["observation_date"] = (
        clean_df["observation_date"].dt.strftime("%Y-%m-%d")
    )

    # --------------------------------------------------
    # Save rejected records
    # --------------------------------------------------

    rejected_columns = [
        "observation_date",
        "commodity",
        "source_value",
        "unit",
        "source_series_id",
        "rejection_reason"
    ]

    rejected_df = rejected[rejected_columns].copy()

    rejected_df["observation_date"] = (
        pd.to_datetime(
            rejected_df["observation_date"],
            errors="coerce"
        ).dt.strftime("%Y-%m-%d")
    )

    # --------------------------------------------------
    # Return results
    # --------------------------------------------------

    summary = {
        "commodity": commodity_name,
        "source_series_id": series_id,
        "raw_records": len(df),
        "clean_records": len(clean_df),
        "missing_prices": int(missing_price.sum()),
        "invalid_dates": int(invalid_date.sum()),
        "invalid_prices": int(invalid_price.sum()),
        "duplicate_records": len(duplicates),
        "rejected_records": len(rejected_df)
    }

    print(f"Raw records: {summary['raw_records']}")
    print(f"Clean records: {summary['clean_records']}")
    print(f"Missing prices: {summary['missing_prices']}")
    print(f"Invalid dates: {summary['invalid_dates']}")
    print(f"Invalid prices: {summary['invalid_prices']}")
    print(f"Duplicate records: {summary['duplicate_records']}")
    print(f"Rejected records: {summary['rejected_records']}")

    return clean_df, rejected_df, summary


# --------------------------------------------------
# 3. MAIN TRANSFORMATION PIPELINE
# --------------------------------------------------

def main():

    start_time = datetime.now()

    print("=" * 60)
    print("COMMODITY DATA TRANSFORMATION PIPELINE")
    print("=" * 60)

    all_clean_data = []
    all_rejected_data = []
    all_summaries = []

    # Process all three commodity datasets

    for series_id, commodity_info in COMMODITIES.items():

        clean_df, rejected_df, summary = (
            transform_commodity_data(
                series_id,
                commodity_info
            )
        )

        all_clean_data.append(clean_df)
        all_rejected_data.append(rejected_df)
        all_summaries.append(summary)

    # --------------------------------------------------
    # Combine all commodity datasets
    # --------------------------------------------------

    final_df = pd.concat(
        all_clean_data,
        ignore_index=True
    )

    final_df = final_df.sort_values(
        by=["observation_date", "commodity"]
    )

    # --------------------------------------------------
    # Save processed dataset
    # --------------------------------------------------

    output_file = (
        PROCESSED_DATA_DIR / "commodity_prices.csv"
    )

    final_df.to_csv(
        output_file,
        index=False
    )

    # --------------------------------------------------
    # Save rejected records
    # --------------------------------------------------

    rejected_final = pd.concat(
        all_rejected_data,
        ignore_index=True
    )

    rejected_file = (
        PROCESSED_DATA_DIR / "rejected_records.csv"
    )

    rejected_final.to_csv(
        rejected_file,
        index=False
    )

    # --------------------------------------------------
    # Save transformation summary
    # --------------------------------------------------

    summary_df = pd.DataFrame(all_summaries)

    summary_file = (
        PROCESSED_DATA_DIR / "transformation_summary.csv"
    )

    summary_df.to_csv(
        summary_file,
        index=False
    )

    # --------------------------------------------------
    # FINAL SUMMARY
    # --------------------------------------------------

    end_time = datetime.now()

    print("\n" + "=" * 60)
    print("TRANSFORMATION SUMMARY")
    print("=" * 60)

    print(f"Total raw records: {summary_df['raw_records'].sum()}")
    print(f"Total clean records: {len(final_df)}")
    print(f"Total rejected records: {len(rejected_final)}")

    print(f"\nProcessed data saved: {output_file}")
    print(f"Rejected data saved: {rejected_file}")
    print(f"Summary saved: {summary_file}")

    print(
        f"\nExecution time: "
        f"{(end_time - start_time).total_seconds():.2f} seconds"
    )

    print("\nTransformation completed successfully!")


# --------------------------------------------------
# 4. RUN PIPELINE
# --------------------------------------------------

if __name__ == "__main__":

    try:
        main()

    except Exception as error:

        print(f"\nTransformation pipeline failed: {error}")
        raise
