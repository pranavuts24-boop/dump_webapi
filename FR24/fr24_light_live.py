token='019d433c-1506-718d-a18e-453f01c0a868|L0V7Lf7U4HKpCf22AFTTNbL287QRRrUZQbxt5dBH1590445a'
import requests
import json, math, time, csv
from datetime import datetime, timezone, timedelta
from pathlib import Path

# ─── CONFIG ──────────────────────────────────────────────────────────────────
API_KEY = token 

CENTER_LAT  = 17.2403       
CENTER_LON  = 78.4294
RADIUS_KM   = 10          
POLL_EVERY       = 30       
DURATION_MINUTES = 0.5      
OUTPUT      = Path("./adsb_logs")

IST = timezone(timedelta(hours=5, minutes=30))
BASE_URL = "https://fr24api.flightradar24.com/api/live/flight-positions/light"

# ─── HELPERS ─────────────────────────────────────────────────────────────────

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
    """Generates N,S,W,E string for the API parameter."""
    dlat = radius_km / 111.0
    dlon = radius_km / (111.0 * math.cos(math.radians(lat)))
    # Documentation Order: north, south, west, east
    return f"{lat+dlat:.3f},{lat-dlat:.3f},{lon-dlon:.3f},{lon+dlon:.3f}"

CSV_FIELDS = [
    "fr24_id",
    "hex",
    "callsign",
    "lat",
    "lon",
    "track_deg",          # Degree
    "alt_ft",             # Feet (AMSL)
    "gspeed_kts",         # Knots
    "vspeed_fpm",         # Feet per minute
    "squawk_hex",         # Hex format
    "timestamp_ist",      # Requested conversion
    "timestamp_utc",      # Requested conversion
    "source",             # ADSB, MLAT, etc.
    "distance_km"         # Calculated
]


def run():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    bounds_str = get_bounds(CENTER_LAT, CENTER_LON, RADIUS_KM)
    headers = {
        "Authorization": f"Bearer {API_KEY}", 
        "Accept-Version": "v1"
    }

    session_id = datetime.now(IST).strftime("%Y%m%dT%H%M%S")
    csv_path = OUTPUT / f"fr24_light_{session_id}.csv"

    total_polls = max(1, int(DURATION_MINUTES * 60 / POLL_EVERY))
    print(f"📡 API Logger Active | Radius: {RADIUS_KM}km | Bounds: {bounds_str}")

    with open(csv_path, "w", newline="", encoding="utf-8") as csv_fh:
        writer = csv.DictWriter(csv_fh, fieldnames=CSV_FIELDS)
        writer.writeheader()

        for poll_no in range(1, total_polls + 1):
            poll_start = time.time()
            try:
                # API Query using documented bounds format
                resp = requests.get(BASE_URL, headers=headers, params={"bounds": bounds_str}, timeout=15)
                resp.raise_for_status()
                flights = resp.json().get("data", [])
            except Exception as e:
                print(f"❌ Poll {poll_no} Failed: {e}")
                time.sleep(5); continue

            count = 0
            for f in flights:
                f_lat, f_lon = f.get("lat"), f.get("lon")
                if f_lat is None or f_lon is None: continue

                dist = haversine_km(CENTER_LAT, CENTER_LON, f_lat, f_lon)
                if dist > RADIUS_KM: continue

                ist_str, utc_str = format_timestamps(f.get("timestamp"))

                row = {
                    "fr24_id":       f.get("fr24_id"),
                    "hex":           f.get("hex"),
                    "callsign":      f.get("callsign"),
                    "lat":           f_lat,
                    "lon":           f_lon,
                    "track_deg":     f.get("track"),
                    "alt_ft":        f.get("alt"),
                    "gspeed_kts":    f.get("gspeed"),
                    "vspeed_fpm":    f.get("vspeed"),
                    "squawk_hex":    f.get("squawk"),
                    "timestamp_ist": ist_str,
                    "timestamp_utc": utc_str,
                    "source":        f.get("source"),
                    "distance_km":   dist
                }
                writer.writerow(row)
                count += 1

            print(f"[{poll_no:03d}] {ist_str} | Recorded {count} aircraft")
            
            # Precise timing for next poll
            wait = max(0, POLL_EVERY - (time.time() - poll_start))
            if poll_no < total_polls:
                time.sleep(wait)

    print(f"\n✅ Recording Complete. File: {csv_path}")

if __name__ == "__main__":
    run()