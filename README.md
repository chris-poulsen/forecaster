<img src="app/static/logo.svg" alt="" width="72">

# forecaster

Estimates what upcoming public events, such as storms, shutdowns or policy changes, would mean for an organization's demand.

It answers two questions separately:

1. **How likely is the event?** Taken from a prediction market.
2. **What would it do?** Estimated from what followed similar events in the past.

> **Status:** early. The app shows public data and saves forecasts of SNAP households, the unemployment rate, unemployment claims and personal income by state, using simple methods tested on past months. Estimating what an event would do still runs on synthetic data only, so nothing yet shows that it works on real events.

## Try it

You need Python 3.11 or later.

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

python -m forecaster.demo      # example forecast and backtest
pytest                         # tests
python -m forecaster.pull      # download the public data
pip install -r app/requirements.txt
streamlit run app/streamlit_app.py   # explore the data
```

## How it works

| Folder in `src/forecaster` | What it does |
| --- | --- |
| `markets` | Supplies event probabilities. Each prediction market gets its own connector. |
| `events` | Finds past events of the same type, close in severity and place. |
| `outcomes` | Defines the weekly demand table and hides anything not yet published on a given date. |
| `series` | Holds every data series in one shared format, whatever its source or frequency. |
| `impact` | Compares demand after similar events with a seasonal baseline, giving a likely range. |
| `backtest` | Replays past events and months in order and compares the forecasts with simple ones. |
| `method` | Tests simple forecasting methods on a series' past and picks one, with a range. |
| `forecasts` | Saves each forecast under an ID. |
| `scenarios` | Suggests what-ifs, sized by past figures. |
| `stories` | Groups related events into stories with phases. |

The event backtest forecasts each event using only data published before the week it began. The method is worth using only if it beats the seasonal baseline on events it has not seen.

## Documentation

The app has a **Take a tour** button, and [the tour](docs/tour.md) can also be read on its own.

Start with the [user guide](docs/user-guide.md). Architecture, data sources, project history and past decisions are in [`docs/`](docs/README.md). Planned work is in [Issues](https://github.com/chris-poulsen/forecaster/issues).

## Known limits

- Events that overlap in the same region are not separated, so their effects would be mixed together.
- The range comes from a handful of similar events and does not account for all uncertainty, so expect it to be too narrow.
- Expected change assumes that nothing happens to demand if the event does not occur.

## Data rules

This repository is public. Do not commit credentials, client records, an organization's private data, or market data whose terms forbid sharing it. Check a market's data terms before adding a connector, because some prohibit machine-learning use without permission.

## License

MIT
