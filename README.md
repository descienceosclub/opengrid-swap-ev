# opengrid-swap-ev
Open-source simulation &amp; AI optimization engine for heavy-duty EV battery swapping and solar microgrid load balancing along the NH48 freight corridor.

```text
opengrid-swap-ev/
├── data/                   # NH48 road graphs, elevation & solar profiles
├── src/
│   ├── geospatial/         # Issue #1 & #2: OSMnx graphs & solar profiles
│   ├── simulation/         # Issue #3, #4, #5: SimPy truck & station mechanics
│   ├── optimization/       # Issue #6 & #7: OR-Tools MILP & RL routing
│   └── dashboard/          # Issue #8: Streamlit & Folium visualizer
├── docs/                   # Architecture diagrams & benchmark reports
├── ROADMAP.md              # Full issue roadmap
├── CONTRIBUTING.md         # Rules for branching, PRs, and issue claims
├── requirements.txt        # Core Python dependencies
└── README.md               # Project overview & quickstart
```

