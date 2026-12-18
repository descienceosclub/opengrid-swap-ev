"""
Issue #4: Implement Swap Station Queue & Bay Mechanics (SimPy)

Models an automated heavy-duty EV battery-swap station with N swap bays,
M chargers, and a finite inventory of 400 kWh LFP battery packs.
"""

from dataclasses import dataclass, field
from typing import Dict, List
import random
import simpy


@dataclass
class StationConfig:
    station_id: str = "STN_02_VELLORE"
    num_swap_bays: int = 2          # Automated robotic swap lanes
    num_chargers: int = 6           # 250 kW DC fast chargers for pack racks
    total_battery_packs: int = 12   # Total packs owned by the station
    pack_capacity_kwh: float = 400.0
    charger_power_kw: float = 250.0
    swap_duration_mins: float = 3.5 # Automated chassis swap time
    target_soc: float = 0.95        # Recharge packs to 95% SoC


@dataclass
class SimulationMetrics:
    trucks_served: int = 0
    wait_times_mins: List[float] = field(default_factory=list)
    stockout_events: int = 0
    total_energy_dispensed_kwh: float = 0.0

    def summary(self) -> Dict[str, float]:
        avg_wait = sum(self.wait_times_mins) / len(self.wait_times_mins) if self.wait_times_mins else 0.0
        max_wait = max(self.wait_times_mins) if self.wait_times_mins else 0.0
        return {
            "trucks_served": self.trucks_served,
            "avg_wait_mins": round(avg_wait, 2),
            "max_wait_mins": round(max_wait, 2),
            "stockout_events": self.stockout_events,
            "total_energy_dispensed_kwh": round(self.total_energy_dispensed_kwh, 1),
        }


class BatterySwapStation:
    """Discrete-event simulation model of a heavy-duty EV swap station."""

    def __init__(self, env: simpy.Environment, config: StationConfig):
        self.env = env
        self.cfg = config
        self.metrics = SimulationMetrics()

        # SimPy resources
        self.swap_bays = simpy.Resource(env, capacity=config.num_swap_bays)
        self.chargers = simpy.Resource(env, capacity=config.num_chargers)

        # Store holding ready-to-use charged battery packs (initialized at target SoC)
        self.charged_packs = simpy.Store(env, capacity=config.total_battery_packs)
        for _ in range(config.total_battery_packs):
            self.charged_packs.put(config.target_soc)

    def recharge_depleted_pack(self, incoming_soc: float):
        """Background process: queue a depleted pack at a charger and return it to inventory."""
        energy_needed_kwh = (self.cfg.target_soc - incoming_soc) * self.cfg.pack_capacity_kwh
        charge_duration_mins = (energy_needed_kwh / self.cfg.charger_power_kw) * 60.0

        with self.chargers.request() as req:
            yield req
            yield self.env.timeout(max(charge_duration_mins, 1.0))
            yield self.charged_packs.put(self.cfg.target_soc)

    def handle_truck_arrival(self, truck_id: str, arrival_soc: float):
        """Process a single 40-ton truck arriving for a battery swap."""
        arrival_time = self.env.now

        if len(self.charged_packs.items) == 0:
            self.metrics.stockout_events += 1

        # 1. Wait for an available swap bay AND a charged battery pack
        with self.swap_bays.request() as bay_req:
            yield bay_req
            charged_soc = yield self.charged_packs.get()

            wait_mins = self.env.now - arrival_time
            self.metrics.wait_times_mins.append(wait_mins)

            # 2. Perform automated battery swap
            yield self.env.timeout(self.cfg.swap_duration_mins)

            # 3. Record metrics & trigger background recharging of the depleted pack
            dispensed_kwh = (charged_soc - arrival_soc) * self.cfg.pack_capacity_kwh
            self.metrics.trucks_served += 1
            self.metrics.total_energy_dispensed_kwh += max(dispensed_kwh, 0.0)

            self.env.process(self.recharge_depleted_pack(arrival_soc))


def truck_traffic_generator(env: simpy.Environment, station: BatterySwapStation, trucks_per_hour: float):
    """Generates stochastic truck arrivals along the highway."""
    truck_count = 0
    mean_interarrival_mins = 60.0 / trucks_per_hour

    while True:
        yield env.timeout(random.expovariate(1.0 / mean_interarrival_mins))
        truck_count += 1
        arrival_soc = round(random.uniform(0.12, 0.30), 2)
        env.process(station.handle_truck_arrival(f"TRUCK_{truck_count:04d}", arrival_soc))


def run_demo(sim_hours: int = 24, trucks_per_hour: float = 4.5):
    """Run a 24-hour single-station stress test."""
    random.seed(42)
    env = simpy.Environment()
    cfg = StationConfig()
    station = BatterySwapStation(env, cfg)

    env.process(truck_traffic_generator(env, station, trucks_per_hour))
    env.run(until=sim_hours * 60)

    print(f"⚡ Simulation Complete: {cfg.station_id} ({sim_hours} hrs @ ~{trucks_per_hour} trucks/hr)")
    for key, val in station.metrics.summary().items():
        print(f"  - {key}: {val}")


if __name__ == "__main__":
    run_demo()
