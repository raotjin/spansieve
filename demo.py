import json
import subprocess
import sys
import tempfile
from pathlib import Path


def build(root):
    spans = [
        {
            "traceId": "a" * 32,
            "spanId": f"{i:016x}",
            "parentSpanId": "1".zfill(16) if i > 1 else "",
            "name": "not for export",
        }
        for i in range(1, 6)
    ]
    batches = [spans[:2], spans[1:]]
    (root / "trace.jsonl").write_text(
        "".join(
            json.dumps({"resourceSpans": [{"scopeSpans": [{"spans": batch}]}]}) + "\n"
            for batch in batches
        )
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        build(root)
        cli = (
            ["spansieve"]
            if "--installed" in sys.argv
            else [
                sys.executable,
                str(Path(__file__).with_name("spansieve.py").resolve()),
            ]
        )
        args = ["trace.jsonl", "--max-children", "3"]
        print("Example: spansieve " + " ".join(args), file=sys.stderr, flush=True)
        result = subprocess.run(
            cli + args, check=False, cwd=root, stdout=subprocess.PIPE, text=True
        )
        if result.returncode != 1:
            raise SystemExit("Unexpected demo exit code: " + str(result.returncode))
        json.loads(result.stdout)
        print(result.stdout, end="")
