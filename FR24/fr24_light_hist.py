import requests
import json, math, csv, time
from datetime import datetime, timezone, timedelta
from pathlib import Path

# ─── CONFIG ──────────────────────────────────────────────────────────────────
API_KEY = '019d433c-1506-718d-a18e-453f01c0a868|L0V7Lf7U4HKpCf22AFTTNbL287QRRrUZQbxt5dBH1590445a'

# SET YOUR TIME FRAME HERE
START_DATE_IST = "2026-03-31 17:00:00" 
END_DATE_IST   = "2026-03-31 17:15:00"
STEP_MINUTES   = 2  # Interval between requests

CENTER_LAT  = 17.2403       
CENTER_LON  = 78.4294
RADIUS_KM   = 10            
OUTPUT      = Path("./adsb_historic_logs")

IST = timezone(timedelta(hours=5, minutes=30))
BASE_URL = "https://fr24api.flightradar24.com/api/historic/flight-positions/light"

# ─── HELPERS ─────────────────────────────────────────────────────────────────

def ist_to_unix(ist_date_str):
    dt = datetime.strptime(ist_date_str, "%Y-%m-%d %H:%M:%S")
    dt_ist = dt.replace(tzinfo=IST)
    return int(dt_ist.timestamp())

def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    dlat, dlon = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2)
    return round(2 * R * math.asin(math.sqrt(a)), 2)

def format_timestamps(iso_str):
    if not iso_str: return "", ""
    dt_utc = datetime.fromisoformat(iso_str.replace('Z', '+00:00'))
    dt_ist = dt_utc.astimezone(IST)
    return dt_ist.strftime("%Y-%m-%d %H:%M:%S IST"), dt_utc.strftime("%Y-%m-%d %H:%M:%S UTC")

def get_bounds(lat, lon, radius_km):
    dlat = radius_km / 111.0
    dlon = radius_km / (111.0 * math.cos(math.radians(lat)))
    return f"{lat+dlat:.3f},{lat-dlat:.3f},{lon-dlon:.3f},{lon+dlon:.3f}"

# ─── CSV FIELDS ──────────────────────────────────────────────────────────────
CSV_FIELDS = ["query_time_ist", "fr24_id", "hex", "callsign", "lat", "lon", "track_deg", "alt_ft", "gspeed_kts", "vspeed_fpm", "squawk_hex", "timestamp_ist", "timestamp_utc", "source", "distance_km"]

# ─── MAIN ────────────────────────────────────────────────────────────────────

def run_historic_range():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    
    start_ts = ist_to_unix(START_DATE_IST)
    end_ts = ist_to_unix(END_DATE_IST)
    current_ts = start_ts
    
    bounds_str = get_bounds(CENTER_LAT, CENTER_LON, RADIUS_KM)
    headers = {"Authorization": f"Bearer {API_KEY}", "Accept-Version": "v1"}
    
    file_name = f"range_{start_ts}_to_{end_ts}.csv"
    csv_path = OUTPUT / file_name

    print(f"🚀 Starting Batch Query from {START_DATE_IST} to {END_DATE_IST}")
    
    with open(csv_path, "w", newline="", encoding="utf-8") as csv_fh:
        writer = csv.DictWriter(csv_fh, fieldnames=CSV_FIELDS)
        writer.writeheader()

        while current_ts <= end_ts:
            readable_ist = datetime.fromtimestamp(current_ts, tz=IST).strftime("%Y-%m-%d %H:%M:%S")
            print(f"🔎 Querying: {readable_ist}...", end="\r")

            params = {"timestamp": current_ts, "bounds": bounds_str, "limit": 100}

            try:
                resp = requests.get(BASE_URL, headers=headers, params=params, timeout=15)
                resp.raise_for_status()
                flights = resp.json().get("data", [])
                
                for f in flights:
                    dist = haversine_km(CENTER_LAT, CENTER_LON, f.get("lat"), f.get("lon"))
                    if dist <= RADIUS_KM:
                        ist_str, utc_str = format_timestamps(f.get("timestamp"))
                        writer.writerow({
                            "query_time_ist": readable_ist,
                            "fr24_id": f.get("fr24_id"),
                            "hex": f.get("hex"),
                            "callsign": f.get("callsign"),
                            "lat": f.get("lat"),
                            "lon": f.get("lon"),
                            "track_deg": f.get("track"),
                            "alt_ft": f.get("alt"),
                            "gspeed_kts": f.get("gspeed"),
                            "vspeed_fpm": f.get("vspeed"),
                            "squawk_hex": f.get("squawk"),
                            "timestamp_ist": ist_str,
                            "timestamp_utc": utc_str,
                            "source": f.get("source"),
                            "distance_km": dist
                        })
            except Exception as e:
                print(f"\n❌ Error at {readable_ist}: {e}")

            # Advance the timestep
            current_ts += (STEP_MINUTES * 60)
            time.sleep(0.1) # Brief pause to avoid hammering the API too fast

    print(f"\n\n✅ Done! Data saved to: {csv_path}")

if __name__ == "__main__":
    run_historic_range()