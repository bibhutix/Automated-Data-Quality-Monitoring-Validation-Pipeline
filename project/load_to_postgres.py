
import os
import logging
import pandas as pd

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL


# --------------------------------------------------
# 1. CONFIGURATION
# --------------------------------------------------

load_dotenv()

DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")

INPUT_FILE = "data/processed/commodity_prices.csv"

# Configure logging
os.makedirs("logs", exist_ok=True)

logging.basicConfig(
    filename="logs/database_loading.log",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)


# --------------------------------------------------
# 2. CHECK DATABASE CREDENTIALS
# --------------------------------------------------

required_variables = {
    "DB_HOST": DB_HOST,
    "DB_NAME": DB_NAME,
    "DB_USER": DB_USER,
    "DB_PASSWORD": DB_PASSWORD
}

missing_variables = [
    name for name, value in required_variables.items()
    if not value
]

if missing_variables:
    raise ValueError(
        f"Missing database settings in .env: {missing_variables}"
    )


# --------------------------------------------------
# 3. CREATE DATABASE CONNECTION
# --------------------------------------------------

database_url = URL.create(
    drivername="postgresql+psycopg2",
    username=DB_USER,
    password=DB_PASSWORD,
    host=DB_HOST,
    port=int(DB_PORT),
    database=DB_NAME
)

engine = create_engine(database_url)


# --------------------------------------------------
# 4. READ PROCESSED CSV
# --------------------------------------------------

def load_processed_data():

    if not os.path.exists(INPUT_FILE):
        raise FileNotFoundError(
            f"Processed data file not found: {INPUT_FILE}"
        )

    df = pd.read_csv(INPUT_FILE)

    required_columns = {
        "observation_date",
        "price",
        "commodity",
        "unit",
        "source_series_id"
    }

    missing_columns = required_columns - set(df.columns)

    if missing_columns:
        raise ValueError(
            f"Missing columns in CSV: {missing_columns}"
        )

    df["observation_date"] = pd.to_datetime(
        df["observation_date"],
        errors="raise"
    ).dt.date

    df["price"] = pd.to_numeric(
        df["price"],
        errors="raise"
    )

    if df[["observation_date", "price", "source_series_id"]].isnull().any().any():
        raise ValueError("Required fields contain missing values.")

    if not df["price"].map(
        lambda value: pd.notna(value) and abs(value) != float("inf")
    ).all():
        raise ValueError("Invalid or infinite prices found.")

    if not set(df["source_series_id"]).issubset(
        {"DCOILBRENTEU", "DCOILWTICO", "DHHNGSP"}
    ):
        raise ValueError("Unexpected FRED series ID found.")

    logging.info("Processed CSV loaded successfully.")

    return df


# --------------------------------------------------
# 5. LOAD DATA INTO POSTGRESQL
# --------------------------------------------------

def insert_data(df):

    records = df.to_dict(orient="records")

    insert_query = text("""
        INSERT INTO commodity_prices (
            commodity_id,
            observation_date,
            price
        )
        SELECT
            c.commodity_id,
            :observation_date,
            :price
        FROM commodities c
        WHERE c.source_series_id = :source_series_id

        ON CONFLICT (commodity_id, observation_date)
        DO NOTHING;
    """)

    with engine.begin() as connection:

        result = connection.execute(
            insert_query,
            records
        )

    inserted_count = result.rowcount

    logging.info(
        "Database loading completed. Rows inserted: %s",
        inserted_count
    )

    return inserted_count


# --------------------------------------------------
# 6. VERIFY DATABASE RECORDS
# --------------------------------------------------

def verify_data():

    verification_query = text("""
        SELECT
            c.commodity_name,
            COUNT(cp.price_id) AS total_records,
            MIN(cp.observation_date) AS first_date,
            MAX(cp.observation_date) AS last_date
        FROM commodities c
        LEFT JOIN commodity_prices cp
            ON c.commodity_id = cp.commodity_id
        GROUP BY
            c.commodity_id,
            c.commodity_name
        ORDER BY c.commodity_id;
    """)

    with engine.connect() as connection:
        result = connection.execute(verification_query)

        verification_df = pd.DataFrame(
            result.fetchall(),
            columns=result.keys()
        )

    print("\nDATABASE VERIFICATION")
    print(verification_df.to_string(index=False))

    return verification_df


# --------------------------------------------------
# 7. MAIN EXECUTION
# --------------------------------------------------

if __name__ == "__main__":

    try:
        logging.info("Starting database loading process.")

        # Test database connection
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        print("PostgreSQL connection successful!")

        # Read cleaned data
        data = load_processed_data()

        print(f"Records read from CSV: {len(data)}")

        # Insert records
        inserted = insert_data(data)

        print(f"New records inserted: {inserted}")

        # Verify database
        verify_data()

        print("\nData loading completed successfully!")

    except Exception as error:

        logging.exception(
            "Database loading failed: %s", error
        )

        print("\nERROR:", error)

    finally:
        engine.dispose()
