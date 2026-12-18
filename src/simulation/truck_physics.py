"""
Issue #3: Heavy-Truck Physics Energy Consumption & Fleet Traffic Generator

Computes segment-level energy consumption (kWh) and State-of-Charge (SoC) drop
for 40-ton electric freight trucks across the NH48 elevation profile, including
regenerative braking recovery on downhill grades, and generates a synthetic daily
fleet departure schedule.
"""

from dataclasses import dataclass
import math
from pathlib import Path
import random
from typing import Dict, List
import pandas as pd


@dataclass
class HeavyTruckSpecs:
    """Physical parameters for a 40-ton Class-8 battery-electric tractor-trailer."""
    gross_vehicle_mass_kg: float = 40000.0   # 40 metric tons fully loaded
    frontal_area_m2: float = 9.2             # Aerodynamic frontal area
    drag_coefficient: float = 0.62           # Modern aero-fairing heavy truck Cd
    rolling_resistance_coeff: float = 0.0065 # Highway radial truck tires
    drivetrain_efficiency: float = 0.90      # Motor + inverter + gearbox efficiency
    regen_efficiency: float = 0.65           # Kinetic/potential energy recovery efficiency
    auxiliary_power_kw: float = 12.0         # Cabin HVAC + battery thermal cooling (Indian climate)
    battery_capacity_kwh: float = 400.0      # Standard swappable LFP pack capacity
    cruise_speed_kmh: float = 65.0           # Average highway cruising speed


# Fallback segments if Issue #1 (nh48_corridor.py) has not been executed yet
FALLBACK_SEGMENTS: List[Dict] = [
    {"from_id": "STN_01", "to_id": "WP_01",  "from_name": "Sriperumbudur", "to_name": "Kanchipuram",   "distance_km": 34.43, "avg_grade_pct": 0.137},
    {"from_id": "WP_01",  "to_id": "WP_02",  "from_name": "Kanchipuram",   "to_name": "Ranipet",       "distance_km": 47.74, "avg_grade_pct": 0.168},
    {"from_id": "WP_02",  "to_id": "STN_02", "from_name": "Ranipet",       "to_name": "Vellore",       "distance_km": 25.02, "avg_grade_pct": 0.204},
    {"from_id": "STN_02", "to_id": "WP_03",  "from_name": "Vellore",       "to_name": "Ambur",         "distance_km": 54.30, "avg_grade_pct": 0.271},
    {"from_id": "WP_03",  "to_id": "STN_03", "from_name": "Ambur",         "to_name": "Krishnagiri",   "distance_km": 71.75, "avg_grade_pct": 0.374},
    {"from_id": "STN_03", "to_id": "WP_04",  "from_name": "Krishnagiri",   "to_name": "Shoolagiri",    "distance_km": 31.14, "avg_grade_pct": 0.495},
    {"from_id": "WP_04",  "to_id": "STN_04", "from_name": "Shoolagiri",    "to_name": "Hosur",         "distance_km": 25.43, "avg_grade_pct": 0.370},
    {"from_id": "STN_04", "to_id": "STN_05", "from_name": "Hosur",         "to_name": "Electronic City","distance_km": 24.48,"avg_grade_pct": 0.127},
]


def compute_segment_energy_kwh(
    distance_km: float,
    grade_pct: float,
    specs: HeavyTruckSpecs = HeavyTruckSpecs(),
    air_density_kg_m3: float = 1.16,
) -> float:
    """
    Calculate net battery energy consumed (kWh) over a highway segment.
    Positive return value = battery discharge; negative = net regenerative gain.
    """
    g = 9.81
    speed_ms = specs.cruise_speed_kmh / 3.6
    distance_m = distance_km * 1000.0
    travel_hours = distance_km / specs.cruise_speed_kmh
    theta = math.atan(grade_pct / 100.0)

    # Longitudinal tractive forces (Newtons)
    f_rolling = specs.rolling_resistance_coeff * specs.gross_vehicle_mass_kg * g * math.cos(theta)
    f_aero = 0.5 * air_density_kg_m3 * specs.frontal_area_m2 * specs.drag_coefficient * (speed_ms ** 2)
    f_grade = specs.gross_vehicle_mass_kg * g * math.sin(theta)

    f_total = f_rolling + f_aero + f_grade
    mechanical_energy_kwh = (f_total * distance_m) / 3_600_000.0

    if mechanical_energy_kwh >= 0:
        traction_kwh = mechanical_energy_kwh / specs.drivetrain_efficiency
    else:
        # Downhill gravity exceeds drag + rolling resistance -> regenerative braking
        traction_kwh = mechanical_energy_kwh * specs.regen_efficiency

    aux_kwh = specs.auxiliary_power_kw * travel_hours
    return round(traction_kwh + aux_kwh, 2)


