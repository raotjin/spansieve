# spansieve

Spot trace fan-out and heavy parents in local OTLP files.

```sh
spansieve traces.jsonl --max-spans 1000 --max-children 80 --top 20
```

Combines batches in any order, keeps the first observation per `(traceId, spanId)` and reports the busiest non-root parent. Roots themselves do not inflate fan-out. Temporary SQLite storage holds IDs and counters only. Results prioritize over-budget traces, then total span count. Report identifiers can be sensitive.

## Quick start

Python 3.11+ with no runtime dependencies. From this folder, use a virtual environment if installing. The demo creates synthetic inputs in a temporary directory, runs the real CLI and cleans up.

```sh
python demo.py
python spansieve.py --help
python -m pip install .
spansieve --version
```

## Scope and exit codes

Exit 1 when any trace exceeds either budget, otherwise 0. Standard hex IDs, one compact OTLP JSON document per line (16 MiB maximum per line). No protobuf, compressed input, live collector or root-cause inference. Disk space scales with unique spans. Unobserved parents still count when their children identify them. Large incident-scale loads not benchmarked. Use `--compact` for JSON Lines pipelines. Exit 2 means invalid input or usage. Review filenames or other identifiers before sharing output.

## Why this exists

[Collector #46642, March 2026](https://github.com/open-telemetry/opentelemetry-collector-contrib/issues/46642) reports oversized traces and runaway collections. A diagnostic step before adding Collector filters: group direct children per parent in a disk-backed pass over [JSON Lines exports](https://opentelemetry.io/docs/specs/otel/protocol/file-exporter/), without exporting payloads.

## Development

```sh
python -m unittest -v
python demo.py --installed
```

The latter runs the installed command from a clean working directory. CI uses Linux, Windows and macOS. MIT licensed.

