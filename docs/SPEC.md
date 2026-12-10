# Recorder and panel interfaces

The recorder registry contains arrays `profiles` and `assignments`. A profile sets `name`, `family`, `revision`, `rail`, `tick_ns` and `slots`. An assignment maps `fleet`, `recorder` and `profile` over `[start, stop)` with optional open stop. Install a registry before writing captures.

## Capture file

Write JSON Lines containing `kind` and `data`. `frame` payloads have `fleet`, `recorder`, `boot`, `seq`, `event`, `received`, `profile`, `codes`, `stride` and `used`. Logical slot `i` reads physical address `i * stride`. `bit` payloads carry the same origin fields, plus `slot`, `mark` (`at` or `above`) and `received`. The recorder journal accepts out-of-order deliveries.

A window accepts `start`, `stop`, `cutoff` and optional `fleets`. Event membership is half-open and the receipt cutoff is exclusive. The default CLI cutoff is the stop. A report includes capture coverage and per-fleet recorded `counts`, `rail_slots`, `samples`, `p50_code` and `p95_code`. Missing observations give null quantiles. Counter codes are emitted in the recorder's tick space.

## HTTP

| Method and path | Input | Output |
|---|---|---|
| POST /api/registry | Registry document | Registry digest |
| POST /api/captures | Array of capture envelopes | Ingest counts |
| POST /api/window | Window document | Collection coverage and fleet distributions |
| POST /api/publish | `name` and `window` | Edition scope, dictionary and digest |
| GET /api/edition | `name` | Edition index |
| GET /api/open | `name`, `fleet`, optional `key` | Metric in the stored edition |

The recorded-code dictionary has `distribution`, `display-bounds`, `rail-share` and `recorded-shape`. `rail-share` counts slots whose recorded code reaches the recorder rail. `recorded-shape` returns exact rational moments and modes in code space.

`GET /api/status` shows journal occupancy. `GET /api/editions` accepts an optional `starts` prefix and `limit`. `POST /api/compare` takes `older`, `newer`, optional `fleet` and optional `limit`. When a fleet is supplied, the endpoint compares the code counts in the two stored editions. The `code-blocks` metric groups recorded codes in half-open ranges of width eight with a clipped terminal block.

Use `trace north timer new 1` to inspect physical slots and auxiliary messages for one origin. An origin can have auxiliary messages with no corresponding frame. Use `export shift-a --fleet north` to emit stored counts in CSV. Empty fleets appear as an explicit row with no code and zero samples.
