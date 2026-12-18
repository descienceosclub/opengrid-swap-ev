"""
Issue #2: Attach Candidate Swap Station Solar & Grid Capacity Profiles

Reads swap station nodes from 'data/nh48_nodes.csv', attaches local solar PV
microgrid capacities and distribution transformer limits, and generates a
24-hour hourly solar generation profile (kW) for each station along NH48.
"""

import json
import math
from pathlib import Path
from typing import Dict, List
import urllib.request
import pandas as pd


# Microgrid hardware specs per swap station along the Chennai-Bengaluru corridor
STATION_MICROGRID_SPECS: Dict[str, Dict[str, float]] = {
    "STN_01": {"solar_capacity_kw": 1200.0, "grid_limit_kw": 1500.0, "bays": 3, "chargers": 8},  # Sriperumbudur
    "STN_02": {"solar_capacity_kw": 1500.0, "grid_limit_kw": 1200.0, "bays": 2, "chargers": 6},  # Vellore
    "STN_03": {"solar_capacity_kw": 1800.0, "grid_limit_kw": 1000.0, "bays": 2, "chargers": 6},  # Krishnagiri (high solar)
    "STN_04": {"solar_capacity_kw": 1400.0, "grid_limit_kw": 1500.0, "bays": 3, "chargers": 8},  # Hosur
    "STN_05": {"solar_capacity_kw": 1000.0, "grid_limit_kw": 1800.0, "bays": 3, "chargers": 8},  # Electronic City
}

# Fallback swap stations if Issue #1 hasn't been run yet
DEFAULT_SWAP_STATIONS: List[Dict] = [
    {"id": "STN_01", "name": "Sriperumbudur Logistics Hub",  "lat": 12.9675, "lon": 79.9419},
    {"id": "STN_02", "name": "Vellore Freight Terminal",     "lat": 12.9165, "lon": 79.1325},
    {"id": "STN_03", "name": "Krishnagiri Highway Junction", "lat": 12.5186, "lon": 78.2137},
    {"id": "STN_04", "name": "Hosur Industrial Hub",         "lat": 12.7409, "lon": 77.8253},
    {"id": "STN_05", "name": "Electronic City Freight Yard", "lat": 12.8452, "lon": 77.6602},
]


def load_swap_stations(nodes_csv: Path = Path("data/nh48_nodes.csv")) -> List[Dict]:
    """Load swap stations from Issue #1 output CSV, or use built-in defaults."""
    if nodes_csv.exists():
        df = pd.read_csv(nodes_csv)
        stations = df[df["is_swap_station"] == True][["id", "name", "lat", "lon"]].to_dict(orient="records")
        if stations:
            return stations
    return DEFAULT_SWAP_STATIONS


def fetch_hourly_irradiance_wm2(lat: float, lon: float) -> List[float]:
    """
    Fetch 24-hour Global Horizontal Irradiance (GHI in W/m^2) via Open-Meteo API
    for a representative sunny day, with a Tamil Nadu/Karnataka clear-sky fallback.
    """
    url = (
        f"https://open-meteo.com?"
        f"latitude={lat}&longitude={lon}&start_date=2025-03-15&end_date=2025-03-15"
        f"&hourly=shortwave_radiation&timezone=Asia%2FKolkata"
    )
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "OpenGrid-Swap-DOSClub/1.0"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            ghi = payload.get("hourly", {}).get("shortwave_radiation", [])
            if len(ghi) == 24:
                return [float(val or 0.0) for val in ghi]
    except Exception:
        pass

    # Regional clear-sky fallback curve (sunrise ~06:00, peak ~12:30 at ~920 W/m^2, sunset ~18:30)
    fallback_ghi = []
    for hour in range(24):
        if 6 <= hour <= 18:
            solar_angle = math.sin(math.pi * (hour - 6) / 12.0)
            fallback_ghi.append(round(920.0 * (solar_angle ** 1.15), 1))
        else:
            fallback_ghi.append(0.0)
    return fallback_ghi


def build_solar_profiles(output_dir: Path = Path("data")) -> pd.DataFrame:
    """Generate hourly solar power generation (kW) and grid constraints for all stations."""
    output_dir.mkdir(parents=True, exist_ok=True)
    stations = load_swap_stations(output_dir / "nh48_nodes.csv")
    rows = []

    # Standard Test Conditions (STC) irradiance = 1000 W/m^2; system derating factor = 0.85
    performance_ratio = 0.85

    for stn in stations:
        stn_id = stn["id"]
        specs = STATION_MICROGRID_SPECS.get(
            stn_id, {"solar_capacity_kw": 1200.0, "grid_limit_kw": 1200.0, "bays": 2, "chargers": 6}
        )
        hourly_ghi = fetch_hourly_irradiance_wm2(stn["lat"], stn["lon"])

        for hour, ghi_wm2 in enumerate(hourly_ghi):
            solar_output_kw = round(
                specs["solar_capacity_kw"] * (ghi_wm2 / 1000.0) * performance_ratio, 2
            )
            # Time-of-Use (ToU) industrial grid tariff (INR/kWh) reflecting peak evening charges
            if 18 <= hour <= 22:
                tariff_inr = 9.50   # Evening peak penalty
            elif 10 <= hour <= 15:
                tariff_inr = 5.20   # Solar surplus midday window
            else:
                tariff_inr = 6.80   # Standard off-peak tariff

            rows.append({
                "station_id": stn_id,
                "station_name": stn["name"],
                "hour": hour,
                "irradiance_wm2": ghi_wm2,
                "solar_capacity_kw": specs["solar_capacity_kw"],
                "solar_generation_kw": solar_output_kw,
                "grid_transformer_limit_kw": specs["grid_limit_kw"],
                "grid_tariff_inr_kwh": tariff_inr,
            })

    profiles_df = pd.DataFrame(rows)
    out_path = output_dir / "nh48_solar_profiles.csv"
    profiles_df.to_csv(out_path, index=False)

    # Print peak solar generation summary per station
    peak_summary = (
        profiles_df.groupby(["station_id", "station_name", "solar_capacity_kw", "grid_transformer_limit_kw"])
        ["solar_generation_kw"]
        .max()
        .reset_index()
        .rename(columns={"solar_generation_kw": "peak_solar_output_kw"})
    )
    print("☀️ NH48 Swap Station Solar & Grid Capacity Summary:")
    print(peak_summary.to_string(index=False))
    print(f"\n💾 Saved 24-hour station profiles ({len(profiles_df)} rows) to '{out_path}'.")

    return profiles_df


if __name__ == "__main__":
    build_solar_profiles()
