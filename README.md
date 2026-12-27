# Risk Terminal

A terminal-style dashboard for portfolio risk, stress tests and VaR backtesting.

Most risk dashboards stop at a number: "you should not lose more than X". I built this one to ask the next question: **was that number any good?**

Build a portfolio of 5 to 10 US stocks. The terminal measures its risk, replays it through four market crashes, then checks how often real losses went beyond the estimate.

https://github.com/user-attachments/assets/12883be3-7ae7-40d1-8525-5563be9225dd

## What I found

With an equal-weight portfolio of all 10 stocks and a 99% Value at Risk (VaR):

| VaR method | Days it should have failed | Days it failed |
|---|---|---|
| Based on past returns | 58 | **91** |
| Assuming a normal distribution | 58 | **146** |

- **The normal distribution underestimates extreme days.** It failed 2.5 times as often as it should have.
- **Failures come together.** 19 of the 91 fell in 2008 alone, when about 3 would be expected in a year. VaR was least reliable when it mattered most.
- **It reacts late.** On 16 March 2020 the portfolio lost 10.8%, against a VaR of 3.3%.

These results use 500 days of history for each estimate and prices from 1998 to 2022.

**In the video, I test the Defensive portfolio instead.** Its historical VaR failed 73 times against 58 expected, which only just passes the Kupiec test (p = 0.055). The normal version failed 111 times and does not pass. So the same VaR method can look fine on one portfolio and fail on another.

## What it does

| Screen | What it shows |
|---|---|
| `RISK` | Volatility, 1-day VaR, expected shortfall and maximum drawdown |
| `DRIVERS` | Each stock's share of the risk against its share of the money, and correlations |
| `STRESS` | The 2008 crisis, the Covid crash, the dot-com crash and the 2022 rate shock, against the S&P 500 |
| `BACKTEST` | Every VaR breach, breaches by year, and a Kupiec test of whether the gap could be chance |

## Use the command line

Type a command, or click. Every button runs the same commands, and the session log keeps track.

| Command | What it does |
|---|---|
| `STRESS 2008` | Replay a crash: `2008`, `COVID`, `DOTCOM` or `2022` |
| `BACKTEST NORMAL 500` | Test the VaR: `HIST` or `NORMAL`, with 250, 500 or 1000 days |
| `LOAD DEFENSIVE` | Load a portfolio: `EQUAL`, `DEFENSIVE` or `GROWTH` |
| `SET AAPL 25` | Change one weight. Use 0 to remove a stock |
| `CONF 95` | Confidence level: 95 or 99 |
| `PERIOD 5Y` | Period on the risk screen: `FULL`, `5Y` or `1Y` |
| `AMOUNT 250000` | Amount invested, in USD |
| `RESET`, `HELP` | Start again, or list every command |

## The measures in plain English

| Measure | Question it answers |
|---|---|
| Volatility | How much does the value usually move? |
| Value at Risk (VaR) | What daily loss is exceeded on only 1% (or 5%) of days? |
| Expected shortfall | When a loss does go beyond VaR, how bad is it on average? |
| Maximum drawdown | What was the worst fall from a peak? |
| Kupiec test | Is the number of VaR breaches too far from what was expected to be luck? |

## Design choices

- **No looking ahead.** Each day's VaR uses only the days before it. A test changes one day's return and checks that its VaR stays the same.
- **Static data.** Prices are saved in a CSV, so the results can be reproduced and the app needs no API key or live feed.
- **Checked against known events.** The tests compare the saved S&P 500 data with its published falls, such as 56.8% in 2008 and 33.9% in the Covid crash.
- **One path for every action.** Typed commands and clicks go through the same tested code in [`risk/commands.py`](risk/commands.py).
- **Formulas are separate from the interface.** They are all in [`risk/measures.py`](risk/measures.py).

## Run it

You need **Python 3.10 or later**. Check your version first:

```bash
python3 --version
```

Then:

```bash
git clone https://github.com/ilyas-lam/portfolio-risk-dashboard.git
cd portfolio-risk-dashboard
python3 -m venv .venv
source .venv/bin/activate # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

The app opens at `http://localhost:8501`.

To run the tests:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest
```

### Common problems

| Message | Fix |
|---|---|
| `No matching distribution found` | Your Python may be too old, which is common with the version Apple provides on macOS. Install a newer one from [python.org](https://www.python.org/downloads/), open a new terminal, delete the `.venv` folder and start again from `python3 -m venv .venv`. |
| `command not found: python` or `streamlit` | The virtual environment is not active. Run `source .venv/bin/activate` from the project folder. |
| `python3` is not recognised on Windows | Use `py` instead of `python3`. |

## Known limits

- The data ends in December 2022, so this shows a method, not today's risk.
- These 10 companies all survived and most did well. A portfolio chosen in 1998 would not have had that hindsight, so real risk was probably higher.
- A 99% VaR from a short window rests on only a few extreme days. That alone causes some extra breaches, especially with 250 days.
- VaR and drawdown assume the weights are reset every day at no cost. The stress test instead buys once and holds.
- The stress dates follow the S&P 500's peak and low, so your portfolio's own worst day may differ.
- The S&P 500 figures leave out dividends, while the stock prices include them.
- Past crashes do not show what the next one will look like.

## Project structure

```
app.py Streamlit interface
risk/ Data loading, formulas, charts and commands
data/ Saved prices and their source
docs/ Demo video
tests/ Tests
```

## About

This is an educational project, not investment advice. It is not affiliated with any company mentioned. Price data comes from [skfolio's sample datasets](data/README.md).

[MIT License](LICENSE)
