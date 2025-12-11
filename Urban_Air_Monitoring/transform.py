# transform.py

"""
Transform step for Urban Air Quality Monitoring ETL.

- Reads raw JSON files from data/raw/
- Flattens hourly JSON into tabular format
- Performs feature engineering:
    1. AQI based on PM2.5
    2. Pollution severity score
    3. Risk classification
    4. Hour-of-day
- Saves all cities combined into a single CSV:
  data/staged/air_quality_transformed.csv
"""

import json
from pathlib import Path
from datetime import datetime
import pandas as pd
import numpy as np

RAW_DIR = Path("data/raw")
STAGED_DIR = Path("data/staged")
STAGED_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_FILE = STAGED_DIR / "air_quality_transformed.csv"

REQUIRED_COLUMNS = [
    "city",
    "time",
    "pm10",
    "pm2_5",
    "carbon_monoxide",
    "nitrogen_dioxide",
    "sulphur_dioxide",
    "ozone",
    "uv_index"  # optional; may not be present in all JSONs
]

def _now_ts() -> str:
    return datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")

def _flatten_hourly_json(raw_path: Path) -> pd.DataFrame:
    """Flatten hourly JSON to DataFrame."""
    with open(raw_path, "r", encoding="utf-8") as f:
        payload = json.load(f)

    hourly = payload.get("hourly", {})
    if "time" not in hourly:
        print(f"⚠️ No hourly data in {raw_path}, skipping.")
        return pd.DataFrame()

    df = pd.DataFrame(hourly)
    df["city"] = raw_path.stem.split("_raw")[0]
    df["latitude"] = payload.get("latitude")
    df["longitude"] = payload.get("longitude")
    return df

def _feature_engineering(df: pd.DataFrame) -> pd.DataFrame:
    """Add AQI, severity, risk, and hour features."""
    # Convert time to datetime
    df["time"] = pd.to_datetime(df["time"], errors="coerce")

    # Ensure numeric columns
    pollutants = ["pm10","pm2_5","carbon_monoxide","nitrogen_dioxide","sulphur_dioxide","ozone"]
    for col in pollutants:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
        else:
            df[col] = np.nan  # if column missing in JSON

    # Remove rows where all pollutants are missing
    df = df.dropna(subset=pollutants, how="all").copy()

    # AQI based on PM2.5
    def aqi_pm25(val):
        if pd.isna(val): return np.nan
        if val <= 50: return "Good"
        elif val <= 100: return "Moderate"
        elif val <= 200: return "Unhealthy"
        elif val <= 300: return "Very Unhealthy"
        else: return "Hazardous"

    df["AQI"] = df["pm2_5"].apply(aqi_pm25)

    # Pollution severity score
    df["severity"] = (
        df["pm2_5"].fillna(0)*5 +
        df["pm10"].fillna(0)*3 +
        df["nitrogen_dioxide"].fillna(0)*4 +
        df["sulphur_dioxide"].fillna(0)*4 +
        df["carbon_monoxide"].fillna(0)*2 +
        df["ozone"].fillna(0)*3
    )

    # Risk classification
    def classify_risk(sev):
        if sev > 400: return "High Risk"
        elif sev > 200: return "Moderate Risk"
        else: return "Low Risk"

    df["risk"] = df["severity"].apply(classify_risk)

    # Hour-of-day feature
    df["hour"] = df["time"].dt.hour

    # Ensure final column order
    cols = REQUIRED_COLUMNS + ["severity", "AQI", "risk", "hour", "latitude", "longitude"]
    df = df[[c for c in cols if c in df.columns]]
    return df

def transform_all_raw():
    all_dfs = []
    print("Starting transformation of raw JSON files...")
    for raw_file in RAW_DIR.glob("*_raw_*.json"):
        print(f"🔁 Transforming {raw_file} ...")
        df = _flatten_hourly_json(raw_file)
        if df.empty:
            continue
        df = _feature_engineering(df)
        all_dfs.append(df)

    if not all_dfs:
        print("❌ No valid data to transform.")
        return

    final_df = pd.concat(all_dfs, ignore_index=True)
    final_df.to_csv(OUTPUT_FILE, index=False)
    print(f"✅ Transformation complete. Output saved to: {OUTPUT_FILE}")

if __name__ == "__main__":
    transform_all_raw()
