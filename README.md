# Railwatch

Railwatch records duration codes from GPU inference timers. Operators can compare fleets in an event window and reopen the recorded-code report used on shift.

## Run locally with Python 3.11

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m railwatch demo
PYTHONPATH=src python3 -m railwatch bench --size 2048
PYTHONPATH=src python3 -m railwatch fuzz --rounds 12
```

## Keep a local journal

```sh
export PYTHONPATH=src
python3 -m railwatch --db /tmp/railwatch.sqlite configure sample_data/rack-profiles.json
python3 -m railwatch --db /tmp/railwatch.sqlite ingest sample_data/rail-captures.jsonl
python3 -m railwatch --db /tmp/railwatch.sqlite run 100 110
python3 -m railwatch --db /tmp/railwatch.sqlite publish 100 110 shift-a
python3 -m railwatch --db /tmp/railwatch.sqlite open shift-a north --metric rail-share
python3 -m railwatch --db /tmp/railwatch.sqlite serve
```

See `docs/SPEC.md` for recorder envelopes, issuance and available metrics. `GET /routes` returns the HTTP route catalog.

## Container

`docker compose up --build` starts one app service with the journal on its named volume. The same Python commands run from the project root without the container.
