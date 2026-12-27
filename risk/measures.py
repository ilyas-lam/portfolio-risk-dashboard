"""Every calculation in the dashboard.

Losses are reported as positive numbers: a VaR of 0.02 means a 2% loss.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from statistics import NormalDist

import pandas as pd

TRADING_DAYS = 252


# --- Portfolio ------------------------------------------------------------

def normalise(weights: dict[str, float]) -> pd.Series:
    """Drop empty positions and scale the rest to add up to 100%."""
    series = pd.Series(weights, dtype="float64").fillna(0.0)
    if (series < 0).any():
        raise ValueError("Weights cannot be negative")
    series = series[series > 0]
    if series.empty:
        raise ValueError("Give at least one stock a weight")
    return series / series.sum()


def daily_returns(prices: pd.DataFrame) -> pd.DataFrame:
    return prices.pct_change().iloc[1:]


def portfolio_returns(returns: pd.DataFrame, weights: pd.Series) -> pd.Series:
    """Daily returns of today's weights applied to the past (rebalanced daily)."""
    return (returns[weights.index] @ weights).rename("Portfolio")


# --- Risk measures --------------------------------------------------------

def volatility(returns: pd.Series) -> float:
    """Annualised standard deviation."""
    return float(returns.std() * math.sqrt(TRADING_DAYS))


def historical_var(returns: pd.Series, confidence: float) -> float:
    """The daily loss that was exceeded on only (1 - confidence) of days."""
    return float(-returns.quantile(1 - confidence))


def normal_var(returns: pd.Series, confidence: float) -> float:
    """The same idea, assuming returns follow a normal distribution."""
    z = NormalDist().inv_cdf(1 - confidence)
    return float(-(returns.mean() + z * returns.std()))


def expected_shortfall(returns: pd.Series, confidence: float) -> float:
    """Average loss on the days at or beyond the historical VaR."""
    cutoff = returns.quantile(1 - confidence)
    return float(-returns[returns <= cutoff].mean())


def drawdown(returns: pd.Series) -> pd.Series:
    """Distance below the previous peak, starting from the initial value."""
    value = (1 + returns).cumprod()
    peak = value.cummax().clip(lower=1.0)
    return value / peak - 1


def risk_contribution(returns: pd.DataFrame, weights: pd.Series) -> pd.Series:
    """Share of portfolio variance coming from each stock. Adds up to 100%."""
    covariance = returns[weights.index].cov()
    marginal = covariance @ weights
    return weights * marginal / float(weights @ marginal)


# --- Stress test ----------------------------------------------------------

@dataclass
class Stress:
    loss_by_stock: pd.Series   # contribution to the portfolio's return
    stock_returns: pd.Series
    path: pd.Series            # portfolio value, starting at 1
    total: float


def stress_test(prices: pd.DataFrame, weights: pd.Series, start: str, end: str) -> Stress:
    """Buy the portfolio at the start date's close and hold it to the end date."""
    window = prices.loc[start:end, weights.index]
    if len(window) < 2 or window.index[0] != pd.Timestamp(start) or window.index[-1] != pd.Timestamp(end):
        raise ValueError(f"No prices for {start} to {end}")
    growth = window / window.iloc[0]
    stock_returns = growth.iloc[-1] - 1
    path = (growth @ weights).rename("Portfolio")
    return Stress(weights * stock_returns, stock_returns, path, float(path.iloc[-1] - 1))


# --- VaR backtest ---------------------------------------------------------

@dataclass
class Backtest:
    table: pd.DataFrame   # columns: Return, VaR, Breach
    days: int
    breaches: int
    expected: float
    p_value: float

    @property
    def rate(self) -> float:
        return self.breaches / self.days


def backtest_var(returns: pd.Series, confidence: float, window: int, method: str = "historical") -> Backtest:
    """Compare each day's return with a VaR that uses only the days before it."""
    rolling = returns.rolling(window)
    if method == "historical":
        var = -rolling.quantile(1 - confidence)
    elif method == "normal":
        z = NormalDist().inv_cdf(1 - confidence)
        var = -(rolling.mean() + z * rolling.std())
    else:
        raise ValueError(f"Unknown method: {method}")
    # shift(1) matters: without it, each VaR would already know that day's return.
    table = pd.DataFrame({"Return": returns, "VaR": var.shift(1)}).dropna()
    if table.empty:
        raise ValueError("Not enough history for this window")
    table["Breach"] = table["Return"] < -table["VaR"]
    days, breaches = len(table), int(table["Breach"].sum())
    return Backtest(table, days, breaches, days * (1 - confidence), kupiec_p_value(days, breaches, 1 - confidence))


def kupiec_p_value(days: int, breaches: int, expected_rate: float) -> float:
    """Kupiec test: how likely a gap this large is if the VaR model is right.

    Below 0.05, the number of breaches is hard to put down to chance.
    """
    def log_likelihood(rate: float) -> float:
        hit = breaches * math.log(rate) if breaches else 0.0
        miss = (days - breaches) * math.log(1 - rate) if breaches < days else 0.0
        return hit + miss

    statistic = max(0.0, -2 * (log_likelihood(expected_rate) - log_likelihood(breaches / days)))
    return math.erfc(math.sqrt(statistic / 2))  # chi-squared, one degree of freedom


def breaches_by_year(backtest: Backtest) -> pd.DataFrame:
    grouped = backtest.table.groupby(backtest.table.index.year)["Breach"]
    return pd.DataFrame({"Breaches": grouped.sum().astype(int), "Days": grouped.size()}).rename_axis("Year")


def worst_breach(backtest: Backtest) -> tuple[pd.Timestamp, float, float]:
    """Date, loss and that day's VaR for the breach furthest beyond its VaR."""
    hits = backtest.table[backtest.table["Breach"]]
    if hits.empty:
        raise ValueError("There were no breaches")
    day = (-hits["Return"] - hits["VaR"]).idxmax()
    return day, float(-hits.loc[day, "Return"]), float(hits.loc[day, "VaR"])


def var_backtest_summary(returns: pd.Series, confidence: float, window: int) -> dict[str, Backtest]:
    return {m: backtest_var(returns, confidence, window, m) for m in ("historical", "normal")}
