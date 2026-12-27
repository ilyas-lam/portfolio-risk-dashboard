"""Altair charts. Amber for the portfolio, cyan for VaR, red for breaches."""
from __future__ import annotations

import altair as alt
import pandas as pd

AMBER, CYAN, RED = "#cf8d00", "#1fa3c7", "#ea4560"
GREY, GRID, INK, MUTED, PANEL = "#69727f", "#1c2129", "#d5d9df", "#98a1ad", "#0d1014"
MONO = "Source Code Pro, Menlo, Consolas, monospace"
PERCENT = ".1%"


def _style(chart: alt.Chart, height: int = 280):
    return (
        chart.properties(height=height, background="transparent", padding={"left": 4, "right": 12, "top": 6, "bottom": 4})
        .configure(font=MONO)
        .configure_view(strokeWidth=0)
        .configure_axis(gridColor=GRID, domainColor="#333b46", tickColor="#333b46", labelColor=MUTED,
                        titleColor=MUTED, titleFontWeight="normal", labelFontSize=12, titleFontSize=12)
        .configure_legend(labelColor=INK, title=None, orient="top", labelFontSize=12)
    )


def _dates(series: pd.Series, name: str) -> pd.DataFrame:
    return series.rename(name).rename_axis("Date").reset_index()


def growth(returns: pd.Series, amount: float) -> alt.Chart:
    data = _dates((1 + returns).cumprod() * amount, "Value")
    return _style(alt.Chart(data).mark_line(color=AMBER, strokeWidth=1.5).encode(
        x=alt.X("Date:T", title=None, axis=alt.Axis(grid=False)),
        y=alt.Y("Value:Q", title="Value (USD, log scale)", scale=alt.Scale(type="log", nice=False),
                axis=alt.Axis(format="~s", tickCount=6)),
        tooltip=[alt.Tooltip("Date:T"), alt.Tooltip("Value:Q", format=",.0f")],
    ))


def drawdown(series: pd.Series) -> alt.Chart:
    data = _dates(series, "Drawdown")
    return _style(alt.Chart(data).mark_area(color=AMBER, opacity=0.25, line={"color": AMBER, "strokeWidth": 1.5}).encode(
        x=alt.X("Date:T", title=None, axis=alt.Axis(grid=False)),
        y=alt.Y("Drawdown:Q", title="Below previous peak", axis=alt.Axis(format=".0%")),
        tooltip=[alt.Tooltip("Date:T"), alt.Tooltip("Drawdown:Q", format=PERCENT)],
    ), 220)


def distribution(returns: pd.Series, var: float) -> alt.Chart:
    limit = 0.08
    data = pd.DataFrame({"Return": returns.clip(-limit, limit)})
    data["Day"] = (returns < -var).map({True: "Beyond VaR", False: "Normal day"}).to_numpy()
    bars = alt.Chart(data).mark_bar(binSpacing=1).encode(
        x=alt.X("Return:Q", bin=alt.Bin(step=0.0025, extent=[-limit, limit]), title="Daily return (days beyond 8% are in the end bars)",
                axis=alt.Axis(format=".0%", grid=False, values=[-0.08, -0.06, -0.04, -0.02, 0, 0.02, 0.04, 0.06, 0.08])),
        y=alt.Y("count():Q", title="Days"),
        color=alt.Color("Day:N", scale=alt.Scale(domain=["Normal day", "Beyond VaR"], range=[AMBER, RED])),
        tooltip=[alt.Tooltip("count():Q", title="Days"), alt.Tooltip("Day:N")],
    )
    return _style(bars)


def correlation(matrix: pd.DataFrame) -> alt.Chart:
    data = matrix.rename_axis("A").reset_index().melt("A", var_name="B", value_name="Correlation")
    order = list(matrix.columns)
    base = alt.Chart(data).encode(
        x=alt.X("B:N", sort=order, title=None, axis=alt.Axis(labelAngle=0, orient="top")),
        y=alt.Y("A:N", sort=order, title=None),
        tooltip=["A:N", "B:N", alt.Tooltip("Correlation:Q", format=".2f")],
    )
    cells = base.mark_rect(stroke=PANEL, strokeWidth=2).encode(
        color=alt.Color("Correlation:Q", legend=None,
                        scale=alt.Scale(domain=[-1, 0, 1], range=["#ea4560", "#171c23", "#1fa3c7"], interpolate="rgb")))
    text = base.mark_text(fontSize=12).encode(
        text=alt.Text("Correlation:Q", format=".2f"),
        color=alt.condition("abs(datum.Correlation) > 0.7", alt.value("#07090c"), alt.value(INK)))
    return _style(cells + text, 34 * len(order) + 30)


