"""
Issue #5: Implement Baseline "Greedy" Charging & Routing Policy

Connects the NH48 corridor waypoints (Issue #1), 40-ton truck energy physics
(Issue #3), and discrete-event swap stations (Issue #4) into a multi-station
end-to-end baseline simulation. Trucks greedily swap at the nearest station
whenever SoC drops below the safety reserve, and stations charge depleted packs
immediately upon arrival.
"""

from pathlib import Path
import sys
from typing import Dict, List
import pandas as pd
import simpy

# Ensure 'src/' imports work when running directly from repository root
sys.path.append(str(Path(__file__).resolve().parents[1]))

from geospatial.nh48_corridor import NH48_WAYPOINTS, FALLBACK_ELEVATIONS_M, haversine_km
from simulation.swap_station import BatterySwapStation, StationConfig
from simulation.truck_physics import (
    HeavyTruckSpecs,
    compute_segment_energy_kwh,
    generate_daily_fleet_schedule,
)

LOW_SOC_SWAP_THRESHOLD = 0.25  # Trigger greedy swap when SoC falls below 25%


def build_corridor_route() -> List[Dict]:
    """Build ordered list of NH48 nodes with distances and elevations."""
    route = []
    cum_km = 0.0
    for idx, wp in enumerate(NH48_WAYPOINTS):
        elev = FALLBACK_ELEVATIONS_M[wp["id"]]
        if idx > 0:
            prev = NH48_WAYPOINTS[idx - 1]
            cum_km = round(cum_km + haversine_km((prev["lat"], prev["lon"]), (wp["lat"], wp["lon"])), 2)
        route.append({**wp, "elevation_m": elev, "cumulative_distance_km": cum_km})
    return route


def initialize_corridor_stations(env: simpy.Environment, route: List[Dict]) -> Dict[str, BatterySwapStation]:
    """Instantiate a BatterySwapStation instance for every swap hub along NH48."""
    stations: Dict[str, BatterySwapStation] = {}
    for node in route:
        if node["is_swap_station"]:
            cfg = StationConfig(
                station_id=f"{node['id']}_{node['name'].split()[0].upper()}",
                num_swap_bays=2,
                num_chargers=6,
                total_battery_packs=14,
            )
            stations[node["id"]] = BatterySwapStation(env, cfg)
    return stations


def simulate_truck_journey(
    env: simpy.Environment,
    truck: Dict,
    ordered_nodes: List[Dict],
    stations: Dict[str, BatterySwapStation],
    specs: HeavyTruckSpecs,
    trip_logs: List[Dict],
):
    """Simulate a single 40-ton truck traversing NH48 with greedy swap decisions."""
    yield env.timeout(truck["departure_min"])

    # Adjust vehicle mass to reflect the truck's specific payload
    truck_specs = HeavyTruckSpecs(gross_vehicle_mass_kg=truck["gross_mass_tons"] * 1000.0)
    soc = float(truck["initial_soc"])
    total_energy_used_kwh = 0.0
    swaps_completed = 0
    stranded = False

    for idx in range(len(ordered_nodes) - 1):
        curr_node = ordered_nodes[idx]
        next_node = ordered_nodes[idx + 1]

        dist_km = abs(next_node["cumulative_distance_km"] - curr_node["cumulative_distance_km"])
        elev_diff_m = next_node["elevation_m"] - curr_node["elevation_m"]
        grade_pct = (elev_diff_m / (dist_km * 1000.0)) * 100.0 if dist_km > 0 else 0.0

        # Travel across segment
        travel_mins = (dist_km / truck_specs.cruise_speed_kmh) * 60.0
        yield env.timeout(travel_mins)

        seg_kwh = compute_segment_energy_kwh(dist_km, grade_pct, truck_specs)
        total_energy_used_kwh += seg_kwh
        soc -= seg_kwh / truck_specs.battery_capacity_kwh
        soc = min(soc, 1.0)  # Cap at 100% during regenerative braking

        if soc <= 0.02:
            stranded = True
            break

        # Greedy policy: if arriving at a swap station and SoC < 25%, swap immediately
        if next_node["is_swap_station"] and soc < LOW_SOC_SWAP_THRESHOLD:
            station = stations[next_node["id"]]
            yield env.process(station.handle_truck_arrival(truck["truck_id"], round(soc, 3)))
            soc = station.cfg.target_soc
            swaps_completed += 1

    trip_logs.append({
        "truck_id": truck["truck_id"],
        "direction": truck["direction"],
        "gross_mass_tons": truck["gross_mass_tons"],
        "total_energy_kwh": round(total_energy_used_kwh, 2),
        "swaps_completed": swaps_completed,
        "final_soc": round(max(soc, 0.0), 3),
        "stranded": stranded,
    })


def run_greedy_baseline(num_trucks: int = 240, output_dir: Path = Path("data")) -> pd.DataFrame:
    """Execute a full 24-hour corridor simulation under the greedy baseline policy."""
    output_dir.mkdir(parents=True, exist_ok=True)
    env = simpy.Environment()
    specs = HeavyTruckSpecs()

    eastbound_route = build_corridor_route()
    westbound_route = list(reversed(eastbound_route))
    stations = initialize_corridor_stations(env, eastbound_route)

    fleet_df = generate_daily_fleet_schedule(num_trucks=num_trucks, specs=specs, seed=42)
    trip_logs: List[Dict] = []

    for _, row in fleet_df.iterrows():
        route = eastbound_route if row["direction"] == "CHN_TO_BLR" else westbound_route
        env.process(simulate_truck_journey(env, row.to_dict(), route, stations, specs, trip_logs))

    # Run for 30 hours so trucks departing late at 23:00 complete their 5-hour corridor trip
    env.run(until=30 * 60)

    # Aggregate station KPIs
    station_rows = []
    for stn_id, stn in stations.items():
        summary = stn.metrics.summary()
        station_rows.append({"station_id": stn.cfg.station_id, **summary})

    kpi_df = pd.DataFrame(station_rows)
    trips_df = pd.DataFrame(trip_logs)

    kpi_df.to_csv(output_dir / "nh48_baseline_kpis.csv", index=False)
    trips_df.to_csv(output_dir / "nh48_baseline_trips.csv", index=False)

    print("🚦 Greedy Baseline Corridor Simulation Complete (240 Heavy Trucks):")
    print(kpi_df.to_string(index=False))
    print(
        f"\n🚛 Fleet Completion Summary: "
        f"{int((~trips_df['stranded']).sum())}/{len(trips_df)} completed | "
        f"Total Swaps: {int(trips_df['swaps_completed'].sum())} | "
        f"Stranded Trucks: {int(trips_df['stranded'].sum())}"
    )
    print(f"💾 Saved station KPIs to '{output_dir}/nh48_baseline_kpis.csv'.")

    return kpi_df


if __name__ == "__main__":
    run_greedy_baseline()
