"""Geographic visualization helpers for Indian agricultural districts and states."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from src.visualization.charts import empty_chart_figure

# Verified approximate coordinates (lat, lon) for major agricultural districts and state centroids
DISTRICT_COORDS: dict[str, tuple[float, float]] = {
    "Ludhiana": (30.9010, 75.8573),
    "Amritsar": (31.6340, 74.8723),
    "Patiala": (30.3398, 76.3869),
    "Jalandhar": (31.3260, 75.5762),
    "Bathinda": (30.2110, 74.9455),
    "Sangrur": (30.2458, 75.8421),
    "Karnal": (29.6857, 76.9905),
    "Hisar": (29.1492, 75.7217),
    "Sirsa": (29.5349, 75.0289),
    "Meerut": (28.9845, 77.7064),
    "Agra": (27.1767, 78.0081),
    "Varanasi": (25.3176, 82.9739),
    "Lucknow": (26.8467, 80.9462),
    "Indore": (22.7196, 75.8577),
    "Ujjain": (23.1765, 75.7885),
    "Bhopal": (23.2599, 77.4126),
    "Nashik": (19.9975, 73.7898),
    "Pune": (18.5204, 73.8567),
    "Nagpur": (21.1458, 79.0882),
    "Jaipur": (26.9124, 75.7873),
    "Sri Ganganagar": (29.9038, 73.8772),
    "Kota": (25.2138, 75.8648),
    "Rajkot": (22.3039, 70.8022),
    "Anand": (22.5645, 72.9289),
    "Surat": (21.1702, 72.8311),
    "Bardhaman": (23.2324, 87.8615),
    "Hooghly": (22.9012, 88.3899),
    "Murshidabad": (24.1759, 88.2802),
    "Guntur": (16.3067, 80.4365),
    "Krishna": (16.5062, 80.6480),
    "East Godavari": (17.0005, 81.8040),
    "Belagavi": (15.8497, 74.4977),
    "Mysuru": (12.2958, 76.6394),
    "Thanjavur": (10.7870, 79.1378),
    "Coimbatore": (11.0168, 76.9558),
    "Patna": (25.5941, 85.1376),
    "Muzaffarpur": (26.1209, 85.3647),
}

STATE_CENTROIDS: dict[str, tuple[float, float]] = {
    "Punjab": (31.1471, 75.3412),
    "Haryana": (29.0588, 76.0856),
    "Uttar Pradesh": (26.8467, 80.9462),
    "Madhya Pradesh": (22.9734, 78.6569),
    "Maharashtra": (19.7515, 75.7139),
    "Rajasthan": (27.0238, 74.2179),
    "Gujarat": (22.2587, 71.1924),
    "West Bengal": (22.9868, 87.8550),
    "Andhra Pradesh": (15.9129, 79.7400),
    "Karnataka": (15.3173, 75.7139),
    "Tamil Nadu": (11.1271, 78.6569),
    "Bihar": (25.0961, 85.3131),
}


def attach_coordinates(df: pd.DataFrame) -> pd.DataFrame:
    """Attach latitude/longitude using district lookup with state centroid fallback."""
    if df.empty:
        return df.copy()
    out = df.copy()
    lats: list[float | None] = []
    lons: list[float | None] = []
    for row in out.to_dict(orient="records"):
        coord = DISTRICT_COORDS.get(str(row.get("district_name", "")))
        if coord is None:
            coord = STATE_CENTROIDS.get(str(row.get("state_name", "")))
        if coord is not None:
            lats.append(coord[0])
            lons.append(coord[1])
        else:
            lats.append(None)
            lons.append(None)
    out["lat"] = lats
    out["lon"] = lons
    return out.dropna(subset=["lat", "lon"]).reset_index(drop=True)


def plot_india_district_map(
    district_summary_df: pd.DataFrame,
    size_col: str = "total_production_tonnes",
    color_col: str = "weighted_yield_t_ha",
    title: str = "Geographic Distribution of Agricultural Production & Yield (India)",
) -> go.Figure:
    """Offline-safe India geo-scatter map displaying district production volume & yield intensity."""
    mapped = attach_coordinates(district_summary_df)
    if mapped.empty:
        return empty_chart_figure("No geocoded districts match the active filter selection.")

    fig = px.scatter_geo(
        mapped,
        lat="lat",
        lon="lon",
        size=size_col,
        color=color_col,
        hover_name="district_name",
        hover_data={
            "state_name": True,
            "total_production_tonnes": ":,.0f",
            "total_area_hectares": ":,.0f",
            "weighted_yield_t_ha": ":.2f",
            "lat": False,
            "lon": False,
        },
        color_continuous_scale="YlGn",
        size_max=28,
        title=title,
    )
    fig.update_geos(
        scope="asia",
        center={"lat": 22.5, "lon": 79.5},
        projection_scale=4.2,
        showcountries=True,
        countrycolor="#94A3B8",
        showland=True,
        landcolor="#F1F5F9",
        showocean=True,
        oceancolor="#E0F2FE",
        lataxis_range=[6, 37],
        lonaxis_range=[67, 98],
    )
    fig.update_layout(
        margin={"l": 10, "r": 10, "t": 55, "b": 15},
        height=470,
        coloraxis_colorbar={"title": "Yield (t/ha)"},
    )
    return fig
