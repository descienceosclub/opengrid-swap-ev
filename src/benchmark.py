"""
Issue #9: End-to-End Pipeline & Comparative Benchmark Report Generator

Executes the complete OpenGrid-Swap pipeline across Milestones 1-3:
  1. Geospatial NH48 route & solar profile generation (Issues #1 & #2)
  2. 40-ton truck energy physics & fleet demand generation (Issue #3)
  3. Multi-station Greedy Baseline simulation (Issue #5)
  4. OR-Tools MILP Solar-Aware Charging Optimization across all stations (Issue #6)

Compares uncoordinated "Greedy" charging against "MILP Solar-Optimized"
scheduling and exports a formatted Markdown report to 'docs/BENCHMARK_REPORT.md'.
"""

from datetime import datetime
from pathlib import Path
import sys
from typing import Dict, List
import pandas as pd

# Ensure 'src/' imports resolve cleanly when invoked from repo root
SRC_DIR = Path(__file__).resolve().parent
sys.path.append(str(SRC_DIR))

from geospatial.nh48_corridor import build_corridor_dataset
from geospatial.solar_profiles import build_solar_profiles
from optimization.solar_milp_scheduler import load_station_solar_data, solve_smart_charging_schedule
from simulation.greedy_baseline import run_greedy_baseline
from simulation.truck_physics import run_physics_pipeline


def compute_greedy_station_cost(station_df: pd.DataFrame, hourly_swaps: List[int], pack_kwh: float = 300.0) -> Dict:
    """
    Calculate electricity cost, peak grid draw, and solar share if every swapped pack
    is recharged immediately upon arrival (uncoordinated greedy charging).
    """
    total_cost_inr = 0.0
    total_solar_kwh = 0.0
    total_grid_kwh = 0.0
    peak_grid_kw = 0.0

    for t in range(24):
        demand_kw = hourly_swaps[t] * pack_kwh
        solar_avail = float(station_df.loc[t, "solar_generation_kw"])
        tariff = float(station_df.loc[t, "grid_tariff_inr_kwh"])

        solar_used = min(demand_kw, solar_avail)
        grid_import = max(demand_kw - solar_used, 0.0)

        total_solar_kwh += solar_used
        total_grid_kwh += grid_import
        total_cost_inr += grid_import * tariff
        peak_grid_kw = max(peak_grid_kw, grid_import)

    total_kwh = total_solar_kwh + total_grid_kwh
    solar_share = (total_solar_kwh / total_kwh * 100.0) if total_kwh > 0 else 0.0

    return {
        "grid_cost_inr": round(total_cost_inr, 2),
        "peak_grid_kw": round(peak_grid_kw, 1),
        "solar_share_pct": round(solar_share, 1),
    }


