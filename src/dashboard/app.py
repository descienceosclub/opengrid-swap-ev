"""
Issue #8: Interactive NH48 Corridor Replay & KPI Dashboard (Streamlit)

Visualizes the Chennai-Bengaluru (NH48) heavy-duty EV battery swap corridor,
station solar vs. grid power dispatch curves, battery pack inventory levels,
and uphill vs. downhill 40-ton truck energy consumption.
"""

from pathlib import Path
import folium
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from streamlit_folium import st_folium

DATA_DIR = Path("data")

st.set_page_config(
    page_title="OpenGrid-Swap | NH48 Heavy EV Optimizer",
    page_icon="🚛",
    layout="wide",
)


@st.cache_data
def load_corridor_nodes() -> pd.DataFrame:
    path = DATA_DIR / "nh48_nodes.csv"
    if path.exists():
        return pd.read_csv(path)
    return pd.DataFrame([
        {"id": "STN_01", "name": "Sriperumbudur Logistics Hub",  "lat": 12.9675, "lon": 79.9419, "is_swap_station": True,  "elevation_m": 38.0,  "cumulative_distance_km": 0.0},
        {"id": "WP_01",  "name": "Kanchipuram Bypass",          "lat": 12.8342, "lon": 79.7036, "is_swap_station": False, "elevation_m": 85.0,  "cumulative_distance_km": 34.43},
        {"id": "WP_02",  "name": "Ranipet Industrial Corridor", "lat": 12.9275, "lon": 79.3330, "is_swap_station": False, "elevation_m": 165.0, "cumulative_distance_km": 82.17},
        {"id": "STN_02", "name": "Vellore Freight Terminal",    "lat": 12.9165, "lon": 79.1325, "is_swap_station": True,  "elevation_m": 216.0, "cumulative_distance_km": 107.19},
        {"id": "WP_03",  "name": "Ambur / Vaniyambadi Stretch", "lat": 12.7904, "lon": 78.7167, "is_swap_station": False, "elevation_m": 363.0, "cumulative_distance_km": 161.49},
        {"id": "STN_03", "name": "Krishnagiri Highway Junction","lat": 12.5186, "lon": 78.2137, "is_swap_station": True,  "elevation_m": 631.0, "cumulative_distance_km": 233.24},
        {"id": "WP_04",  "name": "Shoolagiri Ghat Climb",       "lat": 12.6621, "lon": 78.0125, "is_swap_station": False, "elevation_m": 785.0, "cumulative_distance_km": 264.38},
        {"id": "STN_04", "name": "Hosur Industrial Hub",        "lat": 12.7409, "lon": 77.8253, "is_swap_station": True,  "elevation_m": 879.0, "cumulative_distance_km": 289.81},
        {"id": "STN_05", "name": "Electronic City Freight Yard","lat": 12.8452, "lon": 77.6602, "is_swap_station": True,  "elevation_m": 910.0, "cumulative_distance_km": 314.29},
    ])


@st.cache_data
def load_schedule_data() -> pd.DataFrame:
    path = DATA_DIR / "stn03_optimized_schedule.csv"
    if path.exists():
        return pd.read_csv(path)
    hours = list(range(24))
    solar_avail = [0, 0, 0, 0, 0, 0, 60, 290, 610, 950, 1240, 1430, 1510, 1450, 1260, 960, 620, 280, 40, 0, 0, 0, 0, 0]
    solar_used = [0, 0, 0, 0, 0, 0, 0, 0, 600, 900, 1200, 1200, 1200, 1200, 1200, 900, 600, 0, 0, 0, 0, 0, 0, 0]
    grid_used = [300, 300, 300, 600, 600, 900, 300, 300, 0, 0, 0, 0, 0, 0, 0, 0, 0, 300, 0, 0, 0, 300, 300, 300]
    swaps = [1, 1, 1, 2, 2, 3, 2, 2, 1, 1, 1, 1, 1, 1, 1, 1, 2, 2, 3, 3, 2, 2, 1, 1]
    ready = [10, 10, 10, 9, 9, 8, 9, 8, 8, 9, 11, 14, 14, 14, 14, 14, 13, 12, 10, 7, 5, 4, 4, 10]
    return pd.DataFrame({
        "hour": hours,
        "truck_swaps": swaps,
        "ready_packs_end": ready,
        "solar_avail_kw": solar_avail,
        "solar_used_kw": solar_used,
        "grid_import_kw": grid_used,
    })


