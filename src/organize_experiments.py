#!/usr/bin/env python3
"""Classify the playground by purpose and independently audited technology.

Run after merging experiment additions: python src/organize_experiments.py
Use --check in CI to ensure the two registries and README remain consistent.
New experiment names require explicit classification; unknowns fail closed.
"""
import argparse
import json
from pathlib import Path
import re
from collections import Counter

from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
CATEGORIES = {
    "Expressive type": "Gravity Wave Erosion Melt Freeze Burn Sprout Wind Echo Buoyancy Bounce Emphasis HeadingOptical QuoteSlant WhisperShout Urgency Volume Formality QuestionDoubt ReadingLevel Era PathWriter Weather Tide Dream HeavyLight TimeTravel Fireworks",
    "Math & computation": "Math Ratio FracDec BaseConv Variables Spreadsheet Life Brainfuck Sort Quine Carry Equation Circuit",
    "Data & graphics": "Chart Spark Area PercentBar CSVChart DataPlot Data Colour Contrast HashIdenticon Turtle PixelCanvas Apps RemoteControl",
    "Typography & font technology": "Kern Ligature Guides Anatomy FeatureExplorer AxisDemo SelfSpecimen ZWJ Gradients AnimatedSVG VariableCOLR ModeSwitch",
    "Games & puzzles": "FEN Chess Sudoku Wordle TicTacToe Snake Mastermind Minesweeper ConnectFour Battleship LightsOut CapitalQuiz FlagQuiz Hangman Maze Nonogram Tennis Tetris WordSearch Breakout Flappy Runner Platformer MarbleRun",
    "Numbers & conversions": "Rounder Magnitude Autogroup SigFigs Scientific Prefix Dimensions Temp Units Shoes Aspect Paper Pace Tempo Recipe PricePerUnit ScaleBar PriceWeight MagnitudeWeight TemperatureWeight RecipeScale",
    "Writing & proofing": "Lint Proof Mask Redact Legal LocQA Entities Icons Rarity Haiku Highlighter Rewrite LieDetector Memory ApologyMeter",
    "Code & markup": "Syntax Markdown Log Diff SemVer CodeMono Nested",
    "Identifiers & encodings": "Checksum IBAN IPGuard QR Barcode Morse Braille Stego PWStrength",
    "Time & place": "DateTime Moon Timezone Calendar WorldMap Timeline AirportCodes Distance Compass Expiry Timetable PragueMap HistoryYear",
    "Science & reference": "Elements DNA Periodic Medical Allergen Chords ABCMusic Heartbeat Fossil",
    "Reading & languages": "Phonics Vowels Capitals Tracing WordShape Rhyme Spacing Syllable FalseFriends Gender Cases Stress Pronounce Cognates Verbs Minimal Translate Homophones Pinyin Phrasebook LanguageID Typing Accent",
}
CATEGORY_NAMES = [name for members in CATEGORIES.values() for name in members.split()]
COUNTS = Counter(CATEGORY_NAMES)
if any(n != 1 for n in COUNTS.values()) or len(COUNTS) != 188:
    raise ValueError(f"Taxonomy requires 188 distinct names; got {COUNTS}")
CATEGORY = {name: group for group, members in CATEGORIES.items() for name in members.split()}

# Reviewed behaviors, not inferred merely from the presence of GSUB/GPOS.
# State machines explicitly pass intermediate state through glyph substitutions.
STATEFUL = set("""Autogroup AxisDemo Barcode Bounce Brainfuck Burn CapitalQuiz Cases Checksum
 ConnectFour Contrast Data DataPlot Diff DNA Elements Erosion FeatureExplorer Freeze Gradients Gravity Haiku Hangman
 HashIdenticon HeadingOptical Highlighter IBAN Icons IPGuard Kern LanguageID Legal Life
 Magnitude MagnitudeWeight Markdown Mastermind Math Medical Melt Minesweeper PWStrength
 Redact Rounder SemVer SigFigs Snake Stego Syntax TemperatureWeight TicTacToe
 Volume Wave WhisperShout Wind Battleship LightsOut Carry Equation
 Turtle PixelCanvas Nested PathWriter Circuit Rewrite Tennis Tetris WordSearch Wordle Weather Tide Dream Accent TimeTravel Breakout Flappy Runner RemoteControl PragueMap Platformer MarbleRun""".split())
