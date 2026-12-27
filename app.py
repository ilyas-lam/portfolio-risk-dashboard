"""Risk Terminal - portfolio risk, stress tests and a VaR backtest. Run with: streamlit run app.py"""
from __future__ import annotations

from dataclasses import replace
from html import escape

import pandas as pd
import streamlit as st

from risk import charts, commands
from risk.commands import (
    CONFIDENCES, METHOD_CODES, MIN_STOCKS, PERIOD_CODES, PRESET_CODES, SCENARIO_CODES, SCREENS, WINDOWS,
    CommandError, State,
)
from risk.data import INDEX, SCENARIOS, STOCKS, load_prices
from risk.measures import (
    Backtest, backtest_var, breaches_by_year, daily_returns, drawdown, expected_shortfall, historical_var,
    normalise, portfolio_returns, risk_contribution, stress_test, var_backtest_summary, volatility, worst_breach,
)

st.set_page_config(page_title="Risk Terminal", page_icon="▮", layout="wide")

CSS = """
<style>
.block-container {padding: 1.1rem 1.6rem 2rem; max-width: 1680px;}
[data-testid="stHeader"] {background: transparent; height: 0;}
[data-testid="stVerticalBlock"] {gap: .7rem;}
.bar {display: flex; flex-wrap: wrap; gap: 0 1.8rem; align-items: center; background: #cf8d00; color: #07090c;
      padding: .4rem .8rem; font-size: .84rem; font-weight: 600;}
.bar b {font-size: 1rem; letter-spacing: .06em;}
.bar .end {margin-left: auto;}
.head {color: #e3a22a; font-size: .84rem; font-weight: 600; letter-spacing: .05em; text-transform: uppercase;
       border-bottom: 1px solid #262c35; padding-bottom: .35rem;}
.head span {color: #98a1ad; font-weight: 400; text-transform: none; letter-spacing: 0; margin-left: .8rem;}
.strip {display: grid; grid-template-columns: repeat(4, 1fr); border: 1px solid #262c35; background: #0d1014;}
.strip div {padding: .6rem .9rem; border-left: 1px solid #262c35;}
.strip div:first-child {border-left: 0;}
.strip i {display: block; font-style: normal; color: #98a1ad; font-size: .78rem; text-transform: uppercase;}
.strip b {display: block; font-size: 1.65rem; font-weight: 500; line-height: 1.35;}
.strip small {color: #98a1ad; font-size: .78rem;}
.bad {color: #f07070 !important;} .good {color: #4fc38a !important;} .cyan {color: #45b8d8 !important;}
.line {border-left: 3px solid #69727f; background: #0d1014; padding: .5rem .8rem; font-size: .88rem;}
.line.fail {border-color: #ea4560;} .line.pass {border-color: #4fc38a;} .line.warn {border-color: #cf8d00;}
table.grid {width: 100%; border-collapse: collapse; font-size: .86rem;}
.grid th {color: #98a1ad; font-weight: 400; text-align: right; border-bottom: 1px solid #262c35; padding: .35rem .6rem;}
.grid td {text-align: right; padding: .35rem .6rem; border-bottom: 1px solid #171c23;}
.grid th:first-child, .grid td:first-child {text-align: left;}
.grid.names th:nth-child(2), .grid.names td:nth-child(2) {text-align: left;}
.grid tr.on td {background: #1d1809;}
.grid.left th, .grid.left td {text-align: left;} .grid.left td:first-child {color: #e3a22a; white-space: nowrap;}
.log {font-size: .8rem; line-height: 1.55; color: #98a1ad;} .log b {color: #d5d9df; font-weight: 400;}
.note {color: #98a1ad; font-size: .78rem;}
[data-testid="stTextInput"] input {color: #e3a22a; font-size: 1rem;}
@media (max-width: 900px) {.strip {grid-template-columns: repeat(2, 1fr);} .bar .end {margin-left: 0;}}
</style>
"""


# --- State: every action, typed or clicked, is a command --------------------

S = st.session_state
if "state" not in S:
    S.state, S.log, S.version = State(), [("ok", "START", "Type HELP to see every command")], 0


def execute(text: str) -> None:
    before = S.state
    try:
        S.state, message = commands.run(text, S.state)
        S.log = [("ok", text.upper(), message), *S.log][:8]
    except CommandError as error:
        S.log = [("bad", text.upper()[:40], str(error)), *S.log][:8]
    if S.state.weights != before.weights:
        S.version += 1  # redraw the positions table with the new weights


