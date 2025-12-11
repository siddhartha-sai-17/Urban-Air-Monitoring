# load.py
import os
from pathlib import Path
import pandas as pd
from dotenv import load_dotenv
from supabase import create_client
from time import sleep

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
STAGED_DIR = BASE_DIR / "data" / "staged"

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise SystemExit("Please set SUPABASE_URL and SUPABASE_KEY in your .env")

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

# Make sure this exactly matches your existing table name
TABLE_NAME = "air_quality_data"
def _read_staged_csv(staged_path: str) -> pd.DataFrame:
    """Read CSV and prepare for Supabase (NaN→None, datetime→ISO strings, column mapping)."""
    df = pd.read_csv(staged_path)
    
    # Rename columns to match database schema
    column_mapping = {
        'AQI': 'aqi_category',      # Python output → DB column
        'severity': 'severity_score',
        'risk': 'risk_flag'
    }
    df = df.rename(columns=column_mapping)
    
    # Convert timestamps to ISO strings for Supabase
    if "time" in df.columns:
        df["time"] = pd.to_datetime(df["time"], errors="coerce").dt.strftime('%Y-%m-%dT%H:%M:%S')
    
    # Auto-convert NaN to None for JSON serialization
    df = df.where(pd.notnull(df), None)
    
    # Verify all required columns exist
    required_cols = ['city', 'time', 'aqi_category', 'severity_score', 'risk_flag', 'hour']
    missing_cols = [col for col in required_cols if col not in df.columns]
    if missing_cols:
        raise ValueError(f"Missing columns after mapping: {missing_cols}")
    
    print(f"📋 Prepared columns: {list(df.columns)}")
    return df

def load_to_supabase(staged_csv_path: str, batch_size: int = 200, max_retries: int = 2):
    """Load CSV to Supabase with batching, retries, and progress tracking."""
    staged_path = Path(staged_csv_path)
    if not staged_path.exists():
        raise FileNotFoundError(f"Staged CSV not found: {staged_path}")

    df = _read_staged_csv(str(staged_path))
    total_rows = len(df)
    successful_rows = 0

    print(f"📦 Loading {total_rows} rows to '{TABLE_NAME}' (batch_size={batch_size})")

    records = df.to_dict(orient="records")

    for i in range(0, total_rows, batch_size):
        batch = records[i:i + batch_size]
        batch_num = i // batch_size + 1

        for retry in range(max_retries + 1):
            try:
                res = supabase.table(TABLE_NAME).insert(batch).execute()

                # Check for errors (supabase-py response format)
                if hasattr(res, "error") and res.error:
                    raise Exception(f"Supabase error: {res.error}")

                batch_rows = len(batch)
                successful_rows += batch_rows
                end = min(i + batch_size, total_rows)
                print(f"✅ Batch {batch_num}: rows {i+1}-{end}/{total_rows}")
                break  # Success, move to next batch

            except Exception as e:
                print(f"⚠️ Batch {batch_num} (attempt {retry+1}/{max_retries+1}) failed: {e}")

                if retry < max_retries:
                    wait_time = 2 ** retry  # 1s, 2s, 4s
                    print(f"⏳ Retrying in {wait_time}s...")
                    sleep(wait_time)
                else:
                    print(f"❌ Batch {batch_num} failed after {max_retries+1} attempts")
                    break  # Skip this batch

    print(f"\n🎯 LOAD COMPLETE: {successful_rows}/{total_rows} rows inserted successfully")
    if successful_rows < total_rows:
        print(f"⚠️ {total_rows - successful_rows} rows failed to insert")

if __name__ == "__main__":
    # Look for air_quality_transformed.csv
    staged_file = STAGED_DIR / "air_quality_transformed.csv"

    if not staged_file.exists():
        raise SystemExit("❌ No air_quality_transformed.csv found. Run transform.py first!")

    load_to_supabase(str(staged_file), batch_size=200, max_retries=2)