@st.cache_data
def load_energy_data() -> pd.DataFrame:
    path = DATA_DIR / "nh48_segment_energy.csv"
    if path.exists():
        return pd.read_csv(path)
    return pd.DataFrame([
        {"direction": "Chennai -> Bengaluru (Uphill)",   "to_id": "STN_02", "distance_km": 107.2, "energy_kwh": 198.4},
        {"direction": "Chennai -> Bengaluru (Uphill)",   "to_id": "STN_03", "distance_km": 126.1, "energy_kwh": 261.2},
        {"direction": "Chennai -> Bengaluru (Uphill)",   "to_id": "STN_05", "distance_km": 81.0,  "energy_kwh": 176.5},
        {"direction": "Bengaluru -> Chennai (Downhill)", "to_id": "STN_03", "distance_km": 81.0,  "energy_kwh": 94.2},
        {"direction": "Bengaluru -> Chennai (Downhill)", "to_id": "STN_02", "distance_km": 126.1, "energy_kwh": 152.8},
        {"direction": "Bengaluru -> Chennai (Downhill)", "to_id": "STN_01", "distance_km": 107.2, "energy_kwh": 139.0},
    ])


def render_corridor_map(nodes_df: pd.DataFrame) -> folium.Map:
    """Create a Folium map showing the NH48 route and battery-swap hubs."""
    center_lat = nodes_df["lat"].mean()
    center_lon = nodes_df["lon"].mean()
    fmap = folium.Map(location=[center_lat, center_lon], zoom_start=8, tiles="CartoDB positron")

    route_coords = list(zip(nodes_df["lat"], nodes_df["lon"]))
    folium.PolyLine(route_coords, color="#0066cc", weight=4, opacity=0.8, tooltip="NH48 Freight Corridor").add_to(fmap)

    for _, row in nodes_df.iterrows():
        is_stn = bool(row["is_swap_station"])
        folium.CircleMarker(
            location=[row["lat"], row["lon"]],
            radius=9 if is_stn else 5,
            color="#16a34a" if is_stn else "#64748b",
            fill=True,
            fill_color="#22c55e" if is_stn else "#94a3b8",
            fill_opacity=0.9,
            popup=(
                f"<b>{row['name']}</b> ({row['id']})<br>"
                f"Distance: {row['cumulative_distance_km']} km<br>"
                f"Elevation: {row['elevation_m']} m<br>"
                f"Type: {'⚡ Swap Station' if is_stn else 'Waypoint'}"
            ),
            tooltip=f"{'⚡ ' if is_stn else ''}{row['name']} ({row['elevation_m']}m)",
        ).add_to(fmap)

    return fmap


