import streamlit as st
import pandas as pd
import duckdb
import plotly.express as px
import plotly.graph_objects as go

from pathlib import Path


st.set_page_config(
    page_title="Zippto | Night Owl Analytics",
    page_icon="🌙",
    layout="wide",
    initial_sidebar_state="expanded"
)

BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "data"

DATA_FILE = DATA_DIR / "dashboard_metrics.parquet"


@st.cache_data
def load_data(file_path, file_version):

    with duckdb.connect() as con:

        return con.read_parquet(
            str(file_path)
        ).df()


df = load_data(
    DATA_FILE,
    DATA_FILE.stat().st_mtime_ns
)

st.title("Zippto | Night Owl Analytics")

st.caption(
    "Post-launch delivery performance | "
    "28 September to 22 November 2026 | IST"
)

st.sidebar.header("Dashboard Filters")


cities = sorted(df["city"].unique())

hour_bands = sorted(df["hour_band"].unique())

weeks = sorted(df["launch_week"].unique())

groups = sorted(df["experiment_group"].unique())

selected_cities = st.sidebar.multiselect(
    "City",
    options=cities,
    default=cities
)

selected_bands = st.sidebar.multiselect(
    "Hour Band",
    options=hour_bands,
    default=hour_bands
)

selected_weeks = st.sidebar.multiselect(
    "Launch Week",
    options=weeks,
    default=weeks,
    format_func=lambda week: f"Week {int(week)}"
)

selected_groups = st.sidebar.multiselect(
    "Experiment Group",
    options=groups,
    default=groups
)

filtered = df[
    df["city"].isin(selected_cities)

    & df["hour_band"].isin(selected_bands)

    & df["launch_week"].isin(selected_weeks)

    & df["experiment_group"].isin(selected_groups)
].copy()

if filtered.empty:

    st.warning(
        "No matching orders. Please adjust your filters."
    )

    st.stop()

total_orders = int(
    filtered["orders"].sum()
)

total_gmv = filtered["gross_gmv"].sum()

aov = (
    total_gmv / total_orders
    if total_orders > 0
    else 0
)

total_contribution = (
    filtered["contribution_margin"].sum()
)

margin_per_order = (
    total_contribution / total_orders
    if total_orders > 0
    else 0
)

customer_order_counts = (
    filtered.groupby("customer_key")["orders"].sum()
)

unique_customers = len(customer_order_counts)

repeat_customers = (
    customer_order_counts >= 2
).sum()

repeat_rate = (
    100 * repeat_customers / unique_customers
    if unique_customers > 0
    else 0
)

on_time_orders = filtered["on_time_orders"].sum()

on_time_rate = (
    100 * on_time_orders / total_orders
    if total_orders > 0
    else 0
)

def summarize(data, group_cols):

    summary = (
        data.groupby(
            group_cols,
            as_index=False,
            observed=True
        )
        .agg(
            orders=("orders", "sum"),
            gross_gmv=("gross_gmv", "sum"),
            on_time_orders=("on_time_orders", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            night_store_cost=("night_store_cost", "sum"),
            contribution_margin=(
                "contribution_margin", "sum"
            )
        )
    )

    summary["aov"] = (
        summary["gross_gmv"] / summary["orders"]
    )

    summary["margin_per_order"] = (
        summary["contribution_margin"]
        / summary["orders"]
    )

    summary["on_time_pct"] = (
        100 * summary["on_time_orders"]
        / summary["orders"]
    )

    customer_counts = (
        data.groupby(
            group_cols + ["customer_key"],
            as_index=False,
            observed=True
        )["orders"].sum()
    )

    repeat = (
        customer_counts.groupby(
            group_cols,
            as_index=False,
            observed=True
        )
        .agg(
            customers=("customer_key", "size"),
            repeat_customers=(
                "orders",
                lambda x: (x >= 2).sum()
            )
        )
    )

    repeat["repeat_rate"] = (
        100 * repeat["repeat_customers"]
        / repeat["customers"]
    )

    return summary.merge(
        repeat,
        on=group_cols,
        validate="one_to_one"
    )

def format_inr(value):

    if abs(value) >= 10_000_000:
        return f"₹{value / 10_000_000:,.2f} Cr"

    elif abs(value) >= 100_000:
        return f"₹{value / 100_000:,.2f} L"

    else:
        return f"₹{value:,.2f}"

col1, col2, col3 = st.columns(3)

col1.metric(
    "Delivered Orders",
    f"{total_orders:,}"
)

col2.metric(
    "Gross GMV",
    format_inr(total_gmv)
)

col3.metric(
    "Average Order Value",
    f"₹{aov:,.2f}"
)
col4, col5, col6 = st.columns(3)

col4.metric(
    "Contribution Margin / Order",
    f"₹{margin_per_order:,.2f}"
)

col5.metric(
    "Repeat Customer Rate",
    f"{repeat_rate:.2f}%"
)

col6.metric(
    "On-Time Delivery",
    f"{on_time_rate:.2f}%"
)

st.caption(
    "Repeat rate is measured within the selected filters. "
    "Contribution margin includes allocated night store costs "
    "and follows the delivered-order cost-sheet methodology."
)

st.divider()

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "Demand & Operations",
    "Profitability",
    "Store Drill-down",
    "Experiment",
    "Forecast"
])

