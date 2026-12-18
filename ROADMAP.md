# opengrid-swap-ev

An open-source, grid-aware platform for EV battery swapping orchestration, station load balancing, and interoperable telemetry.

> **Welcome Students & First-Time Contributors!** 
> Whether you are learning backend development, IoT/telemetry, energy systems, or frontend dashboards, this repository is designed for hands-on learning and open-source contribution. Check out the **[How to Contribute](#-contributing-for-students)** section below to get started!

---

## Overview

`opengrid-swap-ev` connects EV battery swapping stations with local power grids to optimize charging schedules, reduce peak electricity demand, and standardize battery-to-station communication.

### Core Modules
* **Telemetry Service:** Ingests real-time battery data (State of Charge, State of Health, temperature).
* **Smart Charging Engine:** Schedules depleted battery recharging during off-peak or high-renewable grid hours.
* **Station Inventory & Swap API:** Tracks available batteries across swap bays and logs swap events.
* **Grid Simulator (Mock Environment):** Simulates grid load, electricity tariffs, and incoming EV swap requests for local testing without physical hardware.

---

## Roadmap

### Phase 1: Core Architecture & Telemetry (Completed)
- [x] Define open data models for Battery Packs, Swap Stations, and Vehicles
- [x] Build telemetry ingestion endpoints for BMS metrics (`SoC`, `SoH`, `temperature`)
- [x] Basic station inventory tracker and swap transaction ledger
- [x] Local development setup

### Phase 2: Smart Charging & Grid Integration (In Progress — *Active Student Tasks!*)
- [x] Basic Time-of-Use (ToU) tariff configuration
- [ ] **Grid Carbon Intensity API:** Fetch live or mock carbon/renewable data to prioritize clean charging windows
- [ ] **Load-Balancing Algorithm:** Distribute power safely across multi-bay swap cabinets
- [ ] **Stockout Prevention Logic:** Maintain a minimum reserve of charged batteries during peak traffic hours
- [ ] **Unit & Integration Tests:** Expand test coverage for swap transactions and charging schedules

### Phase 3: Interoperability & Dashboards (Planned)
- [ ] **Operator Dashboard UI:** Visualize live station battery status, grid load, and swap history
- [ ] **Fleet Reservation API:** Allow delivery/fleet apps to reserve a charged battery pack in advance
- [ ] **Battery Health Alerts:** Flag abnormal temperature spikes or rapid cell degradation
- [ ] **OCPI / Roaming Compatibility:** Standardize cross-network station discovery

### Phase 4: Decentralized Energy & V2G (Future)
- [ ] Bidirectional power flow (Battery-to-Grid) simulation for grid stabilization
- [ ] Virtual Power Plant (VPP) aggregation across multiple swap stations

---

## Quick Start (Local Setup)

Follow these steps to run the project on your machine:

```bash
# 1. Fork the repository on GitHub, then clone your fork
git clone https://github.com<your-username>/opengrid-swap-ev.git
cd opengrid-swap-ev

# 2. Set up environment variables
cp .env.example .env

# 3. Start the application (update this command based on your stack)
docker-compose up -d
```

---

## Contributing (For Students)

You don't need to be an EV or power-grid expert to contribute! Here is how you can jump in:

### 1. Pick a Task
* Look at the unchecked items in **Phase 2 & Phase 3** of the [Roadmap](#-roadmap).
* Go to the **Issues** tab and filter by labels:
  * `good first issue` — Best for your very first PR (docs, tests, small bug fixes, validation rules).
  * `help wanted` — Feature work, algorithms, API endpoints, or UI components.
  * `simulation` — Great if you enjoy Python/data modeling and want to simulate EV traffic or grid loads.

### 2. Claim the Issue
* Leave a short comment on the issue (e.g., *"Hi! I'd like to work on this"*) so two students don't accidentally work on the same task.

### 3. Submit a Pull Request (PR)
```bash
# Create a new branch for your task
git checkout -b feat/short-task-name

# Make your changes, write/run tests, and commit
git add .
git commit -m "feat: add short description of your change"

# Push to your fork and open a Pull Request on GitHub
git push origin feat/short-task-name
```

### Ideas for Student Contributions
* **Documentation:** Improve API examples, draw architecture diagrams, or write setup guides for Windows/Mac/Linux.
* **Testing:** Write test cases for edge cases (e.g., *What happens if a station has 0 charged batteries?*).
* **Simulation Scripts:** Write a script that simulates 50 EVs arriving at a station during rush hour.
* **Frontend/CLI:** Build a simple CLI tool or web dashboard to view station battery levels.

---

## License

Distributed under the MIT License. See `LICENSE` for more information.
