import os
import pandas as pd
import matplotlib.pyplot as plt
from supabase import create_client
from dotenv import load_dotenv

# ---------------------------------------------------------
# LOAD ENV
# ---------------------------------------------------------
load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise ValueError("❌ Missing SUPABASE_URL or SUPABASE_SERVICE_KEY environment variables.")

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

# ---------------------------------------------------------
# EXTRACT
# ---------------------------------------------------------
def extract_data():
    print("📥 Extracting data from Supabase ...")
    res = supabase.table("air_quality_data").select("*").execute()
    df = pd.DataFrame(res.data)

    if df.empty:
        raise ValueError("❌ No data found in air_quality_data.")

    df["time"] = pd.to_datetime(df["time"])
    df["hour"] = df["time"].dt.hour
    print(f"✔ Extracted {len(df)} rows")

    return df

# ---------------------------------------------------------
# KPI METRICS
# ---------------------------------------------------------
def compute_kpis(df):
    print("📊 Computing KPI Metrics ...")

    metrics = {}

    # A. City with highest average PM2.5
    metrics["city_highest_pm25"] = (
        df.groupby("city")["pm2_5"].mean().idxmax()
    )

    # B. City with highest severity
    metrics["city_highest_severity"] = (
        df.groupby("city")["severity_score"].mean().idxmax()
    )

    # C. Percentage of Risk Flags
    risk_distribution = df["risk_flag"].value_counts(normalize=True) * 100
    metrics["risk_percentages"] = risk_distribution.to_dict()

    # D. Hour of day with worst AQI (highest PM2.5)
    metrics["worst_aqi_hour"] = df.groupby("hour")["pm2_5"].mean().idxmax()

    return metrics

# ---------------------------------------------------------
# CITY POLLUTION TREND REPORT
# ---------------------------------------------------------
def create_city_trends(df):
    print("📈 Creating city pollution trend report ...")

    trend_df = df[["city", "time", "pm2_5", "pm10", "ozone"]].copy()
    return trend_df

# ---------------------------------------------------------
# EXPORT CSV OUTPUTS
# ---------------------------------------------------------
def export_csvs(metrics, trend_df, df):
    print("📤 Exporting CSV files ...")

    os.makedirs("data/processed", exist_ok=True)

    # 1. summary_metrics.csv
    pd.DataFrame([metrics]).to_csv("data/processed/summary_metrics.csv", index=False)

    # 2. city_risk_distribution.csv
    risk_dist = df.groupby(["city", "risk_flag"]).size().reset_index(name="count")
    risk_dist.to_csv("data/processed/city_risk_distribution.csv", index=False)

    # 3. pollution_trends.csv
    trend_df.to_csv("data/processed/pollution_trends.csv", index=False)

    print("✔ All CSVs exported to data/processed/")

# ---------------------------------------------------------
# VISUALIZATIONS
# ---------------------------------------------------------
def generate_plots(df):
    print("🖼 Generating plots ...")

    os.makedirs("data/plots", exist_ok=True)

    # 1. Histogram of PM2.5
    plt.figure(figsize=(7,5))
    plt.hist(df["pm2_5"].dropna())
    plt.title("Histogram of PM2.5")
    plt.xlabel("PM2.5")
    plt.ylabel("Frequency")
    plt.savefig("data/plots/hist_pm25.png")
    plt.close()

    # 2. Bar chart risk flags per city
    plt.figure(figsize=(9,5))
    risk_by_city = df.groupby(["city", "risk_flag"]).size().unstack(fill_value=0)
    risk_by_city.plot(kind="bar", figsize=(10,6))
    plt.title("Risk Flags per City")
    plt.ylabel("Count")
    plt.tight_layout()
    plt.savefig("data/plots/risk_flags_city.png")
    plt.close()

    # 3. Line chart hourly PM2.5 trends
    plt.figure(figsize=(8,5))
    hourly_pm25 = df.groupby("hour")["pm2_5"].mean()
    hourly_pm25.plot()
    plt.title("Hourly PM2.5 Trend")
    plt.xlabel("Hour of Day")
    plt.ylabel("PM2.5")
    plt.savefig("data/plots/hourly_pm25.png")
    plt.close()

    # 4. Scatter: severity vs pm2_5
    plt.figure(figsize=(7,5))
    plt.scatter(df["pm2_5"], df["severity_score"])
    plt.title("Severity Score vs PM2.5")
    plt.xlabel("PM2.5")
    plt.ylabel("Severity Score")
    plt.savefig("data/plots/severity_vs_pm25.png")
    plt.close()

    print("✔ All plots saved to data/plots/")

# ---------------------------------------------------------
# MAIN PIPELINE
# ---------------------------------------------------------
def run_etl():
    print("\n🚀 Starting Air Quality ETL Analysis\n")

    df = extract_data()
    metrics = compute_kpis(df)
    trend_df = create_city_trends(df)

    export_csvs(metrics, trend_df, df)
    generate_plots(df)

    print("\n🎉 ETL ANALYSIS COMPLETE!\n")

if __name__ == "__main__":
    run_etl()
