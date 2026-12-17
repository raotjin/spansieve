import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import demo


class TestCLI(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        demo.build(self.root)

    def cli(self, *args, status=0):
        result = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).with_name("spansieve.py").resolve()),
                *args,
            ],
            check=False,
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(result.returncode, status, result.stderr + result.stdout)
        if status == 2:
            self.assertNotIn("Traceback", result.stderr)
            return result.stderr
        return json.loads(result.stdout)

    def test_duplicates_and_privacy(self):
        data = self.cli("trace.jsonl")
        self.assertEqual((data["unique_spans"], data["duplicates"]), (5, 1))
        self.assertNotIn("not for export", str(data))

    def test_fanout(self):
        row = self.cli("trace.jsonl", "--max-children", "3", status=1)["ranked"][0]
        self.assertEqual(row["max_direct_children"], 4)
        self.assertEqual(row["parent_id"], "1".zfill(16))

    def test_trace_limit(self):
        self.assertEqual(
            self.cli("trace.jsonl", "--max-spans", "4", status=1)["over_budget"], 1
        )

    def test_missing_trace(self):
        (self.root / "bad").write_text("{}")
        self.cli("bad", status=2)

    def test_bad_arguments(self):
        self.cli(status=2)

    def test_root_count(self):
        doc = {
            "resourceSpans": [
                {
                    "scopeSpans": [
                        {
                            "spans": [
                                {"traceId": "a" * 32, "spanId": digit * 16}
                                for digit in "123"
                            ]
                        }
                    ]
                }
            ]
        }
        (self.root / "roots").write_text(json.dumps(doc))
        result = self.cli("roots", "--max-children", "1")
        self.assertEqual(result["ranked"][0]["max_direct_children"], 0)
