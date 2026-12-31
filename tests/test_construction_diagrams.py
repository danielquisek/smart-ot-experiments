"""Audit visual inspection assets against the exact released fonts."""
import hashlib
import json
import re
from pathlib import Path
import unittest
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "construction"


class DiagramTests(unittest.TestCase):
    def test_layer_captions_distinguish_partial_and_complete_stacks(self):
        manifest = json.loads((OUT / "manifest.json").read_text())
        partial = 0
        complete = 0
        for m in manifest:
            if len(m["layers"]) <= 1 or m["slug"] == "pixelcanvas":
                continue
            with self.subTest(slug=m["slug"]):
                tree = ET.parse(OUT / f'{m["slug"]}.svg').getroot()
                texts = [node.text or "" for node in tree.iter("{http://www.w3.org/2000/svg}text")]
                headers = [re.match(r"(\d+) of (\d+) layers in ", t) for t in texts]
                counts = [match.groups() for match in headers if match]
                self.assertEqual(len(counts), 1)
                shown, total = map(int, counts[0])
                self.assertEqual(shown, len(m["layers"]))
                self.assertLessEqual(shown, total)
                if shown < total:
                    partial += 1
                    self.assertIn(f"Selected layers shown in place. The finished glyph uses all {total} layers.", texts)
                    self.assertFalse(any("Combine them to obtain" in t for t in texts))
                else:
                    complete += 1
                    self.assertIn("Individual layers shown in their original relative positions. Combine them to obtain the alternate above.", texts)
        self.assertGreater(partial, 0)
        self.assertGreater(complete, 0)

    def test_complete_source_verified_assets(self):
        rows = json.loads((ROOT / "experiments.json").read_text())
        manifest = json.loads((OUT / "manifest.json").read_text())
        by_slug = {e["slug"]: e for e in manifest}
        self.assertEqual(len(by_slug), len(manifest))
        self.assertEqual(set(by_slug), {e["slug"] for e in rows})
        self.assertEqual({p.stem for p in OUT.glob("*.svg")}, set(by_slug))
        for row in rows:
            slug = row["slug"]
            with self.subTest(slug=slug):
                m = by_slug[slug]
                asset = ROOT / "fonts" / m["font"]
                self.assertEqual(m["font"], f"SmartOT-{row['name']}.woff2")
                self.assertEqual(hashlib.sha256(asset.read_bytes()).hexdigest(), m["font_sha256"])
                tree = ET.parse(OUT / f"{slug}.svg").getroot()
                self.assertEqual(tree.get("viewBox"), "0 0 1600 900")
                self.assertTrue(m["input_glyphs"] and m["output_glyphs"])
                self.assertTrue(m["cards"])
                ids = {x.get("id") for x in tree.iter() if x.get("id")}
                for node in tree.iter():
                    ref = node.get("{http://www.w3.org/1999/xlink}href")
                    if ref: self.assertIn(ref[1:], ids)
        calendar = by_slug["calendar"]
        self.assertEqual([x["glyph"] for x in calendar["cards"]],
                         ["two.cal202601", "two.cal202802", "two.cal203512"])
        self.assertEqual(calendar["layers"],
                         ["two", "cal.wknd202601", "cal.grid202601", "cal.days202601"])
        self.assertEqual(len(by_slug["pixelcanvas"]["cards"]), 4)
        self.assertEqual([x["axes"]["wght"] for x in by_slug["variable-colr"]["cards"]], [100,400,900])
        self.assertEqual([x["axes"]["MODE"] for x in by_slug["mode-switch"]["cards"]], [0,1,2])


if __name__ == "__main__":
    unittest.main()