def on_type() -> None:
    text, S.typed = S.typed, ""
    if text.strip():
        execute(text)


def on_click(key: str, template: str) -> None:
    if S[key] is not None:
        execute(template.format(S[key]))


def picker(label: str, options, value, template: str, key: str) -> None:
    S[key] = value  # keep the button in line with the command line
    st.segmented_control(label, options, key=key, on_change=on_click, args=(key, template))


# --- Small HTML pieces ------------------------------------------------------

def head(title: str, note: str = "") -> None:
    st.html(f'<div class="head">{escape(title)}<span>{escape(note)}</span></div>')


def strip(cells: list[tuple[str, str, str, str]]) -> None:
    """Four figures in a row: label, value, small note, colour class."""
    st.html('<div class="strip">' + "".join(
        f'<div><i>{escape(a)}</i><b class="{d}">{escape(b)}</b><small>{escape(c)}</small></div>' for a, b, c, d in cells) + "</div>")


def line(kind: str, tag: str, text: str) -> None:
    st.html(f'<div class="line {kind}"><b>[{escape(tag)}]</b> {escape(text)}</div>')


def grid(columns: list[str], rows: list[list[str]], active: int | None = None, left: bool = False,
         names: bool = False) -> None:
    header = "".join(f"<th>{escape(c)}</th>" for c in columns)
    body = "".join(
        f'<tr class="{"on" if i == active else ""}">' + "".join(
            f'<td class="{"bad" if not left and cell.startswith("-") else ""}">{escape(cell)}</td>' for cell in row) + "</tr>"
        for i, row in enumerate(rows))
    st.html(f'<table class="grid {"left" if left else ""} {"names" if names else ""}"><thead><tr>{header}</tr></thead><tbody>{body}</tbody></table>')


def note(text: str) -> None:
    st.html(f'<div class="note">{escape(text)}</div>')


def show(chart) -> None:
    st.altair_chart(chart, width="stretch", theme=None)


def usd(value: float) -> str:
    return f"-${abs(value):,.0f}" if value < 0 else f"${value:,.0f}"


def p_text(value: float) -> str:
    return "< 0.001" if value < 0.001 else f"{value:.3f}"


@st.cache_data
def get_prices() -> pd.DataFrame:
    return load_prices()


# --- Screens ----------------------------------------------------------------

def risk_screen(state: State, portfolio: pd.Series) -> None:
    picker("PERIOD", list(PERIOD_CODES), state.period, "PERIOD {}", "w_period")
    days, level = PERIOD_CODES[state.period], state.confidence / 100
    sample = portfolio.iloc[-days:] if days else portfolio
    var, shortfall, falls = historical_var(sample, level), expected_shortfall(sample, level), drawdown(sample)
    strip([
        ("Volatility, 1 year", f"{volatility(sample):.1%}", "annualised", ""),
        (f"VaR {state.confidence}%, 1 day", usd(-var * state.amount), f"{var:.2%} of the portfolio", "cyan"),
        (f"Expected shortfall {state.confidence}%", usd(-shortfall * state.amount), "average loss beyond VaR", "bad"),
        ("Maximum drawdown", f"{falls.min():.1%}", f"low on {falls.idxmin():%d %b %Y}", "bad"),
    ])
    line("", "READ", f"On {state.confidence}% of days the loss was smaller than {usd(var * state.amount)}. "
                     f"On the other {100 - state.confidence}%, it averaged {usd(shortfall * state.amount)}.")
    left, right = st.columns(2)
    with left, st.container(border=True):
        head("Daily returns", f"red = beyond the {state.confidence}% VaR")
        show(charts.distribution(sample, var))
    with right, st.container(border=True):
        head("Drawdown", "distance below the previous peak")
        show(charts.drawdown(falls))
    with st.container(border=True):
        head("Portfolio value", "today's weights applied to the past, rebalanced daily, no costs")
        show(charts.growth(sample, state.amount))
    note("These companies were picked with hindsight, so past growth is not evidence of skill.")


def drivers_screen(weights: pd.Series, returns: pd.DataFrame) -> None:
    table = pd.DataFrame({"Weight": weights, "Share of risk": risk_contribution(returns, weights)})
    table = table.sort_values("Share of risk", ascending=False)
    top = table.index[0]
    line("warn", "TOP RISK", f"{STOCKS[top]} is {table.loc[top, 'Weight']:.0%} of the money and "
                             f"{table.loc[top, 'Share of risk']:.0%} of the risk.")
    left, right = st.columns(2)
    with left, st.container(border=True):
        head("Weight vs share of risk", "full history")
        show(charts.weight_and_risk(table))
    with right, st.container(border=True):
        head("Correlation", "closer to 1 = less diversification")
        show(charts.correlation(returns[weights.index].corr()))


