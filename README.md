# 🚛⚡ OpenGrid-Swap: Heavy-Duty EV Battery Swap & Solar Load Optimizer

An open-source simulation and AI optimization engine built by **Descience Opensource Club (DOS Club)** to model 40-ton electric freight trucks running along the **Chennai–Bengaluru (NH48) freight corridor**.

## 🌍 Why This Project Exists
Heavy-duty electric trucks are rapidly scaling globally, proving that 3-to-5-minute automated battery swapping can eliminate massive amounts of daily diesel consumption. To accelerate this transition in India using abundant **solar and wind energy**, we need smart algorithms that coordinate truck routing, swap-station inventory, and renewable microgrid charging without overloading local distribution transformers.

## 🎯 Core Objectives
* **Geospatial Modeling:** Extract real road topology, elevation gradients, and solar irradiance profiles along the NH48 corridor.
* **Discrete-Event Simulation:** Model heavy-duty truck arrivals, 3-minute battery swap bays, and charger queues.
* **AI & Operations Research:** Optimize charging schedules (MILP) and truck routing (RL) to maximize solar energy utilization and minimize wait times.
* **Interactive Visualization:** Replay corridor traffic, battery inventory, and grid load curves in real time.

## 📁 Repository Structure

```text
opengrid-swap-ev/
├── data/                   # NH48 road graphs, elevation & solar profiles
├── src/
│   ├── geospatial/         # Issue #1 & #2: OSMnx graphs & solar profiles
│   ├── simulation/         # Issue #3, #4, #5: SimPy truck & station mechanics
│   ├── optimization/       # Issue #6 & #7: OR-Tools MILP & RL routing
│   └── dashboard/          # Issue #8: Streamlit & Folium visualizer
├── docs/                   # Architecture diagrams & benchmark reports
├── ROADMAP.md              # Full issue roadmap & milestones
├── CONTRIBUTING.md         # Rules for branching, PRs, and issue claims
├── requirements.txt        # Core Python dependencies
└── README.md               # Project overview & quickstart
```

## 🚀 Quickstart

```bash
# 1. Clone your fork
git clone https://github.com<your-username>/opengrid-swap-ev.git
cd opengrid-swap-ev

# 2. Create and activate a virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt
```

## 🤝 How to Contribute
We welcome student contributors across AI/ML, data engineering, simulation, and frontend development!
1. Check the [**Issues**](../../issues) tab or [`ROADMAP.md`](ROADMAP.md) for open tasks.
2. Read [`CONTRIBUTING.md`](CONTRIBUTING.md) before claiming an issue or opening a Pull Request.

---
*Maintained by **Descience Opensource Club (DOS Club)**.*
