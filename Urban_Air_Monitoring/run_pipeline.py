# -----------------------------------------
# extract.py
# -----------------------------------------

import sys
import io
import os
import json
import requests
from pathlib import Path
from datetime import datetime
from time import sleep

# -------------------------------
# FIX FOR EMOJIS IN WINDOWS
# -------------------------------
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# -------------------------------
# CONFIG
# -------------------------------
from dotenv import load_dotenv
load_dotenv()

OPENAQ_API_BASE = os.getenv("OPENAQ_API_BASE")
AQ_CITIES = os.getenv("AQ_CITIES", "Delhi").split(",")
MAX_RETRIES = int(os.getenv("MAX_RETRIES", 3))
TIMEOUT_SECONDS = int(os.getenv("TIMEOUT_SECONDS", 10))
SLEEP_BETWEEN_CALLS = float(os.getenv("SLEEP_BETWEEN_CALLS", 0.5))
RAW_DIR = Path(os.getenv("RAW_DIR", Path(__file__).parent / "data" / "raw"))
RAW_DIR.mkdir(parents=True, exist_ok=True)

# -------------------------------
# HELPER FUNCTIONS
# -------------------------------

def _timestamp_utc():
    """Return UTC timestamp string (YYYYMMDDTHHMMSSZ)."""
    return datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")

def _fetch_city(city: str):
    """Fetch air quality for one city and save to raw JSON."""
    lat, lon = 0.0, 0.0  # Default fallback
    try:
        # Example: hardcode coordinates for each city (replace with real values if needed)
        city_coords = {
            "Delhi": (28.7041, 77.1025),
            "Bengaluru": (12.9716, 77.5946),
            "Hyderabad": (17.3850, 78.4867),
            "Mumbai": (19.0760, 72.8777),
            "Kolkata": (22.5726, 88.3639)
        }
        lat, lon = city_coords.get(city, (0.0, 0.0))

        url = f"https://air-quality-api.open-meteo.com/v1/air-quality?latitude={lat}&longitude={lon}&hourly=pm10,pm2_5,carbon_monoxide,nitrogen_dioxide,ozone,sulphur_dioxide"
        
        for attempt in range(1, MAX_RETRIES+1):
            try:
                resp = requests.get(url, timeout=TIMEOUT_SECONDS)
                resp.raise_for_status()
                data = resp.json()

                saved = RAW_DIR / f"{city}_{_timestamp_utc()}.json"
                with open(saved, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)

                print(f"\u2705 [{city}] fetched and saved to: {saved}")  # ✅
                return saved

            except Exception as e:
                print(f"\u26a0\ufe0f [{city}] attempt {attempt} failed: {e}")  # ⚠️
                sleep(2 ** attempt)
        print(f"\u274c [{city}] all attempts failed")  # ❌
    except Exception as e:
        print(f"\u26a0\ufe0f [{city}] unexpected error: {e}")  # ⚠️

def fetch_all_cities(cities: list):
    """Fetch all cities sequentially with sleep between calls."""
    results = []
    for city in cities:
        saved_file = _fetch_city(city)
        if saved_file:
            results.append(saved_file)
        sleep(SLEEP_BETWEEN_CALLS)
    return results

# -------------------------------
# MAIN EXECUTION
# -------------------------------
if __name__ == "__main__":
    print("Starting extraction for OpenAQ (no auth required)")
    print(f"Cities: {AQ_CITIES}")

    fetched_files = fetch_all_cities(AQ_CITIES)
    print(f"\nExtraction complete. {len(fetched_files)} files saved.")
