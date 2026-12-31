"""Non-developer font construction notes belong to every experiment."""
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ConstructionNotesTests(unittest.TestCase):
    def test_complete_unique_notes_and_registry_sync(self):
        registry = json.loads((ROOT / "experiments.json").read_text())
        html = (ROOT / "index.html").read_text()
        embedded = re.search(r"const EXPERIMENTS = (\[\n.*?\n\]);", html, re.S)
        self.assertIsNotNone(embedded)
        self.assertEqual(json.loads(embedded[1]), registry)
        notes = [entry["construction"] for entry in registry]
        self.assertEqual(len(notes), len(set(notes)))
        for entry in registry:
            with self.subTest(entry=entry["slug"]):
                self.assertGreaterEqual(len(entry["construction"].split()), 20)
                self.assertNotEqual(entry["construction"], entry["how"])
                self.assertTrue((ROOT / "experiments" / entry["slug"] / f"build_{entry['slug']}.py").is_file())


if __name__ == "__main__":
    unittest.main()
