import csv
import json
import tempfile
import unittest
from pathlib import Path

import build_list
from snapshots import capture, changes


class Snapshots(unittest.TestCase):
    def test_diff(self):
        old = capture([dict(dot_number="1"), dict(dot_number="2")], {})
        new = capture([dict(dot_number="2", truck_units="10"), dict(dot_number="3")], {})
        self.assertEqual(changes(old, new), {"entered": ["3"], "left": ["1"],
                                            "changed": {"2": ["truck_units"]}})

    def test_filters(self):
        with self.assertRaises(ValueError):
            changes(capture([], {"state": "GA"}), capture([], {"state": "FL"}))

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            capture([dict(dot_number="1")]*2, {})

    def test_demo(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "demo.csv"
            build_list.main(["--demo", "--snapshot-dir", temp, "--out", str(output), "--explain"])
            with output.open(encoding="utf-8-sig") as stream:
                people = list(csv.DictReader(stream))
            self.assertEqual(len(people), 3)
            self.assertIn("Surname", people[0]["rank_reason"])
            self.assertIn("Review", people[-1]["rank_reason"])
            file = next(Path(temp).glob("*.snapshot.json"))
            data = json.loads(file.read_text())
            self.assertNotIn("Jamie", file.read_text())
            self.assertNotIn("email_address", file.read_text())
            data["fleets"]["demo-2"]["truck_units"] = "15"
            file.write_text(json.dumps(data))
            build_list.main(["--demo", "--since", str(file), "--out", str(output)])
            with output.open(encoding="utf-8-sig") as stream:
                self.assertEqual([r["dot_number"] for r in csv.DictReader(stream)], ["demo-2"])
