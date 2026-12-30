#!/usr/bin/env python3
"""Build every experiment font (TTF + WOFF2) from base/SmartOT-Base.ttf.

Usage: python3 src/build_all.py [--only slug,slug]
Requires: fonttools (with brotli for WOFF2).
"""
import argparse, os, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXPERIMENTS = [
    ("phonics", "Phonics"),
    ("vowels", "Vowels"),
    ("capitals", "Capitals"),
    ("tracing", "Tracing"),
    ("wordshape", "WordShape"),
    ("rhyme", "Rhyme"),
    ("spacing", "Spacing"),
    ("syllable", "Syllable"),
    ("falsefriends", "FalseFriends"),
    ("gender", "Gender"),
    ("cases", "Cases"),
    ("stress", "Stress"),
    ("pronounce", "Pronounce"),
    ("cognates", "Cognates"),
    ("verbs", "Verbs"),
    ("minimal", "Minimal"),
    ("translate", "Translate"),
    ("circuit", "Circuit"),
    ("timetable", "Timetable"),
    ("nonogram", "Nonogram"),
    ("tennis", "Tennis"),
    ("tetris", "Tetris"),
    ("word-search", "WordSearch"),
    ("math", "Math"),
    ("rewrite", "Rewrite"),
    ("carry", "Carry"),
    ("equation", "Equation"),
    ("rounder", "Rounder"),
    ("magnitude", "Magnitude"),
    ("autogroup", "Autogroup"),
    ("sigfigs", "SigFigs"),
    ("scientific", "Scientific"),
    ("prefix", "Prefix"),
    ("fracdec", "FracDec"),
    ("ratio", "Ratio"),
    ("percentbar", "PercentBar"),
    ("baseconv", "BaseConv"),
    ("checksum", "Checksum"),
    ("dimensions", "Dimensions"),
    ("variables", "Variables"),
    ("chart", "Chart"),
    ("spark", "Spark"),
    ("area", "Area"),
    ("temp", "Temp"),
    ("lint", "Lint"),
    ("proof", "Proof"),
    ("mask", "Mask"),
    ("data", "Data"),
    ("redact", "Redact"),
    ("legal", "Legal"),
    ("locqa", "LocQA"),
    ("iban", "IBAN"),
    ("medical", "Medical"),
    ("chess", "Chess"),
    ("datetime", "DateTime"),
    ("units", "Units"),
    ("typing", "Typing"),
    ("pwstrength", "PWStrength"),
    ("colourconv", "Colour"),
    ("nested", "Nested"),
    ("syntax", "Syntax"),
    ("markdown", "Markdown"),
    ("log", "Log"),
    ("diff", "Diff"),
    ("semver", "SemVer"),
    ("ipguard", "IPGuard"),
    ("elements", "Elements"),
    ("dna", "DNA"),
    ("morse", "Morse"),
    ("braille", "Braille"),
    ("moon", "Moon"),
    ("shoes", "Shoes"),
    ("aspect", "Aspect"),
    ("paper", "Paper"),
    ("pace", "Pace"),
    ("tempo", "Tempo"),
    ("recipe", "Recipe"),
    ("timezone", "Timezone"),
    ("allergen", "Allergen"),
    ("expiry", "Expiry"),
    ("homophones", "Homophones"),
    ("pinyin", "Pinyin"),
    ("chords", "Chords"),
    ("kern", "Kern"),
    ("ligature", "Ligature"),
    ("guides", "Guides"),
    ("contrast", "Contrast"),
    ("emphasis", "Emphasis"),
    ("magnitude-weight", "MagnitudeWeight"),
    ("heading-optical", "HeadingOptical"),
    ("quote-slant", "QuoteSlant"),
    ("whisper-shout", "WhisperShout"),
    ("code-mono", "CodeMono"),
    ("spreadsheet", "Spreadsheet"),
    ("qr", "QR"),
    ("barcode", "Barcode"),
    ("calendar", "Calendar"),
    ("fen", "FEN"),
    ("abc-music", "ABCMusic"),
    ("sudoku", "Sudoku"),
    ("wordle", "Wordle"),
    ("csvchart", "CSVChart"),
    ("data-plot", "DataPlot"),
    ("pixelcanvas", "PixelCanvas"),
    ("worldmap", "WorldMap"),
    ("timeline", "Timeline"),
    ("periodic", "Periodic"),
    ("phrasebook", "Phrasebook"),
    ("selfspecimen", "SelfSpecimen"),
    ("urgency", "Urgency"),
    ("volume", "Volume"),
    ("era", "Era"),
    ("price-weight", "PriceWeight"),
    ("question-doubt", "QuestionDoubt"),
    ("formality", "Formality"),
    ("reading-level", "ReadingLevel"),
    ("temperature-weight", "TemperatureWeight"),
    ("price-per-unit", "PricePerUnit"),
    ("scale-bar", "ScaleBar"),
    ("life", "Life"),
    ("brainfuck", "Brainfuck"),
    ("haiku", "Haiku"),
    ("stego", "Stego"),
    ("gravity", "Gravity"),
    ("pathwriter", "PathWriter"),
    ("wave", "Wave"),
    ("erosion", "Erosion"),
    ("turtle", "Turtle"),
    ("maze", "Maze"),
    ("sort", "Sort"),
    ("melt", "Melt"),
    ("freeze", "Freeze"),
    ("burn", "Burn"),
    ("sprout", "Sprout"),
    ("wind", "Wind"),
    ("echo", "Echo"),
    ("buoyancy", "Buoyancy"),
    ("bounce", "Bounce"),
    ("highlighter", "Highlighter"),
    ("entities", "Entities"),
    ("icons", "Icons"),
    ("gradients", "Gradients"),
    ("anatomy", "Anatomy"),
    ("feature-explorer", "FeatureExplorer"),
    ("mode-switch", "ModeSwitch"),
    ("axis-demo", "AxisDemo"),
    ("zwj", "ZWJ"),
    ("animated-svg", "AnimatedSVG"),
    ("variable-colr", "VariableCOLR"),
    ("hash-identicon", "HashIdenticon"),
    ("tic-tac-toe", "TicTacToe"),
    ("snake", "Snake"),
    ("quine", "Quine"),
    ("rarity", "Rarity"),
    ("language-id", "LanguageID"),
    ("capital-quiz", "CapitalQuiz"),
    ("flag-quiz", "FlagQuiz"),
    ("airport-codes", "AirportCodes"),
    ("distance", "Distance"),
    ("compass", "Compass"),
    ("hangman", "Hangman"),
    ("mastermind", "Mastermind"),
    ("minesweeper", "Minesweeper"),
    ("connect-four", "ConnectFour"),
    ("battleship", "Battleship"),
    ("lights-out", "LightsOut"),
]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    args = ap.parse_args()
    only = set(args.only.split(",")) if args.only else None
    os.makedirs(os.path.join(ROOT, "fonts"), exist_ok=True)
    os.makedirs(os.path.join(ROOT, "fonts-ttf"), exist_ok=True)
    from fontTools.ttLib import TTFont
    for slug, name in EXPERIMENTS:
        if only and slug not in only:
            continue
        ttf = os.path.join(ROOT, "fonts-ttf", f"SmartOT-{name}.ttf")
        script = os.path.join(ROOT, "experiments", slug, f"build_{slug}.py")
        print(f"== {slug}", flush=True)
        subprocess.run([sys.executable, script, "--out", ttf], check=True)
        f = TTFont(ttf)
        f.flavor = "woff2"
        f.save(os.path.join(ROOT, "fonts", f"SmartOT-{name}.woff2"))
        # Some builders also emit a COLRv0-only fallback file
        # (AnimatedSVG, VariableCOLR, Gradients) for Safari/iOS.
        fallback_ttf = ttf.replace(".ttf", "-fallback.ttf")
        if os.path.exists(fallback_ttf):
            fb = TTFont(fallback_ttf)
            fb.flavor = "woff2"
            fb.save(os.path.join(
                ROOT, "fonts", f"SmartOT-{name}-fallback.woff2"))
    print("done")

if __name__ == "__main__":
    main()
