"""Portfolio Risk and Stress Test Dashboard. Run with: streamlit run app.py"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from risk import charts
from risk.data import INDEX, PRESETS, SCENARIOS, STOCKS, load_prices
from risk.measures import (
    backtest_var, breaches_by_year, daily_returns, drawdown, expected_shortfall, historical_var, normal_var,
    normalise, portfolio_returns, risk_contribution, stress_test, var_backtest_summary, volatility, worst_breach,
)

MIN_STOCKS = 5
PERIODS = {"Full history": None, "Last 5 years of data": 5 * 252, "Last year of data": 252}

st.set_page_config(page_title="Portfolio Risk Dashboard", page_icon="📉", layout="wide")


@st.cache_data
def get_prices() -> pd.DataFrame:
    return load_prices()


def usd(value: float) -> str:
    return f"-${abs(value):,.0f}" if value < 0 else f"${value:,.0f}"


def show(chart) -> None:
    st.altair_chart(chart, width="stretch")


prices = get_prices()
first, last = prices.index[0], prices.index[-1]

# --- Sidebar: the portfolio -------------------------------------------------

with st.sidebar:
    st.header("Your portfolio")
    amount = st.number_input("Amount invested (USD)", 1_000, 1_000_000_000, 100_000, step=10_000)
    preset = st.selectbox("Start from", list(PRESETS))
    st.caption(f"Edit any weight (%). Use 0 to leave a stock out, and keep at least {MIN_STOCKS}.")
    edited = st.data_editor(
        pd.DataFrame({"Stock": [f"{name} ({t})" if name != t else name for t, name in STOCKS.items()],
                      "Weight": [float(PRESETS[preset].get(t, 0)) for t in STOCKS]}, index=list(STOCKS)),
        key=f"weights_{preset}", hide_index=True, width="stretch", height=388,
        column_config={"Stock": st.column_config.TextColumn(disabled=True, width=150),
                       "Weight": st.column_config.NumberColumn("%", width=60, min_value=0.0, max_value=100.0, step=1.0)},
    )
    raw = edited["Weight"].fillna(0.0)
    if (raw > 0).sum() < MIN_STOCKS:
        st.error(f"Give at least {MIN_STOCKS} stocks a weight.")
        st.stop()
    weights = normalise(raw.to_dict())
    if abs(raw.sum() - 100) > 0.01:
        st.info(f"Your weights add up to {raw.sum():.0f}%, so they are scaled to 100%.")
    confidence = st.radio("Confidence level", [0.95, 0.99], index=1, format_func=lambda c: f"{c:.0%}", horizontal=True)

all_returns = daily_returns(prices)
portfolio = portfolio_returns(all_returns, weights)

# --- Header -----------------------------------------------------------------

st.title("Portfolio Risk and Stress Test Dashboard")
st.caption(f"How much could this portfolio lose, and can you trust the estimate? "
           f"Saved daily prices from {first:%B %Y} to {last:%B %Y}.")

tab_risk, tab_drivers, tab_stress, tab_backtest = st.tabs(
    ["1. Measure the risk", "2. Find what drives it", "3. Stress test it", "4. Check the VaR"])

# --- 1. Risk ----------------------------------------------------------------

with tab_risk:
    period = st.radio("Period used", list(PERIODS), horizontal=True)
    days = PERIODS[period]
    sample = portfolio.iloc[-days:] if days else portfolio
    var, shortfall = historical_var(sample, confidence), expected_shortfall(sample, confidence)
    falls = drawdown(sample)

    row = st.columns(4)
    row[0].metric("Volatility (a year)", f"{volatility(sample):.1%}", help="Annualised standard deviation of daily returns.")
    row[1].metric(f"1-day VaR, {confidence:.0%}", usd(var * amount), help="Based on past returns, not on a normal distribution.")
    row[2].metric(f"Expected shortfall, {confidence:.0%}", usd(shortfall * amount), help="Average loss on the days beyond VaR.")
    row[3].metric("Maximum drawdown", f"{falls.min():.1%}", help="Largest fall from a previous peak.")
    st.markdown(
        f"On {confidence:.0%} of days in this period, the portfolio lost less than **{usd(var * amount).replace('$', chr(92) + '$')}** "
        f"({var:.2%}). On the other {1 - confidence:.0%}, it lost **{usd(shortfall * amount).replace('$', chr(92) + '$')}** on average.")

    left, right = st.columns(2, gap="large")
    with left:
        st.markdown("#### Daily returns")
        show(charts.distribution(sample, var))
    with right:
        st.markdown("#### Drawdown")
        show(charts.drawdown(falls))
        st.caption(f"Lowest point: {falls.idxmin():%d %B %Y}.")
    with st.expander("Value over time"):
        show(charts.growth(sample, amount))
        st.caption("Today's weights applied to the past and rebalanced every day, with dividends reinvested and no costs. "
                   "These companies were picked with hindsight, so this is not evidence of skill.")

# --- 2. Drivers -------------------------------------------------------------

with tab_drivers:
    st.caption(f"Based on the full history, {first:%Y} to {last:%Y}.")
    shares = pd.DataFrame({"Weight": weights, "Share of risk": risk_contribution(all_returns, weights)})
    shares = shares.sort_values("Share of risk", ascending=False)
    top = shares.index[0]
    left, right = st.columns(2, gap="large")
    with left:
        st.markdown("#### Weight against share of risk")
        st.markdown(f"**{STOCKS[top]}** is {shares.loc[top, 'Weight']:.0%} of the money but "
                    f"{shares.loc[top, 'Share of risk']:.0%} of the risk.")
        show(charts.weight_and_risk(shares))
    with right:
        st.markdown("#### Correlation of daily returns")
        st.markdown("The closer to 1, the more two stocks move together and the less they diversify.")
        show(charts.correlation(all_returns[weights.index].corr()))

# --- 3. Stress test ---------------------------------------------------------

with tab_stress:
    name = st.selectbox("Scenario", list(SCENARIOS))
    start, end = SCENARIOS[name]
    stress = stress_test(prices, weights, start, end)
    index_path = prices.loc[start:end, INDEX] / prices.loc[start, INDEX]
    index_total = float(index_path.iloc[-1] - 1)
    worst, best = stress.stock_returns.idxmin(), stress.stock_returns.idxmax()

    row = st.columns(4)
    row[0].metric("Result in this scenario", usd(stress.total * amount), f"{stress.total:.1%}", delta_arrow="off")
    row[1].metric("S&P 500", f"{index_total:.1%}", help="Price index, without dividends.")
    row[2].metric("Hardest hit", worst, f"{stress.stock_returns[worst]:.1%}", delta_arrow="off")
    row[3].metric("Held up best", best, f"{stress.stock_returns[best]:.1%}", delta_arrow="off")

    left, right = st.columns(2, gap="large")
    with left:
        st.markdown("#### Path through the crisis")
        show(charts.stress_path(stress.path, index_path))
    with right:
        st.markdown("#### Where the result came from")
        show(charts.stress_by_stock(stress.loss_by_stock))
    st.caption(f"Bought on {pd.Timestamp(start):%d %B %Y} (S&P 500 peak) and held without trading until "
               f"{pd.Timestamp(end):%d %B %Y} (its low). Your own low may fall on another day.")

    st.markdown("#### All scenarios")
    rows = []
    for label, (a, b) in SCENARIOS.items():
        total = stress_test(prices, weights, a, b).total
        rows.append({"Scenario": label, "Your portfolio": f"{total:.1%}", "Result": usd(total * amount),
                     "S&P 500": f"{prices.loc[b, INDEX] / prices.loc[a, INDEX] - 1:.1%}"})
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

# --- 4. Backtest ------------------------------------------------------------

with tab_backtest:
    st.markdown("Each day's VaR uses **only the days before it**. A breach is a day when the loss was bigger than the VaR.")
    left, right = st.columns(2)
    method = left.radio("VaR method", ["historical", "normal"], horizontal=True,
                        format_func={"historical": "Historical", "normal": "Normal distribution"}.get)
    window = right.radio("Days used for each VaR", [250, 500, 1000], index=1, horizontal=True)
    test = backtest_var(portfolio, confidence, window, method)

    row = st.columns(4)
    row[0].metric("Breaches", f"{test.breaches}")
    row[1].metric("Expected", f"{test.expected:.0f}", help=f"{1 - confidence:.0%} of {test.days:,} days.")
    row[2].metric("Breach rate", f"{test.rate:.2%}")
    row[3].metric("Kupiec p-value", "< 0.001" if test.p_value < 0.001 else f"{test.p_value:.3f}",
                  help="Below 0.05, a gap this large is hard to explain by chance.")
    if test.p_value >= 0.05:
        st.success("**The number of breaches is in line with the model.** That does not mean they were spread evenly.")
    elif test.breaches > test.expected:
        st.error(f"**This VaR was too low.** Losses went beyond it {test.breaches / test.expected:.1f} times as often as they should have.")
    else:
        st.warning("**This VaR was too cautious.** There were fewer breaches than expected.")

    if test.breaches:
        day, loss, limit = worst_breach(test)
        st.markdown(f"Worst surprise: **{day:%d %B %Y}**. The portfolio lost {loss:.1%}, against a VaR of {limit:.1%}.")

    years = st.slider("Years shown", test.table.index[0].year, last.year, (test.table.index[0].year, last.year))
    show(charts.backtest(test.table.loc[str(years[0]):str(years[1])]))
    st.markdown("#### Breaches by year")
    yearly = breaches_by_year(test)
    show(charts.breaches_by_year(yearly, 1 - confidence))
    st.caption("Black marks show the expected number. The first year may be incomplete.")

    st.markdown("#### Both methods compared")
    st.dataframe(pd.DataFrame([
        {"Method": {"historical": "Historical", "normal": "Normal distribution"}[m], "Breaches": t.breaches,
         "Expected": round(t.expected), "Breach rate": f"{t.rate:.2%}",
         "Kupiec p-value": "< 0.001" if t.p_value < 0.001 else f"{t.p_value:.3f}"}
        for m, t in var_backtest_summary(portfolio, confidence, window).items()]), hide_index=True, width="stretch")
    with st.expander("Breaches by year, as a table"):
        st.dataframe(yearly, width="stretch")

st.divider()
st.caption("Educational project based on past prices. Not investment advice.")