BAND_COLORS = {
    "Day": "#E5A844",
    "Night": "#395A9B"
}

with tab1:

    st.subheader("Weekly Demand Trends")

    weekly = summarize(
        filtered,
        ["launch_week", "hour_band"]
    ).sort_values("launch_week")

    fig = px.line(
        weekly,
        x="launch_week",
        y="orders",
        color="hour_band",
        markers=True,
        color_discrete_map=BAND_COLORS,
        labels={
            "launch_week": "Week Since Launch",
            "orders": "Delivered Orders",
            "hour_band": "Hour Band"
        }
    )

    fig.update_xaxes(dtick=1)

    st.plotly_chart(fig)

    city_metrics = summarize(
        filtered,
        ["city", "hour_band"]
    )

    left, right = st.columns(2)

    with left:

        st.subheader("Order Volume by City")

        fig = px.bar(
            city_metrics,
            x="city",
            y="orders",
            color="hour_band",
            barmode="group",
            color_discrete_map=BAND_COLORS
        )

        st.plotly_chart(fig)

    with right:

        st.subheader("On-Time Delivery by City")

        fig = px.bar(
            city_metrics,
            x="city",
            y="on_time_pct",
            color="hour_band",
            barmode="group",
            color_discrete_map=BAND_COLORS
        )

        fig.update_yaxes(
            range=[0, 100],
            ticksuffix="%"
        )

        st.plotly_chart(fig)

with tab2:

    st.subheader("Contribution Margin by City")

    profitability = summarize(
        filtered,
        ["city", "hour_band"]
    )

    fig = px.bar(
        profitability,
        x="city",
        y="margin_per_order",
        color="hour_band",
        barmode="group",
        text_auto=".2f",
        color_discrete_map=BAND_COLORS,
        labels={
            "margin_per_order":
                "Contribution Margin per Order (INR)",
            "city": "City",
            "hour_band": "Hour Band"
        }
    )

    fig.add_hline(
        y=0,
        line_dash="dash",
        line_color="red"
    )

    st.plotly_chart(fig)

    st.subheader("Financial Summary")

    display_columns = [
        "city",
        "hour_band",
        "orders",
        "gross_gmv",
        "net_revenue",
        "rider_cost",
        "packaging_cost",
        "night_store_cost",
        "contribution_margin",
        "margin_per_order"
    ]

    st.dataframe(
        profitability[display_columns].round(2),
        hide_index=True
    )

    st.subheader("Contribution Margin Build-up")

    revenue = filtered["net_revenue"].sum()

    rider = filtered["rider_cost"].sum()

    packaging = filtered["packaging_cost"].sum()

    store_cost = filtered["night_store_cost"].sum()

    waterfall = go.Figure(
        go.Waterfall(
            x=[
                "Net Revenue",
                "Rider Cost",
                "Packaging",
                "Store Cost",
                "Contribution"
            ],

            measure=[
                "absolute",
                "relative",
                "relative",
                "relative",
                "total"
            ],

            y=[
                revenue,
                -rider,
                -packaging,
                -store_cost,
                0
            ],

            increasing={
                "marker": {"color": "#16A34A"}
            },

            decreasing={
                "marker": {"color": "#DC2626"}
            }
        )
    )

    st.plotly_chart(waterfall)
       
