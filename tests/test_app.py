"""Runs the whole interface without a browser."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).parent.parent / "app.py")


def start():
    app = AppTest.from_file(APP, default_timeout=60).run()
    assert not app.exception
    return app


def type_command(app, text):
    app.text_input(key="typed").set_value(text).run()
    assert not app.exception
    return app.session_state["state"]


def page(app):
    return " ".join(str(element.proto.body) for element in app.get("html"))


@pytest.mark.parametrize("command, expected", [
    ("RISK", "Maximum drawdown"),
    ("PERIOD 1Y", "Maximum drawdown"),
    ("DRIVERS", "TOP RISK"),
    ("STRESS 2008", "-$42,146"),
    ("STRESS COVID", "-33.9%"),
    ("STRESS DOTCOM", "-49.1%"),
    ("STRESS 2022", "-25.4%"),
    ("BACKTEST HIST 500", ">91<"),
    ("BACKTEST NORMAL 500", ">146<"),
    ("HELP", "WHAT IT DOES"),
])
def test_every_screen(command, expected):
    app = start()
    type_command(app, command)
    assert expected in page(app)


def test_commands_build_on_each_other():
    app = start()
    type_command(app, "LOAD DEFENSIVE")
    type_command(app, "SET AAPL 15")
    state = type_command(app, "STRESS 2008")
    assert state.weights["AAPL"] == 15 and state.weights["JNJ"] == 25 and state.screen == "STRESS"
    assert "scaled to 100%" in page(app)


def test_mistakes_are_explained_and_change_nothing():
    app = start()
    before = app.session_state["state"]
    assert type_command(app, "BUY <b>AAPL</b>") == before
    assert "Unknown command" in page(app) and "&lt;B&gt;" in page(app)


def test_the_command_box_is_cleared():
    app = start()
    type_command(app, "HELP")
    assert app.text_input(key="typed").value == ""
