import argparse
import json
import re
import sqlite3
from contextlib import closing


def valid(value, n):
    if (
        not isinstance(value, str)
        or not re.fullmatch(f"[a-fA-F0-9]{{{n}}}", value)
        or int(value, 16) == 0
    ):
        raise ValueError(f"expected a nonzero {n}-digit hex ID")
    return value.lower()


def spans(path):
    with open(path, "rb") as f:
        line = 0
        while raw := f.readline(16 * 1024**2 + 1):
            line += 1
            if len(raw) > 16 * 1024**2:
                raise ValueError(f"line {line} exceeds 16 MiB")
            if not raw.strip():
                continue
            doc = json.loads(raw)
            for resource in doc["resourceSpans"]:
                for scope in resource["scopeSpans"]:
                    for item in scope["spans"]:
                        parent = item.get("parentSpanId", "")
                        parent = "" if parent in ("", "0" * 16) else valid(parent, 16)
                        yield (
                            valid(item["traceId"], 32),
                            valid(item["spanId"], 16),
                            parent,
                        )


def run(args):
    if min(args.max_spans, args.max_children, args.top) < 1:
        raise ValueError("budgets and top must be positive")
    with closing(sqlite3.connect("")) as conn:
        conn.execute("PRAGMA cache_size=-4096")
        conn.execute(
            "CREATE TABLE obs(t TEXT,s TEXT,p TEXT,PRIMARY KEY(t,s)) WITHOUT ROWID"
        )
        conn.execute(
            "CREATE TABLE rollup(t TEXT PRIMARY KEY,n INTEGER,fan INTEGER,leader TEXT)"
        )
        total = 0
        for trace, span, parent in spans(args.file):
            conn.execute(
                "INSERT OR IGNORE INTO obs VALUES(?,?,?)", (trace, span, parent)
            )
            total += 1
        if not total:
            raise ValueError("no spans to inspect")
        conn.execute("CREATE INDEX grouped ON obs(t,p)")
        conn.execute("""
            WITH parents AS (
                SELECT t,p,count(*) AS n FROM obs GROUP BY t,p
            ), ranked AS (
                SELECT t,p,sum(n) OVER (PARTITION BY t) AS total,
                       CASE WHEN p='' THEN 0 ELSE n END AS fan,
                       row_number() OVER (PARTITION BY t ORDER BY CASE WHEN p='' THEN 0 ELSE n END DESC, p) AS rank
                FROM parents
            )
            INSERT INTO rollup SELECT t,total,fan,p FROM ranked WHERE rank=1
        """)
        count, unique = conn.execute("SELECT count(*),sum(n) FROM rollup").fetchone()
        params = args.max_spans, args.max_children
        exceeded = conn.execute(
            "SELECT count(*) FROM rollup WHERE n>? OR fan>?", params
        ).fetchone()[0]
        rows = conn.execute(
            """
            SELECT t,n,fan,leader FROM rollup
            ORDER BY (n>? OR fan>?) DESC, n DESC, fan DESC, t LIMIT ?
        """,
            (*params, args.top),
        )
        ranked = [
            {
                "trace_id": t,
                "spans": n,
                "max_direct_children": f,
                "parent_id": p or None,
                "over_budget": n > args.max_spans or f > args.max_children,
            }
            for t, n, f, p in rows
        ]
    return {
        "traces": count,
        "unique_spans": unique,
        "duplicates": total - unique,
        "over_budget": exceeded,
        "ranked": ranked,
    }, bool(exceeded)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Spot trace fan-out and heavy parents in local OTLP files."
    )
    parser.add_argument("--version", action="version", version="spansieve 0.1.0")
    parser.add_argument("--compact", action="store_true", help="emit single-line JSON")
    parser.add_argument("file", help="OTLP JSON Lines traces export")
    parser.add_argument("--max-spans", type=int, default=1000)
    parser.add_argument("--max-children", type=int, default=100)
    parser.add_argument("--top", type=int, default=10)
    args = parser.parse_args(argv)
    try:
        data, flagged = run(args)
        print(json.dumps(data, indent=None if args.compact else 2, allow_nan=False))
        return 1 if flagged else 0
    except (
        ValueError,
        KeyError,
        TypeError,
        IndexError,
        AttributeError,
        OSError,
        OverflowError,
        RecursionError,
        sqlite3.Error,
    ) as exc:
        parser.error(
            str(exc)
            if isinstance(exc, (ValueError, OSError))
            else "invalid input structure: " + type(exc).__name__
        )


if __name__ == "__main__":
    raise SystemExit(main())