def weight_and_risk(table: pd.DataFrame) -> alt.Chart:
    data = table.rename_axis("Stock").reset_index().melt("Stock", var_name="Measure", value_name="Share")
    return _style(alt.Chart(data).mark_bar(cornerRadiusEnd=0).encode(
        y=alt.Y("Stock:N", sort=list(table.index), title=None),
        yOffset=alt.YOffset("Measure:N", sort=["Weight", "Share of risk"]),
        x=alt.X("Share:Q", title=None, axis=alt.Axis(format=".0%")),
        color=alt.Color("Measure:N", scale=alt.Scale(domain=["Weight", "Share of risk"], range=[GREY, AMBER])),
        tooltip=["Stock:N", "Measure:N", alt.Tooltip("Share:Q", format=PERCENT)],
    ).properties(), 34 * len(table) + 40)


def stress_path(path: pd.Series, index_path: pd.Series) -> alt.Chart:
    data = pd.DataFrame({"Your portfolio": path - 1, "S&P 500": index_path - 1}).rename_axis("Date").reset_index()
    data = data.melt("Date", var_name="Line", value_name="Change")
    return _style(alt.Chart(data).mark_line(strokeWidth=2).encode(
        x=alt.X("Date:T", title=None, axis=alt.Axis(grid=False, format="%b %Y", tickCount=5, labelOverlap=True)),
        y=alt.Y("Change:Q", title="Change since the start", axis=alt.Axis(format=".0%")),
        color=alt.Color("Line:N", scale=alt.Scale(domain=["Your portfolio", "S&P 500"], range=[AMBER, GREY])),
        tooltip=["Date:T", "Line:N", alt.Tooltip("Change:Q", format=PERCENT)],
    ))


def stress_by_stock(contributions: pd.Series) -> alt.Chart:
    data = contributions.sort_values().rename("Contribution").rename_axis("Stock").reset_index()
    return _style(alt.Chart(data).mark_bar(color=AMBER, cornerRadiusEnd=0).encode(
        y=alt.Y("Stock:N", sort=list(data["Stock"]), title=None),
        x=alt.X("Contribution:Q", title="Contribution to the portfolio's result", axis=alt.Axis(format=".0%")),
        tooltip=["Stock:N", alt.Tooltip("Contribution:Q", format=PERCENT)],
    ), 28 * len(data) + 40)


def backtest(table: pd.DataFrame) -> alt.Chart:
    data = table.assign(Limit=-table["VaR"]).rename_axis("Date").reset_index()
    colours = alt.Scale(domain=["Daily return", "VaR limit", "Breach"], range=[GREY, CYAN, RED])
    x = alt.X("Date:T", title=None, axis=alt.Axis(grid=False))
    axis = alt.Axis(format=".0%")
    returns = alt.Chart(data).transform_calculate(Key="'Daily return'").mark_line(strokeWidth=0.7).encode(
        x=x, y=alt.Y("Return:Q", title="Daily return", axis=axis), color=alt.Color("Key:N", scale=colours))
    limit = alt.Chart(data).transform_calculate(Key="'VaR limit'").mark_line(strokeWidth=2).encode(
        x=x, y="Limit:Q", color=alt.Color("Key:N", scale=colours))
    hits = alt.Chart(data[data["Breach"]]).transform_calculate(Key="'Breach'").mark_circle(size=45, opacity=1).encode(
        x=x, y="Return:Q", color=alt.Color("Key:N", scale=colours),
        tooltip=["Date:T", alt.Tooltip("Return:Q", format=".2%"), alt.Tooltip("VaR:Q", format=".2%")])
    return _style(returns + limit + hits, 340)


def breaches_by_year(table: pd.DataFrame, rate: float) -> alt.Chart:
    data = table.assign(Expected=table["Days"] * rate).reset_index()
    base = alt.Chart(data).encode(x=alt.X("Year:O", title=None, axis=alt.Axis(labelAngle=0, labelOverlap=True)))
    bars = base.transform_calculate(Key="'Breaches'").mark_bar(cornerRadiusEnd=0).encode(
        y=alt.Y("Breaches:Q", title="Breaches", axis=alt.Axis(tickMinStep=1, format="d")),
        color=alt.Color("Key:N", scale=alt.Scale(domain=["Breaches", "Expected"], range=[RED, INK])),
        tooltip=["Year:O", "Breaches:Q", alt.Tooltip("Expected:Q", format=".1f")])
    ticks = base.transform_calculate(Key="'Expected'").mark_tick(thickness=2, width=18).encode(
        y="Expected:Q", color="Key:N")
    return _style(bars + ticks, 240)
