# Recorder and panel interfaces

The recorder registry contains arrays `profiles` and `assignments`. A profile sets `name`, `family`, `revision`, `rail`, `tick_ns` and `slots`. An assignment maps `fleet`, `recorder` and `profile` over `[start, stop)` with optional open stop. Install a registry before writing captures.

## Capture file

Write JSON Lines containing `kind` and `data`. `frame` payloads have `fleet`, `recorder`, `boot`, `seq`, `event`, `received`, `profile`, `codes`, `stride` and `used`. Logical slot `i` reads physical address `i * stride`. `bit` payloads carry the same origin fields, plus `slot`, `mark` (`at` or `above`) and `received`. The recorder journal accepts out-of-order deliveries.

A window accepts `start`, `stop`, `cutoff` and optional `fleets`. Event membership is half-open and the receipt cutoff is exclusive. The default CLI cutoff is the stop. A report includes capture coverage and per-fleet recorded `counts`, `rail_slots`, `samples`, `p50_code` and `p95_code`. Missing observations give null quantiles. Counter codes are emitted in the recorder's tick space.

## Rail-limit evidence and dictionaries

Upgraded timers write the same rail code for a reading that lands exactly on the rail and one that runs past it, so the recorded code alone cannot separate the two. Auxiliary `bit` messages disambiguate each rail-code reading. A mark is only evidence when it joins a frame on the same fleet, recorder, boot generation, frame sequence and active logical slot, and is received after that frame's event and before the report cutoff. `at` proves the reading equals the rail; `above` proves it strictly exceeds the rail. A reading that carries both marks is contradictory and proves neither. A rail-code reading without a usable mark stays unknown. Marks aimed at a slot whose code is below the rail prove nothing. Repeated deliveries collapse onto the same reading key, so reordering or re-batching the input never changes the evidence.

The `run` preview adds `limit_evidence` per fleet: the proven `at_count` and `above_count`, the `unknown_count` and `contradicted_count`, the delivery totals, the offending reading identities, and a closed `strict_above_range` whose minimum is the proven `above` count and whose maximum also admits the unresolved rail readings. Fleets without observations are listed explicitly. The `dictionaries` block states, for each limit dictionary, which fleets currently have enough evidence and why the rest are excluded.

A panel loads one timing dictionary per round and shares its alert and comparison semantics for the whole round.

| Dictionary | Metrics | Inclusion rule |
|---|---|---|
| `rail-limit-fine-v1` | `rail-at`, `rail-above` | Every rail-code reading has a non-contradictory `at`/`above` mark |
| `rail-limit-merged-v1` | `rail-at-or-above` | The fleet produced observations; the total is the recorded rail-code count |
| `recorded-code-v1` | `distribution`, `display-bounds`, `code-blocks`, `recorded-shape`, `rail-share` | Historical recorded-code dictionary; all assigned fleets |

A fleet that fails a dictionary's evidence rule is kept out of that edition's scope and returned in `excluded` with a machine-readable reason (`no-observations` or `unresolved-rail-marks`) and a human-readable detail. Operators receive only results the dictionary can actually read; later rounds may re-collect missing marks and issue a new edition under a new name. Publishing a dictionary whose scope would be empty fails. Opening an out-of-scope fleet or a metric the dictionary does not carry fails with an explicit error. An issued name fixes the dictionary, scope and result: later deliveries, supplementary marks and process restarts read back the same name and digest.

`GET /api/dictionaries` returns the dictionary catalog and each dictionary's metric keys.

## HTTP

| Method and path | Input | Output |
|---|---|---|
| POST /api/registry | Registry document | Registry digest |
| POST /api/captures | Array of capture envelopes | Ingest counts |
| POST /api/window | Window document | Collection coverage, fleet distributions and limit evidence |
| POST /api/publish | `name`, `window`, optional `dictionary` | Edition scope, dictionary, exclusions and digest |
| GET /api/edition | `name` | Edition index |
| GET /api/open | `name`, `fleet`, optional `key` | Metric in the stored edition |
| GET /api/dictionaries | none | Dictionary catalog with metric keys |

The recorded-code dictionary has `distribution`, `display-bounds`, `rail-share` and `recorded-shape`. `rail-share` counts slots whose recorded code reaches the recorder rail. `recorded-shape` returns exact rational moments and modes in code space.

`GET /api/status` shows journal occupancy. `GET /api/editions` accepts an optional `starts` prefix and `limit`. `POST /api/compare` takes `older`, `newer`, optional `fleet` and optional `limit`. When a fleet is supplied, the endpoint compares the code counts in the two stored editions. The `code-blocks` metric groups recorded codes in half-open ranges of width eight with a clipped terminal block.

Use `trace north timer new 1` to inspect physical slots and auxiliary messages for one origin. An origin can have auxiliary messages with no corresponding frame. Use `export shift-a --fleet north` to emit stored counts in CSV. Empty fleets appear as an explicit row with no code and zero samples.
