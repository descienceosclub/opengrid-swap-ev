"""
Issue #6: MILP-Based Smart Charging Scheduler (Google OR-Tools)

Formulates a Mixed-Integer Linear Programming (MILP) model to schedule hourly
battery pack recharging at an NH48 swap station. Maximizes local solar PV
utilization, respects distribution transformer limits, avoids expensive evening
Time-of-Use (ToU) peak tariffs, and guarantees zero truck swap stockouts.
"""

from pathlib import Path
from typing import Dict, List
from ortools.linear_solver import pywraplp
import pandas as pd


def load_station_solar_data(
    station_id: str = "STN_03",
    solar_csv: Path = Path("data/nh48_solar_profiles.csv"),
) -> pd.DataFrame:
    """Load 24-hour solar generation and ToU tariff profile for a target station."""
    if solar_csv.exists():
        df = pd.read_csv(solar_csv)
        stn_df = df[df["station_id"] == station_id].sort_values("hour").reset_index(drop=True)
        if len(stn_df) == 24:
            return stn_df

    # Fallback 24-hour profile (Krishnagiri STN_03 defaults) if Issue #2 hasn't been run yet
    hours = list(range(24))
    solar_kw = [
        0, 0, 0, 0, 0, 0,
        60, 290, 610, 950, 1240, 1430,
        1510, 1450, 1260, 960, 620, 280,
        40, 0, 0, 0, 0, 0,
    ]
    tariffs = [
        9.50 if 18 <= h <= 22 else (5.20 if 10 <= h <= 15 else 6.80)
        for h in hours
    ]
    return pd.DataFrame({
        "station_id": station_id,
        "hour": hours,
        "solar_generation_kw": solar_kw,
        "grid_transformer_limit_kw": [1000.0] * 24,
        "grid_tariff_inr_kwh": tariffs,
    })


