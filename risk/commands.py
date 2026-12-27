"""The terminal's command line. Buttons in the app run these same commands."""
from __future__ import annotations

from dataclasses import dataclass, field, replace

from .data import PRESETS, STOCKS

SCREENS = ("RISK", "DRIVERS", "STRESS", "BACKTEST", "HELP")
SCENARIO_CODES = {
    "2008": "2008 financial crisis",
    "COVID": "Covid crash, 2020",
    "DOTCOM": "Dot-com crash, 2000-2002",
    "2022": "Rate shock, 2022",
}
PRESET_CODES = {"EQUAL": "Equal weight", "DEFENSIVE": "Defensive", "GROWTH": "Growth and cyclicals"}
PERIOD_CODES = {"FULL": None, "5Y": 5 * 252, "1Y": 252}
METHOD_CODES = {"HIST": "historical", "NORMAL": "normal"}
WINDOWS = (250, 500, 1000)
CONFIDENCES = (95, 99)
MIN_STOCKS = 5
MAX_AMOUNT = 1_000_000_000

HELP = [
    ("RISK", "Volatility, VaR, expected shortfall and drawdown"),
    ("DRIVERS", "Share of risk by stock, and correlations"),
    ("STRESS 2008", "Replay a crash: 2008, COVID, DOTCOM or 2022"),
    ("BACKTEST NORMAL 500", "Test the VaR: HIST or NORMAL, with 250, 500 or 1000 days"),
    ("LOAD DEFENSIVE", "Load a portfolio: EQUAL, DEFENSIVE or GROWTH"),
    ("SET AAPL 25", "Change one weight. Use 0 to remove a stock"),
    ("CONF 95", "Confidence level: 95 or 99"),
    ("PERIOD 5Y", "Period on the RISK screen: FULL, 5Y or 1Y"),
    ("AMOUNT 250000", "Amount invested, in USD"),
    ("RESET", "Go back to the starting view"),
]


def full_weights(preset: str) -> dict[str, float]:
    return {ticker: float(PRESETS[preset].get(ticker, 0)) for ticker in STOCKS}


@dataclass(frozen=True)
class State:
    screen: str = "RISK"
    scenario: str = "2008"
    method: str = "HIST"
    window: int = 500
    confidence: int = 99
    period: str = "FULL"
    amount: int = 100_000
    preset: str = "EQUAL"
    weights: dict[str, float] = field(default_factory=lambda: full_weights("Equal weight"))


class CommandError(ValueError):
    """The message is shown to the user."""


def _choice(value: str, options, name: str) -> str:
    if value not in options:
        raise CommandError(f"{name} must be one of: {', '.join(str(o) for o in options)}")
    return value


def _number(value: str, name: str) -> float:
    try:
        number = float(value.replace(",", ""))
    except ValueError:
        raise CommandError(f"{name} must be a number") from None
    if not 0 <= number <= MAX_AMOUNT:  # also rejects nan
        raise CommandError(f"{name} is out of range")
    return number


def _only(args: list[str], count: int, usage: str) -> None:
    if len(args) != count:
        raise CommandError(f"Usage: {usage}")


def run(text: str, state: State) -> tuple[State, str]:
    """Apply one command. Returns the new state and a short confirmation."""
    words = text.upper().split()
    if not words:
        raise CommandError("Type a command, or HELP")
    name, args = words[0], words[1:]

    if name in ("RISK", "DRIVERS", "HELP"):
        _only(args, 0, name)
        return replace(state, screen=name), f"{name} screen"

    if name == "STRESS":
        if len(args) > 1:
            raise CommandError("Usage: STRESS 2008")
        code = _choice(args[0], SCENARIO_CODES, "Scenario") if args else state.scenario
        return replace(state, screen="STRESS", scenario=code), SCENARIO_CODES[code]

    if name == "BACKTEST":
        method, window = state.method, state.window
        for arg in args:
            if arg in METHOD_CODES:
                method = arg
            elif arg in {str(w) for w in WINDOWS}:
                window = int(arg)
            else:
                raise CommandError("Usage: BACKTEST HIST 500 (HIST or NORMAL; 250, 500 or 1000)")
        return replace(state, screen="BACKTEST", method=method, window=window), f"{method} VaR, {window} days"

    if name == "LOAD":
        _only(args, 1, "LOAD DEFENSIVE")
        code = _choice(args[0], PRESET_CODES, "Portfolio")
        return replace(state, preset=code, weights=full_weights(PRESET_CODES[code])), f"{PRESET_CODES[code]} loaded"

    if name == "SET":
        _only(args, 2, "SET AAPL 25")
        ticker = _choice(args[0], STOCKS, "Stock")
        weight = _number(args[1].rstrip("%"), "Weight")
        if weight > 100:
            raise CommandError("Weight must be between 0 and 100")
        weights = {**state.weights, ticker: weight}
        if sum(w > 0 for w in weights.values()) < MIN_STOCKS:
            raise CommandError(f"Keep at least {MIN_STOCKS} stocks")
        return replace(state, weights=weights, preset="CUSTOM"), f"{ticker} set to {weight:g}"

    if name == "CONF":
        _only(args, 1, "CONF 99")
        level = int(_choice(args[0].rstrip("%"), [str(c) for c in CONFIDENCES], "Confidence"))
        return replace(state, confidence=level), f"Confidence {level}%"

    if name == "PERIOD":
        _only(args, 1, "PERIOD 5Y")
        code = _choice(args[0], PERIOD_CODES, "Period")
        return replace(state, screen="RISK", period=code), f"Period {code}"

    if name == "AMOUNT":
        _only(args, 1, "AMOUNT 250000")
        amount = int(_number(args[0], "Amount"))
        if amount < 1000:
            raise CommandError("Amount must be at least 1,000")
        return replace(state, amount=amount), f"Amount ${amount:,}"

    if name == "RESET":
        _only(args, 0, "RESET")
        return State(), "Back to the start"

    raise CommandError("Unknown command. Type HELP")
