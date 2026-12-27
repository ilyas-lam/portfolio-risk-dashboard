"""Runs the whole interface without a browser."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from risk.data import PRESETS, SCENARIOS

APP = str(Path(__file__).parent.parent / "app.py")


def run():
    app = AppTest.from_file(APP, default_timeout=60).run()
    assert not app.exception
    return app


@pytest.mark.parametrize("preset", PRESETS)
def test_every_portfolio_works(preset):
    app = run()
    app.sidebar.selectbox[0].set_value(preset).run()
    assert not app.exception


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_every_scenario_works(scenario):
    app = run()
    app.main.selectbox[0].set_value(scenario).run()
    assert not app.exception


def test_every_setting_works():
    app = run()
    app.sidebar.radio[0].set_value(0.95).run()
    for radio, value in ((0, "Last year of data"), (1, "normal"), (2, 1000)):
        app.main.radio[radio].set_value(value).run()
        assert not app.exception
