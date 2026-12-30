#!/usr/bin/env python3
"""Migrate existing legacy TTF and WOFF2 assets without rebuilding GSUB.

Only fonts missing both base GPOS and GDEF are changed. This is equivalent
to the shared build-finalization pass, without regenerating the experiment's
substitution rules, outlines, hinting, colours or variable data. Existing
GPOS/GDEF fonts (e.g. DataPlot and VariableCOLR) are skipped.

Run with --output-dir for isolated QA; --write overwrites repo assets only
after serializing/validating both the TTF and WOFF2 for each font.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import io
import os
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.ttLib.sfnt import SFNTWriter
from smartot_layout import repair_published_layout

ROOT = Path(__file__).resolve().parents[1]
MUTABLE = {"GPOS", "GDEF", "OS/2", "hmtx", "hhea", "head"}


def repair(source, base_path, ttf_only=False, refresh_existing=False):
    with TTFont(source, recalcBBoxes=False, recalcTimestamp=False) as font:
        original_order = font.getGlyphOrder()
        original = {tag: font.reader[tag] for tag in font.reader.keys()}
        with TTFont(base_path) as base:
            if not repair_published_layout(font, base, refresh_existing):
                return None
        # The only changed outlines' sidebearings have changed; recompute
        # hhea's aggregate metrics. No outline geometry is changed.
        font["hhea"].recalc(font)
        # Compile only the changed tables; asking TTFont to save every
        # table would reserialize the GSUB loaded for alias discovery.
        # Large precompiled state machines (e.g. ConnectFour) can then
        # encounter offset overflow in another fontTools version despite
        # being valid on disk. Keep their existing raw bytes throughout.
        tables = dict(original)
        for tag in ("GPOS", "GDEF", "hmtx", "hhea", "OS/2", "head"):
            tables[tag] = font.getTableData(tag)
        out = io.BytesIO()
        writer = SFNTWriter(out, len(tables), font.sfntVersion)
        for tag, data in tables.items():
            writer[tag] = data
        writer.close()
    ttf = out.getvalue()
    with TTFont(io.BytesIO(ttf)) as verified:
        assert verified.getGlyphOrder() == original_order
        assert {"GPOS", "GDEF"}.issubset(verified.keys())
        for tag, data in original.items():
            if tag not in MUTABLE:
                assert verified.reader[tag] == data, tag
        # Force decompilation before committing bytes so malformed offsets
        # or glyph IDs do not get silently saved in a lazy table.
        verified["GPOS"].ensureDecompiled()
        verified["GDEF"].ensureDecompiled()
        if ttf_only:
            return ttf, None
    # Export from a *fresh lazy reader* after validation, so the GPOS
    # and other tables just decompiled for QA are not needlessly compiled
    # again. WOFF2's normal outline/metric transforms remain supported.
    woff = io.BytesIO()
    with TTFont(io.BytesIO(ttf), lazy=True, recalcBBoxes=False,
                recalcTimestamp=False) as compressed:
        compressed.flavor = "woff2"
        compressed.save(woff)
    with TTFont(woff) as check:
        assert check.getGlyphOrder() == original_order
        assert {"GPOS", "GDEF"}.issubset(check.keys())
        assert check.reader["GSUB"] == original["GSUB"]
    return ttf, woff.getvalue()


def atomic_save(path, data):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def _process_asset(job):
    source, output, ttf_only, refresh = job
    name = source.stem.removeprefix("SmartOT-")
    result = repair(source, ROOT / "base" / "SmartOT-Base.ttf", ttf_only, refresh)
    if result is None:
        return name, None, None
    ttf, woff = result
    atomic_save(output / "fonts-ttf" / source.name, ttf)
    if woff is not None:
        atomic_save(output / "fonts" / (source.stem + ".woff2"), woff)
    return name, len(ttf), len(woff) if woff is not None else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--write", action="store_true")
    target.add_argument("--output-dir", type=Path)
    parser.add_argument("--only", help="Comma-separated font names, without SmartOT-")
    parser.add_argument("--exclude", help="Comma-separated font names, without SmartOT-")
    parser.add_argument("--refresh-existing", help="Comma-separated known-equivalent GPOS/GDEF fonts to extend with neutral aliases")
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--ttf-only", action="store_true", help="Isolated TTF-only smoke-test output (not --write)")
    args = parser.parse_args()
    if args.ttf_only and args.write:
        parser.error("--ttf-only is for isolated QA only")
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    output = ROOT if args.write else args.output_dir
    for folder in ("fonts", "fonts-ttf"):
        (output / folder).mkdir(parents=True, exist_ok=True)
    only = set(args.only.split(",")) if args.only else None
    exclude = set(args.exclude.split(",")) if args.exclude else set()
    refresh = set(args.refresh_existing.split(",")) if args.refresh_existing else set()
    jobs = []
    for src in sorted((ROOT / "fonts-ttf").glob("SmartOT-*.ttf")):
        name = src.stem.removeprefix("SmartOT-")
        if (only and name not in only) or name in exclude:
            continue
        jobs.append((src, output, args.ttf_only, name in refresh))
    changed = skipped = 0

    def report(results):
        nonlocal changed, skipped
        for name, ttf_len, woff_len in results:
            if ttf_len is None:
                skipped += 1
                print(f"{name}: already has GPOS/GDEF; skipped (or no neutral aliases to refresh)", flush=True)
            else:
                changed += 1
                desc = f"{ttf_len} bytes TTF"
                if woff_len is not None:
                    desc += f", {woff_len} bytes WOFF2"
                print(f"{name}: {desc}", flush=True)

    if args.jobs == 1:
        report(map(_process_asset, jobs))
    else:
        with ProcessPoolExecutor(max_workers=args.jobs) as executor:
            report(executor.map(_process_asset, jobs))
    print(f"Changed {changed} fonts, skipped {skipped} with existing layout tables.")


if __name__ == "__main__":
    main()
