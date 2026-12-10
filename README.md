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

## Rail-limit alert dictionaries

An upgraded timer records the same rail code when a slot reads exactly at the rail and when it runs past the rail. Auxiliary `at` / `above` marks supply the missing distinction, but only when they match the frame's fleet, recorder, boot generation, sequence and logical slot and arrive after the frame event and before the cutoff. `run` correlates the marks and reports, per fleet, the exact at/above counts it can prove and a closed range for the strictly-above count, including the reading identities that remain unknown or contradictory. `GET /api/dictionaries` lists the dictionaries and their metric keys.

Two new dictionaries join the historical `recorded-code-v1`:

- `rail-limit-fine-v1` reads exact `rail-at` and `rail-above` counts and only admits fleets whose rail readings all carry a non-contradictory mark.
- `rail-limit-merged-v1` reads the exact `rail-at-or-above` total for every fleet with observations.

An issued name fixes the dictionary, scope and results; excluded fleets and their reasons travel with the edition, and restarts or supplementary marks read back the same digest. Out-of-scope fleets and unsupported metrics fail explicitly.

```sh
# Complete evidence: both fleets enter the fine dictionary.
python3 -m railwatch --db /tmp/rw-complete.sqlite configure sample_data/rack-profiles.json
python3 -m railwatch --db /tmp/rw-complete.sqlite ingest sample_data/complete-rail-captures.jsonl
python3 -m railwatch --db /tmp/rw-complete.sqlite run 100 110
python3 -m railwatch --db /tmp/rw-complete.sqlite publish 100 110 shift-fine \
  --dictionary rail-limit-fine-v1
python3 -m railwatch --db /tmp/rw-complete.sqlite open shift-fine north --metric rail-above

# Partial evidence: the south "above" mark is from an older boot, so the fine
# dictionary excludes south while the merged dictionary still covers both fleets.
python3 -m railwatch --db /tmp/rw-partial.sqlite configure sample_data/rack-profiles.json
python3 -m railwatch --db /tmp/rw-partial.sqlite ingest sample_data/rail-captures.jsonl
python3 -m railwatch --db /tmp/rw-partial.sqlite run 100 110
python3 -m railwatch --db /tmp/rw-partial.sqlite publish 100 110 partial-fine \
  --dictionary rail-limit-fine-v1
python3 -m railwatch --db /tmp/rw-partial.sqlite publish 100 110 partial-merged \
  --dictionary rail-limit-merged-v1
python3 -m railwatch --db /tmp/rw-partial.sqlite open partial-merged south \
  --metric rail-at-or-above
```

`scripts/verify_rail_limits.py` runs the full supplement, restart and replay walkthrough in isolated mode: it adds a legal in-window mark for the unproven south reading, restarts the process, confirms the first edition still reads back under its original name and digest, then replays the original messages in different batches and checks the evidence window is unchanged.

```sh
python3 -I scripts/verify_rail_limits.py
```

## Container

`docker compose up --build` starts one app service with the journal on its named volume. The same Python commands run from the project root without the container.
