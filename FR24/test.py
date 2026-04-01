token='019d433c-1506-718d-a18e-453f01c0a868|L0V7Lf7U4HKpCf22AFTTNbL287QRRrUZQbxt5dBH1590445a'

import requests
import json, math, time, csv
from datetime import datetime, timezone, timedelta
from pathlib import Path

# ─── CONFIG ──────────────────────────────────────────────────────────────────

API_KEY = token  # <--- Put your official Bearer Token here

CENTER_LAT  = 17.2403       # RGIA Hyderabad
CENTER_LON  = 78.4294
RADIUS_KM   = 10        # Large 400km radius
POLL_EVERY       = 30       # Seconds between polls
DURATION_MINUTES = 0.5       # Total run time
OUTPUT      = Path("./adsb_logs")

IST = timezone(timedelta(hours=5, minutes=30))
BASE_URL = "https://fr24api.flightradar24.com/api/live/flight-positions/full"

# ─── HELPERS ─────────────────────────────────────────────────────────────────

def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    dlat, dlon = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2)
    return round(2 * R * math.asin(math.sqrt(a)), 2)

def parse_fr24_time(raw_ts):
    """Handles both ISO strings and Unix epochs from the Official API."""
    if not raw_ts: return None, "", ""
    try:
        # If it's a string like '2026-03-31T10:24:23Z'
        dt_utc = datetime.fromisoformat(raw_ts.replace('Z', '+00:00'))
    except (ValueError, TypeError):
        # If it's already a Unix timestamp (int)
        dt_utc = datetime.fromtimestamp(int(raw_ts), tz=timezone.utc)
    
    dt_ist = dt_utc.astimezone(IST)
    return int(dt_utc.timestamp()), dt_ist.strftime("%Y-%m-%d %H:%M:%S IST"), dt_utc.strftime("%Y-%m-%d %H:%M:%S UTC")

def get_bounds(lat, lon, radius_km):
    dlat = radius_km / 111.0
    dlon = radius_km / (111.0 * math.cos(math.radians(lat)))
    return f"{lat+dlat:.4f},{lat-dlat:.4f},{lon-dlon:.4f},{lon+dlon:.4f}"

CSV_FIELDS = [
    "poll_no", "poll_timestamp_ist", "poll_timestamp_utc", "poll_unix_epoch",
    "fr24_epoch", "fr24_timestamp_ist", "fr24_timestamp_utc", "data_age_s",
    "icao24", "callsign", "latitude", "longitude", "altitude_ft", "altitude_m",
    "speed_kt", "speed_kmh", "heading_deg", "on_ground", "distance_km"
]

# ─── MAIN ────────────────────────────────────────────────────────────────────

def run():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    bounds_str = get_bounds(CENTER_LAT, CENTER_LON, RADIUS_KM)
    headers = {"Authorization": f"Bearer {API_KEY}", "Accept-Version": "v1"}

    session_id = datetime.now(IST).strftime("%Y%m%dT%H%M%S")
    csv_path, jsonl_path = OUTPUT / f"log_{session_id}.csv", OUTPUT / f"log_{session_id}.jsonl"

    total_polls = max(1, int(DURATION_MINUTES * 60 / POLL_EVERY))
    print(f"🚀 Official API Logger Started | Radius: {RADIUS_KM}km | Polls: {total_polls}")

    with open(csv_path, "w", newline="", encoding="utf-8") as csv_fh, \
         open(jsonl_path, "w", encoding="utf-8") as jl_fh:

        writer = csv.DictWriter(csv_fh, fieldnames=CSV_FIELDS)
        writer.writeheader()

        for poll_no in range(1, total_polls + 1):
            poll_start = time.time()
            try:
                resp = requests.get(BASE_URL, headers=headers, params={"bounds": bounds_str}, timeout=15)
                resp.raise_for_status()
                flights = resp.json().get("data", [])
            except Exception as e:
                print(f"❌ Poll {poll_no} Error: {e}")
                time.sleep(5); continue

            now_utc = datetime.now(timezone.utc)
            poll_epoch = int(now_utc.timestamp())
            
            batch_count = 0
            for f in flights:
                lat, lon = f.get("lat"), f.get("lon")
                if lat is None or lon is None: continue
                
                dist = haversine_km(CENTER_LAT, CENTER_LON, lat, lon)
                if dist > RADIUS_KM: continue

                # --- FIXED MAPPING FOR OFFICIAL API ---
                # Altitude
                alt_ft = f.get("alt") or f.get("altitude") or 0
                
                # Speed (Official 'light' uses 'gspeed')
                speed_kt = f.get("gspeed") or f.get("spd") or f.get("gs") or 0
                
                # Heading (Official 'light' uses 'track')
                heading = f.get("track") or f.get("hdg") or f.get("t") or 0
                
                # Vertical Speed (If you want to add this to CSV_FIELDS)
                v_speed = f.get("vspeed") or 0
                
                f_epoch, f_ist, f_utc = parse_fr24_time(f.get("timestamp"))
                age = (poll_epoch - f_epoch) if f_epoch else None

                flat = {
                    "poll_no": poll_no,
                    "poll_timestamp_ist": now_utc.astimezone(IST).strftime("%Y-%m-%d %H:%M:%S IST"),
                    "poll_timestamp_utc": now_utc.strftime("%Y-%m-%d %H:%M:%S UTC"),
                    "poll_unix_epoch": poll_epoch,
                    "fr24_epoch": f_epoch, 
                    "fr24_timestamp_ist": f_ist, 
                    "fr24_timestamp_utc": f_utc,
                    "data_age_s": age, 
                    "icao24": f.get("hex"), 
                    "callsign": (f.get("callsign") or "").strip(),
                    "latitude": lat, 
                    "longitude": lon, 
                    "altitude_ft": alt_ft, 
                    "altitude_m": round(alt_ft * 0.3048, 1),
                    "speed_kt": speed_kt, 
                    "speed_kmh": round(speed_kt * 1.852, 1),
                    "heading_deg": heading, 
                    "on_ground": f.get("on_ground", False), 
                    "distance_km": dist
                }

                writer.writerow(flat)
                jl_fh.write(json.dumps(flat) + "\n")
                batch_count += 1

            print(f"[{poll_no:03d}] {flat['poll_timestamp_ist']} | Found: {batch_count} aircraft")
            
            wait = max(0, POLL_EVERY - (time.time() - poll_start))
            if poll_no < total_polls: time.sleep(wait)

    print(f"\n✅ Done! Files saved to {OUTPUT}")

if __name__ == "__main__":
    run()