def solve_smart_charging_schedule(
    station_df: pd.DataFrame,
    hourly_truck_swaps: List[int],
    num_chargers: int = 6,
    charger_power_kw: float = 250.0,
    pack_energy_needed_kwh: float = 300.0,
    initial_ready_packs: int = 10,
    total_station_packs: int = 14,
) -> Dict:
    """
    Solve the 24-hour battery charging schedule using OR-Tools SCIP MILP solver.

    Decision Variables per hour t in [0..23]:
      - packs_charged[t] (int): Number of packs recharged during hour t
      - grid_import_kw[t] (float): Power drawn from distribution grid (kW)
      - solar_used_kw[t] (float): Local solar PV power used for charging (kW)
      - ready_packs[t] (int): Inventory of fully charged packs at end of hour t
    """
    solver = pywraplp.Solver.CreateSolver("SCIP")
    if not solver:
        raise RuntimeError("OR-Tools SCIP solver unavailable. Check 'ortools' installation.")

    horizon = 24
    packs_charged = {}
    grid_import_kw = {}
    solar_used_kw = {}
    ready_packs = {}

    for t in range(horizon):
        solar_avail = float(station_df.loc[t, "solar_generation_kw"])
        grid_limit = float(station_df.loc[t, "grid_transformer_limit_kw"])

        packs_charged[t] = solver.IntVar(0, num_chargers, f"packs_charged_{t}")
        solar_used_kw[t] = solver.NumVar(0.0, solar_avail, f"solar_used_{t}")
        grid_import_kw[t] = solver.NumVar(0.0, grid_limit, f"grid_import_{t}")
        ready_packs[t] = solver.IntVar(1, total_station_packs, f"ready_packs_{t}")

        # 1. Power balance: total charging power = solar used + grid imported
        # Each pack charged in 1 hour consumes 'pack_energy_needed_kwh' (kWh/h == kW avg)
        total_charging_kw = packs_charged[t] * pack_energy_needed_kwh
        solver.Add(solar_used_kw[t] + grid_import_kw[t] >= total_charging_kw)
        solver.Add(total_charging_kw <= num_chargers * charger_power_kw)

        # 2. Inventory conservation:
        # ready[t] = ready[t-1] + packs_charged[t-1] - trucks_swapped[t]
        prev_ready = initial_ready_packs if t == 0 else ready_packs[t - 1]
        prev_charged = 0 if t == 0 else packs_charged[t - 1]
        solver.Add(ready_packs[t] == prev_ready + prev_charged - hourly_truck_swaps[t])

        # 3. Cannot charge more depleted packs than physically exist at the station
        depleted_available = total_station_packs - prev_ready
        solver.Add(packs_charged[t] <= depleted_available)

    # 4. End-of-day sustainability: finish hour 23 with at least initial inventory
    solver.Add(ready_packs[horizon - 1] >= initial_ready_packs)

    # Objective: Minimize total grid electricity cost (INR) + slight penalty on grid draw
    # to prioritize free local solar PV whenever available
    objective = solver.Objective()
    for t in range(horizon):
        tariff = float(station_df.loc[t, "grid_tariff_inr_kwh"])
        objective.SetCoefficient(grid_import_kw[t], tariff)
        objective.SetCoefficient(solar_used_kw[t], 0.05)  # Small tie-breaker weight
    objective.SetMinimization()

    status = solver.Solve()
    if status != pywraplp.Solver.OPTIMAL:
        raise ValueError(f"MILP solver did not find an optimal solution (status={status}).")

    schedule_rows = []
    for t in range(horizon):
        c_packs = int(round(packs_charged[t].solution_value()))
        s_kw = round(solar_used_kw[t].solution_value(), 1)
        g_kw = round(grid_import_kw[t].solution_value(), 1)
        r_packs = int(round(ready_packs[t].solution_value()))
        tariff = float(station_df.loc[t, "grid_tariff_inr_kwh"])

        schedule_rows.append({
            "hour": t,
            "truck_swaps": hourly_truck_swaps[t],
            "packs_charged": c_packs,
            "ready_packs_end": r_packs,
            "solar_avail_kw": round(float(station_df.loc[t, "solar_generation_kw"]), 1),
            "solar_used_kw": s_kw,
            "grid_import_kw": g_kw,
            "grid_cost_inr": round(g_kw * tariff, 2),
        })

    result_df = pd.DataFrame(schedule_rows)
    total_energy = result_df["solar_used_kw"].sum() + result_df["grid_import_kw"].sum()
    solar_share_pct = (result_df["solar_used_kw"].sum() / total_energy * 100.0) if total_energy > 0 else 0.0

    return {
        "schedule_df": result_df,
        "total_grid_cost_inr": round(result_df["grid_cost_inr"].sum(), 2),
        "peak_grid_import_kw": round(result_df["grid_import_kw"].max(), 1),
        "solar_utilization_pct": round(solar_share_pct, 1),
    }


def run_optimization_demo(output_dir: Path = Path("data")):
    """Run MILP solar charging optimization on Krishnagiri (STN_03) and export schedule."""
    output_dir.mkdir(parents=True, exist_ok=True)
    station_df = load_station_solar_data(station_id="STN_03", solar_csv=output_dir / "nh48_solar_profiles.csv")

    # Realistic 24-hour heavy truck arrival demand (38 trucks/day at Krishnagiri)
    hourly_swaps = [
        1, 1, 1, 2, 2, 3,   # 00:00 - 05:00 (early morning freight wave)
        2, 2, 1, 1, 1, 1,   # 06:00 - 11:00
        1, 1, 1, 1, 2, 2,   # 12:00 - 17:00
        3, 3, 2, 2, 1, 1,   # 18:00 - 23:00 (evening peak freight wave)
    ]

    result = solve_smart_charging_schedule(station_df, hourly_swaps)
    sched_df = result["schedule_df"]
    out_path = output_dir / "stn03_optimized_schedule.csv"
    sched_df.to_csv(out_path, index=False)

    print("🧠 OR-Tools MILP Smart Charging Optimization (STN_03 Krishnagiri):")
    print(sched_df.to_string(index=False))
    print("\n📊 Optimization KPI Summary:")
    print(f"  - Total 24h Grid Electricity Cost : ₹{result['total_grid_cost_inr']:,.2f}")
    print(f"  - Peak Distribution Grid Load     : {result['peak_grid_import_kw']} kW")
    print(f"  - Direct Solar Energy Share       : {result['solar_utilization_pct']}%")
    print(f"\n💾 Saved optimized hourly schedule to '{out_path}'.")


if __name__ == "__main__":
    run_optimization_demo()