def run_full_benchmark(num_trucks: int = 240, data_dir: Path = Path("data"), docs_dir: Path = Path("docs")):
    """Run all pipeline stages and generate 'docs/BENCHMARK_REPORT.md'."""
    data_dir.mkdir(parents=True, exist_ok=True)
    docs_dir.mkdir(parents=True, exist_ok=True)

    print("🚀 Step 1/4: Building NH48 geospatial corridor & solar profiles...")
    nodes_df, _ = build_corridor_dataset(output_dir=data_dir)
    build_solar_profiles(output_dir=data_dir)

    print("\n🚀 Step 2/4: Computing 40-ton truck physics & daily fleet demand...")
    run_physics_pipeline(output_dir=data_dir)

    print("\n🚀 Step 3/4: Running 24-hour Greedy Baseline corridor simulation...")
    baseline_kpi_df = run_greedy_baseline(num_trucks=num_trucks, output_dir=data_dir)
    trips_df = pd.read_csv(data_dir / "nh48_baseline_trips.csv")

    print("\n🚀 Step 4/4: Running OR-Tools MILP Solar Charging Optimization across all stations...")
    station_ids = nodes_df[nodes_df["is_swap_station"] == True]["id"].tolist()

    # Representative hourly swap demand profile per station (scaled to corridor traffic)
    base_hourly_swaps = [
        1, 1, 1, 2, 2, 3,
        2, 2, 1, 1, 1, 1,
        1, 1, 1, 1, 2, 2,
        3, 3, 2, 2, 1, 1,
    ]

    comparison_rows = []
    for stn_id in station_ids:
        stn_solar_df = load_station_solar_data(station_id=stn_id, solar_csv=data_dir / "nh48_solar_profiles.csv")
        greedy_stats = compute_greedy_station_cost(stn_solar_df, base_hourly_swaps)
        milp_stats = solve_smart_charging_schedule(stn_solar_df, base_hourly_swaps)

        cost_saving_pct = (
            ((greedy_stats["grid_cost_inr"] - milp_stats["total_grid_cost_inr"]) / greedy_stats["grid_cost_inr"]) * 100.0
            if greedy_stats["grid_cost_inr"] > 0
            else 0.0
        )

        comparison_rows.append({
            "Station": stn_id,
            "Greedy Cost (₹)": f"₹{greedy_stats['grid_cost_inr']:,.0f}",
            "MILP Cost (₹)": f"₹{milp_stats['total_grid_cost_inr']:,.0f}",
            "Cost Reduction": f"{cost_saving_pct:.1f}%",
            "Greedy Peak (kW)": greedy_stats["peak_grid_kw"],
            "MILP Peak (kW)": milp_stats["peak_grid_import_kw"],
            "Greedy Solar %": f"{greedy_stats['solar_share_pct']}%",
            "MILP Solar %": f"{milp_stats['solar_utilization_pct']}%",
        })

    comp_df = pd.DataFrame(comparison_rows)

    # Calculate macro environmental impact (diesel displacement)
    total_corridor_km = float(trips_df["swaps_completed"].count() * 314.29)
    diesel_displaced_liters = round(total_corridor_km / 3.2)  # ~3.2 km/L for 40-ton diesel rig
    diesel_displaced_barrels = round(diesel_displaced_liters / 158.987, 1)
    co2_avoided_tons = round((diesel_displaced_liters * 2.68) / 1000.0, 2)

    # Render Markdown Benchmark Report
    report_path = docs_dir / "BENCHMARK_REPORT.md"
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M IST")

    report_md = f"""# 📊 OpenGrid-Swap Benchmark Report (NH48 Corridor)

*Generated automatically by `src/benchmark.py` on {timestamp} • Descience Opensource Club (DOS Club)*

## 1. Executive Summary & Environmental Impact ({num_trucks} Trucks/Day)
* **Corridor Simulated:** Chennai (Sriperumbudur) ↔ Bengaluru (Electronic City) (`314.29 km`, `+872 m` net elevation climb)
* **Daily Diesel Displaced:** **{diesel_displaced_liters:,} liters** (~**{diesel_displaced_barrels} barrels/day**)
* **Tailpipe CO₂ Avoided:** **{co2_avoided_tons} metric tons/day**
* **Fleet Completion Rate:** **{int((~trips_df['stranded']).sum())}/{len(trips_df)} trucks** completed without stranding

---

## 2. Greedy Baseline Station Queue Metrics (Milestone 2)

{baseline_kpi_df.to_markdown(index=False)}

---

## 3. Charging Optimization Benchmark: Greedy vs. OR-Tools MILP (Milestone 3)
Comparing uncoordinated immediate charging (**Greedy**) against solar-aware Mixed-Integer Linear Programming (**MILP**) across all 5 NH48 swap hubs:

{comp_df.to_markdown(index=False)}

### Key Takeaways for Contributors
1. **Peak Shaving:** Shifting pack recharging into the 10:00–15:00 solar surplus window sharply reduces peak transformer load (`kW`) during evening freight waves.
2. **Tariff Arbitrage:** Avoiding 18:00–22:00 industrial Time-of-Use penalties cuts daily grid electricity expenditure across every corridor hub.
3. **Next Steps (Issue #7 & #8):** Integrate the RL routing agent (`rl_routing_agent.py`) into the multi-station `SimPy` loop to eliminate queue spikes at congested ghat stations like `STN_03` (Krishnagiri).
"""

    report_path.write_text(report_md, encoding="utf-8")
    print(f"\n✅ End-to-End Benchmark Complete! Report saved to '{report_path}'.")


if __name__ == "__main__":
    run_full_benchmark()