def main():
    st.title("🚛⚡ OpenGrid-Swap: NH48 Heavy-Duty EV & Solar Optimizer")
    st.caption("Descience Opensource Club (DOS Club) • Chennai–Bengaluru Freight Corridor Simulation")

    nodes_df = load_corridor_nodes()
    sched_df = load_schedule_data()
    energy_df = load_energy_data()

    # Sidebar controls
    st.sidebar.header("Simulation Controls")
    selected_hour = st.sidebar.slider("Replay Hour of Day (00:00 – 23:00)", min_value=0, max_value=23, value=12)
    diesel_price_inr = st.sidebar.number_input("Diesel Price (₹/Liter)", min_value=70.0, max_value=120.0, value=92.5, step=0.5)

    # Top KPI Row
    total_swaps = int(sched_df["truck_swaps"].sum())
    diesel_saved_liters = round(total_swaps * 314.0 / 3.2)  # ~3.2 km/L for 40-ton diesel rig
    total_energy = sched_df["solar_used_kw"].sum() + sched_df["grid_import_kw"].sum()
    solar_share = round((sched_df["solar_used_kw"].sum() / total_energy) * 100, 1) if total_energy > 0 else 0.0
    hour_row = sched_df.loc[sched_df["hour"] == selected_hour].iloc[0]

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Corridor Length & Climb", "314.3 km", "+872 m Net Elevation")
    col2.metric(f"Ready Packs @ {selected_hour:02d}:00", f"{int(hour_row['ready_packs_end'])} Packs", f"{int(hour_row['truck_swaps'])} Swaps This Hr")
    col3.metric("Direct Solar Charging Share", f"{solar_share}%", "MILP Optimized")
    col4.metric("Daily Diesel Displaced (STN_03)", f"{diesel_saved_liters:,} L", f"₹{round(diesel_saved_liters * diesel_price_inr):,} Saved")

    st.divider()

    # Row 2: Corridor Map + Elevation Profile
    left_col, right_col = st.columns([1.15, 1])

    with left_col:
        st.subheader("🗺️ NH48 Swap Station Topology")
        corridor_map = render_corridor_map(nodes_df)
        st_folium(corridor_map, width=None, height=380, returned_objects=[])

    with right_col:
        st.subheader("⛰️ Corridor Elevation & Ghat Climb Profile")
        fig_elev = px.area(
            nodes_df,
            x="cumulative_distance_km",
            y="elevation_m",
            markers=True,
            text="id",
            labels={"cumulative_distance_km": "Distance from Chennai (km)", "elevation_m": "Elevation (m)"},
            color_discrete_sequence=["#0ea5e9"],
        )
        fig_elev.update_traces(textposition="top center")
        fig_elev.update_layout(height=380, margin=dict(l=20, r=20, t=20, b=20))
        st.plotly_chart(fig_elev, use_container_width=True)

    # Row 3: MILP Solar vs Grid Dispatch + Truck Direction Energy
    chart_left, chart_right = st.columns([1.25, 1])

    with chart_left:
        st.subheader("☀️ 24-Hour Smart Charging Dispatch (Solar vs. Grid Import)")
        fig_power = go.Figure()
        fig_power.add_trace(go.Bar(x=sched_df["hour"], y=sched_df["solar_used_kw"], name="Solar PV Charging (kW)", marker_color="#22c55e"))
        fig_power.add_trace(go.Bar(x=sched_df["hour"], y=sched_df["grid_import_kw"], name="Grid Import (kW)", marker_color="#f59e0b"))
        fig_power.add_trace(go.Scatter(x=sched_df["hour"], y=sched_df["solar_avail_kw"], name="Available Solar Curve (kW)", line=dict(color="#15803d", dash="dash")))
        fig_power.add_vline(x=selected_hour, line_width=2, line_dash="dot", line_color="#ef4444")
        fig_power.update_layout(
            barmode="stack",
            xaxis_title="Hour of Day (IST)",
            yaxis_title="Power (kW)",
            height=360,
            margin=dict(l=20, r=20, t=20, b=20),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        )
        st.plotly_chart(fig_power, use_container_width=True)

    with chart_right:
        st.subheader("🔋 40-Ton Truck Energy: Uphill vs. Downhill")
        dir_summary = energy_df.groupby("direction", as_index=False)["energy_kwh"].sum()
        fig_dir = px.bar(
            dir_summary,
            x="direction",
            y="energy_kwh",
            color="direction",
            text_auto=".1f",
            labels={"direction": "Freight Direction", "energy_kwh": "Total Trip Energy (kWh)"},
            color_discrete_sequence=["#ef4444", "#10b981"],
        )
        fig_dir.update_layout(showlegend=False, height=360, margin=dict(l=20, r=20, t=20, b=20))
        st.plotly_chart(fig_dir, use_container_width=True)


if __name__ == "__main__":
    main()