with tab3:

    st.subheader("Store Performance Drill-down")

    drill_city = st.selectbox(
        "Select a city",
        options=sorted(filtered["city"].unique())
    )

    city_data = filtered[
        filtered["city"] == drill_city
    ]

    store_metrics = summarize(
        city_data,
        ["store_id"]
    )

    store_metrics["margin_status"] = (
    store_metrics["margin_per_order"]
    .apply(
        lambda x: "Positive Margin" if x > 0
        else "Negative Margin" if x < 0
        else "Break-even"
    )
     )
    
    fig = px.bar(
    store_metrics,
    x="store_id",
    y="margin_per_order",
    color="margin_status",
    color_discrete_map={
        "Positive Margin": "#16A34A",
        "Negative Margin": "#DC2626",
        "Break-even": "#94A3B8"
    },
    text_auto=".2f",
    labels={
        "store_id": "Store",
        "margin_per_order": "Margin per Order (INR)",
        "margin_status": "Profitability"
    }
     )
    
    fig.add_hline(y=0, line_dash="dash")
    
    st.plotly_chart(fig)

    st.dataframe(
        store_metrics[[
            "store_id",
            "orders",
            "gross_gmv",
            "aov",
            "margin_per_order",
            "repeat_rate",
            "on_time_pct"
        ]].round(2),
        hide_index=True
    )

    selected_store = st.selectbox(
        "Inspect an individual store",
        options=sorted(
            city_data["store_id"].unique()
        )
    )

    store_data = city_data[
        city_data["store_id"] == selected_store
    ]

    store_weekly = summarize(
        store_data,
        ["launch_week", "hour_band"]
    ).sort_values("launch_week")

    fig = px.line(
        store_weekly,
        x="launch_week",
        y="margin_per_order",
        color="hour_band",
        markers=True,
        color_discrete_map=BAND_COLORS,
        title=f"Weekly Margin — {selected_store}"
    )

    fig.update_xaxes(dtick=1)

    st.plotly_chart(fig)

with tab4:

    st.subheader("Experiment Group Performance")

    experiment_summary = summarize(
        filtered,
        ["experiment_group"]
    )

    left, right = st.columns(2)

    with left:

        fig = px.bar(
            experiment_summary,
            x="experiment_group",
            y="orders",
            color="experiment_group",
            title="Delivered Orders by Group"
        )

        st.plotly_chart(fig)

    with right:

        fig = px.bar(
            experiment_summary,
            x="experiment_group",
            y="margin_per_order",
            color="experiment_group",
            title="Contribution Margin per Order",
            text_auto=".2f"
        )

        st.plotly_chart(fig)

    st.dataframe(
        experiment_summary[[
            "experiment_group",
            "orders",
            "aov",
            "margin_per_order",
            "repeat_rate",
            "on_time_pct"
        ]].round(2),
        hide_index=True
    )

    st.caption(
        "These charts show performance within the selected "
        "filters. Causal experiment results use all assigned "
        "users, including users who placed no orders."
    )
    
    st.divider()

    st.subheader(
        "Full Experiment Readout — All Assigned Users"
    )

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Night Frequency Lift",
        "+14.85%"
    )

    c2.metric(
        "Variable Margin Effect / User",
        "-₹12.48"
    )

    c3.metric(
        "Week 8 Frequency Lift",
        "-0.03%"
    )

    st.caption(
        "These experiment-wide estimates remain fixed and "
        "are not recalculated by the sidebar filters."
    )

with tab5:

    st.subheader("Night Demand Forecast")

    forecast_data = pd.read_csv(
        DATA_DIR / "night_demand_forecast.csv",
        parse_dates=["order_date"]
    )

    actual_weekly = (
        df[df["hour_band"] == "Night"]
        .groupby(
            "week_start",
            as_index=False
        )["orders"].sum()
    )

    actual_weekly["week_start"] = pd.to_datetime(
        actual_weekly["week_start"]
    )

    actual_weekly["series"] = "Actual"

    forecast_weekly = (
        forecast_data
        .groupby("forecast_week")
        .agg(
            week_start=("order_date", "min"),
            orders=("forecast_orders", "sum")
        )
        .reset_index()
    )

    forecast_weekly["series"] = "Forecast"

    combined = pd.concat(
        [
            actual_weekly[[
                "week_start", "orders", "series"
            ]],

            forecast_weekly[[
                "week_start", "orders", "series"
            ]]
        ],
        ignore_index=True
    )

    fig = px.line(
        combined,
        x="week_start",
        y="orders",
        color="series",
        markers=True,
        title="Historical and Predicted Night Demand",
        color_discrete_map={
            "Actual": "#395A9B",
            "Forecast": "#16A34A"
        }
    )

    st.plotly_chart(fig)

    st.metric(
        "Total Forecast Night Orders",
        f"{forecast_data['forecast_orders'].sum():,.0f}"
    )

    st.dataframe(
        forecast_weekly[[
            "week_start",
            "orders"
        ]].round(0),
        hide_index=True
    )

    st.caption(
        "Seasonal naive model. Historical 28-day WAPE: "
        "4.09%. This is a company-wide forecast and does not "
        "change with the sidebar filters."
    )
