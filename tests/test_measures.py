import math

import pandas as pd
import pytest

from risk.data import INDEX, PRESETS, SCENARIOS, STOCKS, load_prices
from risk.measures import (
    backtest_var, breaches_by_year, daily_returns, drawdown, expected_shortfall, historical_var, kupiec_p_value,
    normal_var, normalise, portfolio_returns, risk_contribution, stress_test, volatility, worst_breach,
)

PRICES = load_prices()
RETURNS = daily_returns(PRICES)
EQUAL = normalise(PRESETS["Equal weight"])
PORTFOLIO = portfolio_returns(RETURNS, EQUAL)


def dated(values):
    return pd.Series(values, index=pd.bdate_range("2020-01-01", periods=len(values)), dtype="float64")


# --- Data -------------------------------------------------------------------

def test_the_saved_index_matches_the_known_crashes():
    """Published S&P 500 falls from closing peak to closing low."""
    known = {"2008 financial crisis": -0.568, "Covid crash, 2020": -0.339,
             "Dot-com crash, 2000-2002": -0.491, "Rate shock, 2022": -0.254}
    for name, (start, end) in SCENARIOS.items():
        fall = PRICES.loc[end, INDEX] / PRICES.loc[start, INDEX] - 1
        assert fall == pytest.approx(known[name], abs=0.001)


def test_bad_price_files_are_rejected(tmp_path):
    path = tmp_path / "prices.csv"
    for change in ("gap", "column", "order"):
        bad = PRICES.head(5).copy()
        if change == "gap":
            bad.iloc[2, 0] = None
        elif change == "column":
            bad = bad.drop(columns="AAPL")
        else:
            bad = bad.iloc[::-1]
        bad.to_csv(path)
        with pytest.raises(ValueError):
            load_prices(path)


@pytest.mark.parametrize("preset", PRESETS)
def test_presets_use_known_stocks_and_add_up(preset):
    assert set(PRESETS[preset]) <= set(STOCKS) and sum(PRESETS[preset].values()) == 100
    assert 5 <= len(PRESETS[preset]) <= 10


# --- Measures checked by hand ------------------------------------------------

def test_weights_are_scaled_and_empty_ones_dropped():
    assert normalise({"A": 30, "B": 10, "C": 0}).to_dict() == {"A": 0.75, "B": 0.25}
    for bad in ({"A": -1, "B": 2}, {"A": 0}):
        with pytest.raises(ValueError):
            normalise(bad)


def test_var_and_expected_shortfall_by_hand():
    returns = dated([i / 100 for i in range(-50, 51)])  # -50% to +50%, 101 values
    assert historical_var(returns, 0.95) == pytest.approx(0.45)
    assert expected_shortfall(returns, 0.95) == pytest.approx(0.475)  # average of 45% to 50%


def test_normal_var_uses_the_right_z_score():
    returns = dated([-0.01, 0.01] * 50)
    assert normal_var(returns, 0.99) == pytest.approx(2.32635 * returns.std(), rel=1e-4)


def test_volatility_is_annualised():
    returns = dated([-0.01, 0.01] * 50)
    assert volatility(returns) == pytest.approx(returns.std() * math.sqrt(252))


def test_drawdown_counts_a_loss_on_the_first_day():
    assert drawdown(dated([-0.10, 0.05])).min() == pytest.approx(-0.10)
    assert drawdown(dated([0.10, -0.50, 0.20])).min() == pytest.approx(-0.50)


def test_risk_contributions_add_up():
    shares = risk_contribution(RETURNS, EQUAL)
    assert shares.sum() == pytest.approx(1)
    assert risk_contribution(RETURNS, normalise({"KO": 1}))["KO"] == pytest.approx(1)


def test_diversification_lowers_volatility():
    average = sum(volatility(RETURNS[t]) * w for t, w in EQUAL.items())
    assert volatility(PORTFOLIO) < average


# --- Stress test --------------------------------------------------------------

def test_stress_result_is_the_sum_of_its_parts():
    stress = stress_test(PRICES, EQUAL, *SCENARIOS["2008 financial crisis"])
    assert stress.total == pytest.approx(stress.loss_by_stock.sum())
    assert stress.path.iloc[0] == pytest.approx(1)


def test_stress_dates_must_exist():
    with pytest.raises(ValueError):
        stress_test(PRICES, EQUAL, "2030-01-01", "2030-02-01")


# --- Backtest -------------------------------------------------------------------

def test_var_never_sees_the_day_it_is_tested_on():
    changed = PORTFOLIO.copy()
    changed.iloc[-1] = -0.90
    before = backtest_var(PORTFOLIO, 0.99, 250).table["VaR"].iloc[-1]
    after = backtest_var(changed, 0.99, 250)
    assert after.table["VaR"].iloc[-1] == before
    assert after.table["Breach"].iloc[-1]


@pytest.mark.parametrize("method", ["historical", "normal"])
def test_backtest_counts(method):
    test = backtest_var(PORTFOLIO, 0.95, 500, method)
    assert test.days == len(PORTFOLIO) - 500
    assert test.breaches == breaches_by_year(test)["Breaches"].sum()
    day, loss, var = worst_breach(test)
    assert loss > var and test.table.loc[day, "Breach"]


def test_kupiec_matches_reference_values():
    assert kupiec_p_value(1000, 10, 0.01) == pytest.approx(1)
    # 20 breaches in 1,000 days at 1%: LR = 7.827, p = 0.0051
    assert kupiec_p_value(1000, 20, 0.01) == pytest.approx(0.0051, abs=0.0002)
    assert 0 < kupiec_p_value(250, 0, 0.01) < 0.05


def test_backtest_needs_enough_history():
    with pytest.raises(ValueError):
        backtest_var(PORTFOLIO.head(100), 0.99, 250)
