"""
Issue #7: Dynamic Truck-to-Station Routing Agent (Gymnasium RL Environment)

Wraps the NH48 corridor energy physics (Issue #3) and swap station inventory
dynamics into a standard OpenAI/Farama Gymnasium environment. Trains a tabular
Q-learning baseline agent (ready to upgrade to PPO/DQN via Stable-Baselines3)
that decides at each station whether to swap or bypass based on SoC, upcoming
elevation climb, and station queue congestion.
"""

from pathlib import Path
import random
import sys
from typing import Dict, List, Optional, Tuple
import gymnasium as gym
from gymnasium import spaces
import numpy as np

# Ensure 'src/' imports work when running directly from repository root
sys.path.append(str(Path(__file__).resolve().parents[1]))

from geospatial.nh48_corridor import FALLBACK_ELEVATIONS_M, NH48_WAYPOINTS, haversine_km
from simulation.truck_physics import HeavyTruckSpecs, compute_segment_energy_kwh


def build_station_to_station_legs() -> List[Dict]:
    """Aggregate waypoint segments into direct legs between the 5 NH48 swap stations."""
    nodes = []
    cum_km = 0.0
    for idx, wp in enumerate(NH48_WAYPOINTS):
        elev = FALLBACK_ELEVATIONS_M[wp["id"]]
        if idx > 0:
            prev = NH48_WAYPOINTS[idx - 1]
            cum_km = round(cum_km + haversine_km((prev["lat"], prev["lon"]), (wp["lat"], wp["lon"])), 2)
        nodes.append({**wp, "elevation_m": elev, "cumulative_distance_km": cum_km})

    swap_indices = [i for i, n in enumerate(nodes) if n["is_swap_station"]]
    specs = HeavyTruckSpecs()
    legs = []

    for idx in range(len(swap_indices) - 1):
        start_i = swap_indices[idx]
        end_i = swap_indices[idx + 1]
        leg_dist = 0.0
        leg_energy = 0.0

        for sub_i in range(start_i, end_i):
            a, b = nodes[sub_i], nodes[sub_i + 1]
            d_km = round(b["cumulative_distance_km"] - a["cumulative_distance_km"], 2)
            grade = ((b["elevation_m"] - a["elevation_m"]) / (d_km * 1000.0)) * 100.0 if d_km > 0 else 0.0
            leg_dist += d_km
            leg_energy += compute_segment_energy_kwh(d_km, grade, specs)

        legs.append({
            "from_station": nodes[start_i]["id"],
            "to_station": nodes[end_i]["id"],
            "distance_km": round(leg_dist, 2),
            "energy_kwh": round(leg_energy, 2),
        })
    return legs


class NH48SwapRoutingEnv(gym.Env):
    """
    Gymnasium environment for dynamic battery-swap routing along NH48.

    Observation Space (Box, shape=(4,)):
      [0] station_idx_norm : Normalized progress along stations (0.0 to 1.0)
      [1] soc              : Current truck battery State of Charge (0.0 to 1.0)
      [2] next_leg_soc_req : Fraction of 400 kWh pack needed to reach next station
      [3] queue_wait_norm  : Normalized expected station wait time (0.0 = 0m, 1.0 = 30m+)

    Action Space (Discrete(2)):
      0 = Bypass current station and drive to next hub
      1 = Swap battery at current station (restores SoC to 0.95, incurs wait penalty)
    """

    metadata = {"render_modes": ["human"]}

    def __init__(self, seed: Optional[int] = None):
        super().__init__()
        self.legs = build_station_to_station_legs()
        self.num_stations = len(self.legs) + 1
        self.pack_capacity_kwh = 400.0
        self.target_soc = 0.95

        self.observation_space = spaces.Box(
            low=np.array([0.0, 0.0, 0.0, 0.0], dtype=np.float32),
            high=np.array([1.0, 1.0, 1.5, 1.0], dtype=np.float32),
        )
        self.action_space = spaces.Discrete(2)

        self._rng = random.Random(seed)
        self.current_step = 0
        self.soc = 0.85
        self.station_waits_mins: List[float] = []
        self.total_wait_mins = 0.0
        self.swaps_count = 0

    def _get_obs(self) -> np.ndarray:
        next_req = (
            self.legs[self.current_step]["energy_kwh"] / self.pack_capacity_kwh
            if self.current_step < len(self.legs)
            else 0.0
        )
        wait_norm = min(self.station_waits_mins[self.current_step] / 30.0, 1.0)
        return np.array(
            [
                self.current_step / (self.num_stations - 1),
                self.soc,
                next_req,
                wait_norm,
            ],
            dtype=np.float32,
        )

    def reset(self, *, seed: Optional[int] = None, options: Optional[dict] = None) -> Tuple[np.ndarray, Dict]:
        super().reset(seed=seed)
        if seed is not None:
            self._rng.seed(seed)

        self.current_step = 0
        self.soc = round(self._rng.uniform(0.55, 0.95), 2)
        # Simulate stochastic station congestion (e.g., Krishnagiri STN_03 often congested)
        self.station_waits_mins = [
            round(self._rng.uniform(0.0, 8.0), 1),
            round(self._rng.uniform(2.0, 14.0), 1),
            round(self._rng.uniform(8.0, 28.0), 1),  # High congestion at STN_03 ghat hub
            round(self._rng.uniform(1.0, 10.0), 1),
            0.0,
        ]
        self.total_wait_mins = 0.0
        self.swaps_count = 0
        return self._get_obs(), {}

    def step(self, action: int) -> Tuple[np.ndarray, float, bool, bool, Dict]:
        assert self.action_space.contains(action), f"Invalid action {action}"
        reward = 0.0

        # Execute swap decision at current station
        if action == 1:
            wait = self.station_waits_mins[self.current_step] + 3.5  # Queue wait + 3.5m swap
            self.total_wait_mins += wait
            self.swaps_count += 1
            self.soc = self.target_soc
            # Penalize swap fee + waiting time
            reward -= 2.0 + (wait * 0.4)

        # Drive leg to next station
        leg = self.legs[self.current_step]
        soc_consumed = leg["energy_kwh"] / self.pack_capacity_kwh
        self.soc -= soc_consumed
        self.current_step += 1

        # Check if truck ran out of charge mid-highway
        if self.soc <= 0.05:
            reward -= 100.0  # Severe stranding penalty
            return self._get_obs(), reward, True, False, {"stranded": True, "wait_mins": self.total_wait_mins}

        # Reached Electronic City destination (STN_05)
        terminated = self.current_step >= len(self.legs)
        if terminated:
            reward += 40.0 + (self.soc * 10.0)  # Completion bonus + remaining battery value

        return (
            self._get_obs(),
            round(reward, 2),
            terminated,
            False,
            {"stranded": False, "wait_mins": round(self.total_wait_mins, 1), "swaps": self.swaps_count},
        )


