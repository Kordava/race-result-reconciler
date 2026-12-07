"""Check race reconciliation and deadlines through the executable replay command."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipapp

ROOT = Path(__file__).resolve().parents[1]


class RaceTest(unittest.TestCase):
    """Use independent event streams to verify order, isolation, and time boundaries."""

    def replay(self, rows):
        """Install the zipapp and reconcile a temporary CSV file."""
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            app, source = home / "races", home / "events.csv"
            zipapp.create_archive(ROOT / "src", app, interpreter=sys.executable)
            source.write_text("second,race,source,value\n" + "\n".join(rows) + "\n")
            result = subprocess.check_output([app, source, "--wait", "4"],
                                             cwd=home, text=True, timeout=5)
        return json.loads(result)

    def test_arrival_order(self):
        """Produce identical completed records when source arrivals are reversed."""
        expected = [{"race": "A", "complete": True, "missing": [],
                     "timer_ms": 489, "judge": "clear", "finalized_at_second": 1}]
        self.assertEqual(self.replay(["0,A,timer,489", "1,A,judge,clear"]), expected)
        self.assertEqual(self.replay(["0,A,judge,clear", "1,A,timer,489"]), expected)

    def test_parallel_races_and_exact_deadline(self):
        """Close a race at its deadline while retaining another race's own result."""
        result = self.replay(["0,A,timer,489", "1,B,judge,clear", "2,B,timer,700",
                              "4,A,judge,too-late", "5,A,timer,490", "6,C,judge,ok"])
        self.assertEqual(result, [
            {"race": "B", "complete": True, "missing": [], "timer_ms": 700, "judge": "clear", "finalized_at_second": 2},
            {"race": "A", "complete": False, "missing": ["judge"], "timer_ms": 489, "judge": None, "finalized_at_second": 4},
            {"race": "C", "complete": False, "missing": ["timer"], "timer_ms": None, "judge": "ok", "finalized_at_second": 10},
        ])