def load_segments(segments_csv: Path = Path("data/nh48_segments.csv")) -> pd.DataFrame:
    """Load NH48 route segments from Issue #1 CSV or use built-in fallback."""
    if segments_csv.exists():
        return pd.read_csv(segments_csv)
    return pd.DataFrame(FALLBACK_SEGMENTS)


def simulate_corridor_directions(segments_df: pd.DataFrame, specs: HeavyTruckSpecs) -> pd.DataFrame:
    """Compare uphill (Chennai -> Bengaluru) vs. downhill (Bengaluru -> Chennai) energy demand."""
    records = []

    # 1. East-to-West: Chennai (38m) -> Bengaluru (910m) [Net Uphill]
    for _, row in segments_df.iterrows():
        kwh = compute_segment_energy_kwh(row["distance_km"], row["avg_grade_pct"], specs)
        records.append({
            "direction": "Chennai -> Bengaluru (Uphill)",
            "from_id": row["from_id"],
            "to_id": row["to_id"],
            "distance_km": row["distance_km"],
            "grade_pct": row["avg_grade_pct"],
            "energy_kwh": kwh,
            "kwh_per_km": round(kwh / row["distance_km"], 3),
        })

    # 2. West-to-East: Bengaluru (910m) -> Chennai (38m) [Net Downhill]
    for _, row in segments_df.iloc[::-1].iterrows():
        kwh = compute_segment_energy_kwh(row["distance_km"], -row["avg_grade_pct"], specs)
        records.append({
            "direction": "Bengaluru -> Chennai (Downhill)",
            "from_id": row["to_id"],
            "to_id": row["from_id"],
            "distance_km": row["distance_km"],
            "grade_pct": -row["avg_grade_pct"],
            "energy_kwh": kwh,
            "kwh_per_km": round(kwh / row["distance_km"], 3),
        })

    return pd.DataFrame(records)


def generate_daily_fleet_schedule(
    num_trucks: int = 240,
    specs: HeavyTruckSpecs = HeavyTruckSpecs(),
    seed: int = 42,
) -> pd.DataFrame:
    """Generate a synthetic 24-hour heavy-truck departure schedule with varying payloads."""
    random.seed(seed)
    fleet = []

    for i in range(1, num_trucks + 1):
        # Freight traffic peaks in early morning (04:00-08:00) and late evening (19:00-23:00)
        departure_hour = random.choices(
            population=list(range(24)),
            weights=[3, 3, 4, 6, 8, 9, 8, 6, 4, 3, 3, 3, 3, 3, 3, 4, 5, 6, 7, 9, 9, 8, 5, 4],
            k=1,
        )[0]
        departure_min = round(departure_hour * 60 + random.uniform(0, 59.9), 1)
        direction = random.choice(["CHN_TO_BLR", "BLR_TO_CHN"])
        payload_tons = round(random.uniform(18.0, 40.0), 1)
        initial_soc = round(random.uniform(0.75, 0.98), 2)

        fleet.append({
            "truck_id": f"TRK_{i:04d}",
            "direction": direction,
            "departure_min": departure_min,
            "gross_mass_tons": payload_tons,
            "initial_soc": initial_soc,
            "battery_capacity_kwh": specs.battery_capacity_kwh,
        })

    return pd.DataFrame(fleet).sort_values("departure_min").reset_index(drop=True)


def run_physics_pipeline(output_dir: Path = Path("data")):
    """Run energy physics validation and export synthetic fleet demand CSV."""
    output_dir.mkdir(parents=True, exist_ok=True)
    specs = HeavyTruckSpecs()
    segments_df = load_segments(output_dir / "nh48_segments.csv")

    energy_df = simulate_corridor_directions(segments_df, specs)
    fleet_df = generate_daily_fleet_schedule(num_trucks=240, specs=specs)

    energy_df.to_csv(output_dir / "nh48_segment_energy.csv", index=False)
    fleet_df.to_csv(output_dir / "nh48_fleet_demand.csv", index=False)

    summary = energy_df.groupby("direction").agg(
        total_km=("distance_km", "sum"),
        total_energy_kwh=("energy_kwh", "sum"),
        avg_kwh_per_km=("kwh_per_km", "mean"),
    ).reset_index()

    print("🔋 40-Ton Electric Truck Physics Summary (NH48 Corridor):")
    print(summary.to_string(index=False))
    print(f"\n🚛 Generated {len(fleet_df)} daily truck trips -> '{output_dir}/nh48_fleet_demand.csv'.")


if __name__ == "__main__":
    run_physics_pipeline()