def discretize_obs(obs: np.ndarray) -> Tuple[int, int, int]:
    """Bucket continuous observation into discrete state tuple for tabular Q-learning."""
    stn_idx = int(round(obs[0] * 4))
    soc_bin = int(np.clip(obs[1] * 10, 0, 10))
    congestion_bin = 1 if obs[3] > 0.4 else 0
    return (stn_idx, soc_bin, congestion_bin)


def train_and_evaluate_agent(episodes: int = 4000):
    """Train a baseline Q-learning routing policy and compare against greedy routing."""
    env = NH48SwapRoutingEnv(seed=42)
    q_table: Dict[Tuple[int, int, int], np.ndarray] = {}

    alpha = 0.15
    gamma = 0.98
    epsilon = 1.0

    for ep in range(episodes):
        obs, _ = env.reset()
        state = discretize_obs(obs)
        done = False

        while not done:
            q_table.setdefault(state, np.zeros(env.action_space.n))
            if random.random() < epsilon:
                action = env.action_space.sample()
            else:
                action = int(np.argmax(q_table[state]))

            next_obs, reward, terminated, truncated, _ = env.step(action)
            next_state = discretize_obs(next_obs)
            q_table.setdefault(next_state, np.zeros(env.action_space.n))

            best_next = np.max(q_table[next_state])
            q_table[state][action] += alpha * (reward + gamma * best_next - q_table[state][action])

            state = next_state
            done = terminated or truncated

        epsilon = max(0.05, epsilon * 0.999)

    # Evaluate RL policy vs. Greedy (<45% SoC threshold) across 200 test trips
    rl_waits, rl_stranded = [], 0
    greedy_waits, greedy_stranded = [], 0

    for test_seed in range(200):
        # 1. RL Agent rollout
        obs, _ = env.reset(seed=1000 + test_seed)
        done = False
        while not done:
            st = discretize_obs(obs)
            act = int(np.argmax(q_table.get(st, np.zeros(2))))
            obs, _, terminated, truncated, info = env.step(act)
            done = terminated or truncated
        rl_waits.append(info["wait_mins"])
        rl_stranded += int(info["stranded"])

        # 2. Greedy Heuristic rollout (swap whenever SoC < 45%)
        obs, _ = env.reset(seed=1000 + test_seed)
        done = False
        while not done:
            act = 1 if obs[1] < 0.45 else 0
            obs, _, terminated, truncated, info = env.step(act)
            done = terminated or truncated
        greedy_waits.append(info["wait_mins"])
        greedy_stranded += int(info["stranded"])

    print("🤖 RL Corridor Routing Agent Evaluation (200 NH48 Trips):")
    print(f"  - Greedy Policy -> Avg Wait: {np.mean(greedy_waits):.2f} mins | Stranded: {greedy_stranded}/200")
    print(f"  - RL Agent      -> Avg Wait: {np.mean(rl_waits):.2f} mins | Stranded: {rl_stranded}/200")


if __name__ == "__main__":
    train_and_evaluate_agent()
