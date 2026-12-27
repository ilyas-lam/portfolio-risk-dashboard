import pytest

from risk.commands import HELP, SCENARIO_CODES, SCREENS, CommandError, State, run
from risk.data import SCENARIOS, STOCKS

START = State()


@pytest.mark.parametrize("text", [command for command, _ in HELP])
def test_every_example_in_help_works(text):
    run(text, START)


@pytest.mark.parametrize("text, field, value", [
    ("stress covid", "scenario", "COVID"),
    ("  Stress   2022 ", "scenario", "2022"),
    ("BACKTEST 250", "window", 250),
    ("BACKTEST NORMAL", "method", "NORMAL"),
    ("BACKTEST 1000 HIST", "window", 1000),
    ("CONF 95%", "confidence", 95),
    ("PERIOD 1Y", "period", "1Y"),
    ("AMOUNT 250,000", "amount", 250_000),
])
def test_commands_change_the_state(text, field, value):
    assert getattr(run(text, START)[0], field) == value


def test_set_changes_one_weight_and_leaves_the_original_alone():
    state, message = run("set aapl 25%", START)
    assert state.weights["AAPL"] == 25 and state.preset == "CUSTOM"
    assert START.weights["AAPL"] == 10 and "AAPL" in message
    assert list(state.weights) == list(STOCKS)


def test_load_and_reset():
    state, _ = run("LOAD DEFENSIVE", START)
    assert state.weights["AAPL"] == 0 and state.weights["JNJ"] == 25
    assert run("RESET", state)[0] == START


@pytest.mark.parametrize("text", [
    "", "BUY AAPL", "STRESS 1929", "STRESS 2008 NOW", "SET AAPL", "SET TSLA 10", "SET AAPL ten", "SET AAPL -5",
    "SET AAPL 101", "SET AAPL nan", "CONF 90", "CONF", "AMOUNT 5", "AMOUNT inf", "LOAD BONDS", "BACKTEST 300", "PERIOD 2Y",
])
def test_bad_commands_are_refused(text):
    with pytest.raises(CommandError):
        run(text, START)


def test_a_portfolio_keeps_at_least_five_stocks():
    state, _ = run("LOAD DEFENSIVE", START)  # five stocks
    with pytest.raises(CommandError, match="at least 5"):
        run("SET KO 0", state)


def test_codes_point_to_real_scenarios():
    assert set(SCENARIO_CODES.values()) == set(SCENARIOS) and "HELP" in SCREENS