# Deliberate advances, geometry/offsets or positioning demonstrations.
POSITIONING = set("""Spacing Kern Ligature Guides Tracing Autogroup Rounder Gravity Wave
 Melt Wind Echo Buoyancy Bounce HeadingOptical QuoteSlant CodeMono ReadingLevel
 Urgency Formality TemperatureWeight FeatureExplorer SelfSpecimen
 DataPlot PathWriter Equation Carry Turtle PixelCanvas Timetable Nonogram Tennis Tetris WordSearch Breakout Flappy Runner RemoteControl PragueMap Fireworks HistoryYear Platformer MarbleRun""".split())
OUTLINES = set("""Tracing WordShape Mask Redact Chess Morse Braille
 Gravity Wave Melt Freeze Sprout Wind Buoyancy Bounce Erosion
 FeatureExplorer SelfSpecimen ZWJ AxisDemo ModeSwitch PathWriter""".split())
ANNOTATIONS = set("""Morse Braille Guides Kern Ligature Rounder Carry
 Equation PathWriter Turtle PixelCanvas Nested Circuit Timetable Nonogram Tennis Tetris WordSearch Breakout Flappy Runner RemoteControl PragueMap Fireworks HistoryYear Platformer MarbleRun""".split())
CUSTOM_GPOS = {"Equation", "PathWriter"}
TECH_ORDER = (
    "Contextual (calt)", "State machines", "Annotation", "Positioning",
    "Custom GPOS", "Outline variants", "Variable font", "FeatureVariations", "COLR v0",
    "COLR v1", "COLR v0 fallback", "SVG",
)


def font_technologies(path):
    tags = set()
    with TTFont(path, lazy=True) as f:
        if "GSUB" in f and f["GSUB"].table.FeatureList:
            if any(r.FeatureTag == "calt" for r in f["GSUB"].table.FeatureList.FeatureRecord):
                tags.add("Contextual (calt)")
            if getattr(f["GSUB"].table, "FeatureVariations", None):
                tags.add("FeatureVariations")
        if "COLR" in f:
            tags.add(f"COLR v{f['COLR'].version}")
        if "SVG " in f:
            tags.add("SVG")
        if "fvar" in f and f["fvar"].axes:
            tags.add("Variable font")
    return tags


def classify(entry, root=ROOT):
    e = dict(entry)
    name = e["name"]
    if name not in CATEGORY:
        raise ValueError(f"Unclassified experiment: {name}")
    e["group"] = CATEGORY[name]
    asset = root / "fonts-ttf" / f"SmartOT-{name}.ttf"
    if not asset.exists():
        raise FileNotFoundError(asset)
    tags = font_technologies(asset)
    if name == "VariableCOLR":
        # Only Inter base substitutions are present; the experiment uses variable paint.
        tags.discard("Contextual (calt)")
    fallback = asset.with_stem(asset.stem + "-fallback")
    if fallback.exists():
        # A dedicated fallback is not the primary font's colour technology.
        if "COLR v0" in font_technologies(fallback):
            tags.add("COLR v0 fallback")
        else:
            raise ValueError(f"Review unexpected fallback technologies: {fallback}")
    if name in STATEFUL:
        tags.add("State machines")
    if name in POSITIONING:
        tags.add("Positioning")
    if name in CUSTOM_GPOS:
        with TTFont(asset, lazy=True) as f:
            if "GPOS" not in f:
                raise ValueError(f"Expected custom GPOS: {asset}")
        tags.add("Custom GPOS")
    # 'Axis' describes pre-instanced outlines in most existing demos; actual
    # variable fonts are tagged only from fvar, never from that legacy label.
    if e["tech"] == "Annotation" or name in ANNOTATIONS:
        tags.add("Annotation")
    if (e["tech"] == "Axis" and name != "VariableCOLR") or name in OUTLINES:
        tags.add("Outline variants")
    e["technologies"] = [t for t in TECH_ORDER if t in tags]
    if set(e["technologies"]) != tags:
        raise ValueError(f"Review unknown technology {tags-set(TECH_ORDER)}")
    if not e["technologies"]:
        raise ValueError(f"No technology for {name}")
    return e