def stress_screen(state: State, prices: pd.DataFrame, weights: pd.Series) -> None:
    picker("SCENARIO", list(SCENARIO_CODES), state.scenario, "STRESS {}", "w_scenario")
    name = SCENARIO_CODES[state.scenario]
    start, end = SCENARIOS[name]
    stress = stress_test(prices, weights, start, end)
    index_path = prices.loc[start:end, INDEX] / prices.loc[start, INDEX]
    index_total = float(index_path.iloc[-1] - 1)
    worst, best = stress.stock_returns.idxmin(), stress.stock_returns.idxmax()
    tone = lambda v: "bad" if v < 0 else "good"  # noqa: E731
    strip([
        ("Portfolio result", usd(stress.total * state.amount), f"{stress.total:.1%}", tone(stress.total)),
        ("S&P 500", f"{index_total:.1%}", "without dividends", tone(index_total)),
        ("Hardest hit", worst, f"{stress.stock_returns[worst]:.1%}", ""),
        ("Held up best", best, f"{stress.stock_returns[best]:+.1%}", ""),
    ])
    left, right = st.columns(2)
    with left, st.container(border=True):
        head(name, f"{pd.Timestamp(start):%d %b %Y} to {pd.Timestamp(end):%d %b %Y}")
        show(charts.stress_path(stress.path, index_path))
    with right, st.container(border=True):
        head("Result by stock", "contribution to the total")
        show(charts.stress_by_stock(stress.loss_by_stock))
    with st.container(border=True):
        head("All scenarios")
        rows = []
        for code, label in SCENARIO_CODES.items():
            a, b = SCENARIOS[label]
            total = stress_test(prices, weights, a, b).total
            rows.append([code, label, f"{total:.1%}", usd(total * state.amount),
                         f"{prices.loc[b, INDEX] / prices.loc[a, INDEX] - 1:.1%}"])
        grid(["CODE", "SCENARIO", "PORTFOLIO", "RESULT", "S&P 500"], rows, list(SCENARIO_CODES).index(state.scenario),
             names=True)
    note("Bought at the S&P 500's peak and held without trading until its low. The portfolio's own low may fall on another day.")


def verdict(test: Backtest) -> None:
    times = test.breaches / test.expected
    if test.p_value >= 0.05:
        line("pass", "PASS", f"{test.breaches} breaches against {test.expected:.0f} expected. The gap could be chance.")
    elif times > 1:
        line("fail", "FAIL", f"VaR was too low. Losses went beyond it {times:.1f} times as often as they should have.")
    else:
        line("warn", "CAUTIOUS", f"VaR was too high: {test.breaches} breaches against {test.expected:.0f} expected.")


def backtest_screen(state: State, portfolio: pd.Series) -> None:
    left, right = st.columns(2)
    with left:
        picker("VAR METHOD", list(METHOD_CODES), state.method, "BACKTEST {}", "w_method")
    with right:
        picker("DAYS USED FOR EACH VAR", list(WINDOWS), state.window, "BACKTEST {}", "w_window")
    level = state.confidence / 100
    test = backtest_var(portfolio, level, state.window, METHOD_CODES[state.method])
    strip([
        ("Breaches", f"{test.breaches}", "loss bigger than VaR", "bad"),
        ("Expected", f"{test.expected:.0f}", f"{100 - state.confidence}% of {test.days:,} days", ""),
        ("Breach rate", f"{test.rate:.2%}", f"target {1 - level:.2%}", ""),
        ("Kupiec p-value", p_text(test.p_value), "below 0.05 = not chance", ""),
    ])
    verdict(test)
    if test.breaches:
        day, loss, limit = worst_breach(test)
        line("", "WORST", f"{day:%d %b %Y}: the portfolio lost {loss:.1%}, against a VaR of {limit:.1%}.")
    first, last = test.table.index[0].year, test.table.index[-1].year
    with st.container(border=True):
        head("Daily returns vs VaR", "each VaR uses only the days before it")
        years = st.slider("YEARS", first, last, (first, last))
        show(charts.backtest(test.table.loc[str(years[0]):str(years[1])]))
    left, right = st.columns([3, 2])
    yearly = breaches_by_year(test)
    with left, st.container(border=True):
        head("Breaches by year", "white mark = expected")
        show(charts.breaches_by_year(yearly, 1 - level))
    with right, st.container(border=True):
        head("Both methods")
        both = var_backtest_summary(portfolio, level, state.window)
        grid(["METHOD", "BREACHES", "EXPECTED", "RATE", "P-VALUE"], [
            [code, f"{both[m].breaches}", f"{both[m].expected:.0f}", f"{both[m].rate:.2%}", p_text(both[m].p_value)]
            for code, m in METHOD_CODES.items()], list(METHOD_CODES).index(state.method))
        with st.expander("Breaches by year, as a table"):
            st.dataframe(yearly, width="stretch")


