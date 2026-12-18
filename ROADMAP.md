# ⚡ opengrid-swap-ev

An open-source, grid-aware platform for EV battery swapping orchestration, station load balancing, and interoperable telemetry.

## 📖 Overview

`opengrid-swap-ev` connects EV battery swapping stations with local power grids to optimize charging schedules, reduce peak demand charges, and standardize battery-to-station communication.

### Key Features
* **Smart Charging Orchestration:** Schedules depleted pack recharging during off-peak or high-renewable grid windows.
* **Station Inventory & Queue Management:** Tracks State of Charge (SoC), State of Health (SoH), and bay availability in real time.
* **Open Telemetry Protocol:** Standardized API schemas for Battery Management Systems (BMS), swap cabinets, and grid operators.
* **Grid Demand Response:** Dynamically throttles or discharges stored battery capacity to stabilize local microgrids (V2G / B2G).

---

## 🗺️ Roadmap

### Phase 1: Core Architecture & Telemetry (Completed)
- [x] Define open data models for Battery Packs, Swap Stations, and Vehicles
- [x] Build REST/MQTT telemetry ingestion service for real-time BMS metrics (SoC, SoH, temperature)
- [x] Basic station inventory tracker and swap transaction ledger
- [x] Dockerized local development environment

### Phase 2: Smart Charging & Grid Integration (In Progress)
- [x] Time-of-Use (ToU) tariff engine for cost-optimized pack charging
- [ ] Real-time grid carbon intensity & renewable generation API integration
- [ ] Dynamic load-balancing algorithm across multi-bay swap cabinets
- [ ] Automated reserve buffer calculation to prevent swap stockouts during peak hours

### Phase 3: Interoperability & Fleet APIs (Planned)
- [ ] Standardized authentication & handshake protocol for cross-network battery swapping
- [ ] Fleet operator dashboard for route-aware swap station reservations
- [ ] Predictive maintenance & cell degradation alerts using historical cycle data
- [ ] Webhook & OCPI-compatible roaming extensions

### Phase 4: Decentralized Energy & V2G (Future)
- [ ] Bidirectional power flow (Battery-to-Grid) support for frequency regulation
- [ ] Automated Virtual Power Plant (VPP) aggregation across distributed swap stations
- [ ] Open hardware reference designs for modular swap cabinet controllers

---

## 🚀 Quick Start

```bash
# Clone the repository
git clone https://github.com
cd opengrid-swap-ev

# Copy environment variables
cp .env.example .env

# Start services
docker-compose up -d
```

## 🤝 Contributing

Contributions are welcome! Please check the [Roadmap](#-roadmap) above or open an issue to discuss new features, protocol proposals, or bug fixes before submitting a pull request.

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📄 License

Distributed under the MIT License. See `LICENSE` for more information.