REGISTRY_PATTERN = re.compile(r"(const EXPERIMENTS = )(\[\n.*?\n\]);", re.S)
GROUP_PATTERN = re.compile(r"(const GROUP_ORDER = )\[[^\n]*\];")
TECH_PATTERN = re.compile(r"(const TECH_ORDER = )\[[^\n]*\];")
README_SECTION = re.compile(r"(?m)^## Experiments \(\d+\)\n(.*?)(?=^## )", re.S)
ROW = re.compile(r"^\| \*\*(.*?)\*\* \|")


def organize_readme(text, entries):
    match = README_SECTION.search(text)
    if not match:
        raise ValueError("README experiment section missing")
    rows = {}
    notes = []
    for line in match[1].splitlines():
        row = ROW.match(line)
        if row:
            name = row[1]
            if name in rows:
                raise ValueError(f"Duplicate README row: {name}")
            rows[name] = line
        elif (line.strip() and not line.startswith("### ")
              and not line.startswith("| Experiment |")
              and not line.startswith("|---")):
            # Preserve meaningful intro prose from the old groups.
            notes.append(line)
    names = {e["name"] for e in entries}
    if set(rows) != names:
        raise ValueError(f"README/registry mismatch: missing {names-set(rows)}, extra {set(rows)-names}")
    lines = [f"## Experiments ({len(entries)})", ""]
    if notes:
        lines.extend(notes + [""])
    for category in CATEGORIES:
        members = [e for e in entries if e["group"] == category]
        if members:
            lines += [f"### {category}", "", "| Experiment | What it does | Try typing |",
                      "|---|---|---|"]
            lines += [rows[e["name"]] for e in members]
            lines.append("")
    return text[:match.start()] + "\n".join(lines) + "\n" + text[match.end():]


def organize(root=ROOT, check=False):
    rp, hp, mp = [root / p for p in ("experiments.json", "index.html", "README.md")]
    entries = json.loads(rp.read_text())
    names = [e["name"] for e in entries]
    if len(set(names)) != len(names):
        raise ValueError("Duplicate experiment names")
    if set(names) - set(CATEGORY):
        raise ValueError(f"Unclassified: {set(names)-set(CATEGORY)}")
    html = hp.read_text()
    match = REGISTRY_PATTERN.search(html)
    if not match or json.loads(match[2]) != entries:
        raise ValueError("Inline and external experiment registries differ")
    updated = [classify(e, root) for e in entries]
    registry = json.dumps(updated, ensure_ascii=False, indent=1) + "\n"
    html = html[:match.start(2)] + registry.rstrip("\n") + html[match.end(2):]
    html, group_count = GROUP_PATTERN.subn(
        lambda m: m[1]+json.dumps(list(CATEGORIES), ensure_ascii=False)+";", html)
    html, tech_count = TECH_PATTERN.subn(
        lambda m: m[1]+json.dumps(list(TECH_ORDER), ensure_ascii=False)+";", html)
    if group_count != 1 or tech_count != 1:
        raise ValueError("Expected one group order and technology order in index.html")
    readme = organize_readme(mp.read_text(), updated)
    for path, content in ((rp, registry), (hp, html), (mp, readme)):
        if check:
            if path.read_text() != content:
                raise ValueError(f"Out of date: {path.name}")
        else:
            path.write_text(content)
    return len(updated)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true", help="check without writing files")
    args = p.parse_args()
    print(f"Organized {organize(check=args.check)} experiments")