def help_screen() -> None:
    with st.container(border=True):
        head("Commands", "upper or lower case both work")
        grid(["COMMAND", "WHAT IT DOES"], [list(row) for row in commands.HELP], left=True)
    with st.container(border=True):
        head("Terms")
        grid(["TERM", "MEANING"], [
            ["VaR", "The daily loss that is exceeded on only 1% (or 5%) of days"],
            ["Expected shortfall", "The average loss on the days that go beyond VaR"],
            ["Drawdown", "How far the value is below its previous peak"],
            ["Breach", "A day when the loss was bigger than the VaR"],
            ["Kupiec test", "Checks whether the number of breaches could be chance"],
        ], left=True)


# --- Page -------------------------------------------------------------------

st.html(CSS)
prices = get_prices()
bar = st.empty()

prompt, menu = st.columns([2, 3], vertical_alignment="bottom")
with prompt:
    st.text_input("COMMAND", key="typed", on_change=on_type, placeholder="> STRESS 2008   |   SET AAPL 25   |   HELP")
with menu:
    picker("SCREEN", list(SCREENS), S.state.screen, "{}", "w_screen")

side, main = st.columns([1, 3.6], gap="medium")
with side:
    with st.container(border=True):
        head("Positions", "edit any weight")
        table = st.data_editor(
            pd.DataFrame({"Stock": list(STOCKS), "Name": list(STOCKS.values()), "Weight": list(S.state.weights.values())}),
            key=f"weights_{S.version}", hide_index=True, width="stretch", height=388,
            column_config={
                "Stock": st.column_config.TextColumn("CODE", disabled=True, width=60),
                "Name": st.column_config.TextColumn("NAME", disabled=True, width=105),
                "Weight": st.column_config.NumberColumn("%", min_value=0.0, max_value=100.0, step=1.0, width=55)})
        picker("LOAD", list(PRESET_CODES), S.state.preset if S.state.preset in PRESET_CODES else None, "LOAD {}", "w_preset")
        picker("CONFIDENCE %", list(CONFIDENCES), S.state.confidence, "CONF {}", "w_conf")
    with st.container(border=True):
        head("Session log")
        st.html('<div class="log">' + "".join(
            f'<div><b>&gt; {escape(text)}</b><br><span class="{"bad" if kind == "bad" else ""}">{escape(message)}</span></div>'
            for kind, text, message in S.log) + "</div>")

raw = table["Weight"].fillna(0.0)
edited = dict(zip(STOCKS, raw))
state = S.state if edited == S.state.weights else replace(S.state, weights=edited, preset="CUSTOM")

with bar:
    st.html(f'<div class="bar"><b>RISK TERMINAL</b><span>PORTFOLIO {escape(state.preset)}</span><span>USD {state.amount:,}</span>'
            f'<span>CONFIDENCE {state.confidence}%</span><span class="end">SAVED PRICES {prices.index[0]:%b %Y} TO {prices.index[-1]:%b %Y}</span></div>')

with main:
    if (raw > 0).sum() < MIN_STOCKS:
        line("fail", "ERROR", f"Give at least {MIN_STOCKS} stocks a weight.")
        st.stop()
    if abs(raw.sum() - 100) > 0.01:
        line("warn", "SCALED", f"The weights add up to {raw.sum():g}%, so they are scaled to 100%.")
    weights = normalise(edited)
    returns = daily_returns(prices)
    portfolio = portfolio_returns(returns, weights)
    if state.screen == "RISK":
        risk_screen(state, portfolio)
    elif state.screen == "DRIVERS":
        drivers_screen(weights, returns)
    elif state.screen == "STRESS":
        stress_screen(state, prices, weights)
    elif state.screen == "BACKTEST":
        backtest_screen(state, portfolio)
    else:
        help_screen()

S.state = state  # keep weights edited in the table for the next command
note("Educational project based on past prices. Not investment advice.")
