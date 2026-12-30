"""Registry taxonomy and technology verification (without modifying assets)."""
import json
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import organize_experiments as taxonomy


class TaxonomyTests(unittest.TestCase):
    def setUp(self):
        self.entries = json.loads((ROOT / "experiments.json").read_text())

    def test_exact_taxonomy_and_unique_categories(self):
        self.assertEqual(len(taxonomy.CATEGORY_NAMES), 160)
        self.assertEqual(len(set(taxonomy.CATEGORY_NAMES)), 160)
        self.assertEqual(len(set(e["name"] for e in self.entries)), len(self.entries))
        self.assertEqual(len(set(e["slug"] for e in self.entries)), len(self.entries))
        # During independent integrations the registry is the original 152
        # or contains a subset of the seven approved additions.
        self.assertTrue(152 <= len(self.entries) <= 160)
        for e in self.entries:
            self.assertEqual(e["group"], taxonomy.CATEGORY[e["name"]])
            self.assertIsInstance(e["tech"], str)
            self.assertEqual(len(set(e["technologies"])), len(e["technologies"]))
        self.assertEqual(taxonomy.CATEGORY["Carry"], "Math & computation")
        self.assertEqual(taxonomy.CATEGORY["PathWriter"], "Expressive type")
        with self.assertRaisesRegex(ValueError, "Unclassified"):
            taxonomy.classify({"name": "Unreviewed"})

    def test_generated_files_current_and_actual_features(self):
        self.assertEqual(taxonomy.organize(check=True), len(self.entries))
        by_name = {e["name"]: e for e in self.entries}
        def tags(name): return set(by_name[name]["technologies"])
        self.assertIn("Variable font", tags("VariableCOLR"))
        self.assertNotIn("Variable font", tags("AxisDemo"))
        self.assertIn("Outline variants", tags("AxisDemo"))
        self.assertIn("SVG", tags("AnimatedSVG"))
        self.assertIn("COLR v1", tags("Gradients"))
        self.assertIn("COLR v0 fallback", tags("Gradients"))
        self.assertNotIn("COLR v0", tags("Gradients"))
        self.assertNotIn("Positioning", tags("Phonics"))
        self.assertNotIn("Custom GPOS", tags("Phonics"))
        for name in ("Equation", "PathWriter"):
            if name in by_name:
                self.assertIn("Positioning", tags(name))
                self.assertIn("Custom GPOS", tags(name))

    def test_readme_preserves_original_rows_and_prose(self):
        readme = (ROOT / "README.md").read_text()
        match = taxonomy.README_SECTION.search(readme)
        self.assertIsNotNone(match)
        self.assertEqual(len(re.findall(r"^\| \*\*(.*?)\*\* \|", match[1], re.M)), len(self.entries))
        groups = re.findall(r"^### (.+)$", match[1], re.M)
        self.assertEqual(groups, list(taxonomy.CATEGORIES))
        self.assertEqual(taxonomy.organize_readme(readme, self.entries), readme)
        self.assertIn("Stretching the technology: interpreters, automata, physics and materials in a font.", match[1])
        tiny = "Before\n## Experiments (1)\n\n### Old\n\nUseful note.\n\n| Experiment | What it does | Try typing |\n|---|---|---|\n| **Math** | original desc | `7+5` |\n\n## After\nOriginal text.\n"
        result = taxonomy.organize_readme(tiny, [{"name":"Math", "group":"Math & computation"}])
        self.assertIn("| **Math** | original desc | `7+5` |", result)
        self.assertIn("Useful note.", result)
        self.assertTrue(result.endswith("## After\nOriginal text.\n"))


if __name__ == "__main__":
    unittest.main()
