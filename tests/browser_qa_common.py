"""Shared fixtures and report helpers for browser QA. No production writes."""
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import io
import json
from pathlib import Path
import struct
from threading import Thread

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = json.loads((ROOT / "experiments.json").read_text())
BY_SLUG = {e["slug"]: e for e in REGISTRY}
CAPS_JS = """() => ({
    colrv1: typeof CSS !== "undefined" && CSS.supports("font-tech(color-COLRv1)"),
    svg: typeof CSS !== "undefined" && CSS.supports("font-tech(color-SVG)"),
    ios: typeof CSS !== "undefined" && CSS.supports("(-webkit-touch-callout:none)"),
    gecko: /\\bGecko\\/\\d/.test(navigator.userAgent),
    ua: navigator.userAgent,
    platform: navigator.platform
})"""
EDGE_CASES = {
    # Text, expect a visual difference from calt off, explanation.
    "rounder": [("9.996", True, "integer overflow"),
                ("99.999", True, "multi-digit carry"),
                ("-9,996", True, "signed comma decimal"),
                (".995", False, "bare fraction remains literal")],
    "expiry": [("2026-12-30.", True, "terminal punctuation"),
               ("2026-12-30-01", False, "malformed extension"),
               ("2027-02-29", False, "impossible leap date"),
               ("2028-02-29", True, "valid leap date")],
    "wordle": [("CRANE/SLATE ", True, "listed pair"),
               ("XCRANE/SLATE ", False, "longer guess"),
               ("1CRANE/SLATE ", False, "numeric prefix"),
               ("(crane/slate)", True, "lowercase and punctuation")],
    "data-plot": [("bars[20,55,80]", True, "closed bar series"),
                  ("line[10,40,25]", True, "closed sparkline"),
                  ("ring[73]", True, "closed percentage ring"),
                  ("bars[20,55,80", False, "unclosed expression"),
                  ("bars[01]", False, "invalid leading zero"),
                  ("ring[101]", False, "out-of-range value")],
    "snake": [("ddwwaass", True, "listed editable sequence")],
}
# Palette first colour is used by these samples. For colour-technology
# experiments the test records any visual no-op rather than silently
# expecting SVG/gradient support on all engines.
PALETTE_SLUGS = ("vowels", "gradients", "variable-colr", "animated-svg")
MOBILE_SLUGS = ("data-plot", "animated-svg", "gradients", "wordle")


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Resource failures are useful evidence; routine 200s aren't.
        if len(args) > 1 and str(args[1]).startswith(("4", "5")):
            super().log_message(fmt, *args)


@contextmanager
def serve():
    handler = partial(QuietHandler, directory=str(ROOT))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def expected_variant(name, caps):
    """Expected user-visible fallback from capability contract, not app JS."""
    base = "SmartOT-" + name
    if name in ("Gradients", "VariableCOLR"):
        if not caps["colrv1"]:
            message = ("Gradients" if name == "Gradients" else "Variable gradients") + " not supported in your browser"
            return base + "-fallback", message
    if name == "AnimatedSVG":
        original = caps["svg"] and not caps["ios"]
        return (base if original else base+"-fallback"), ("" if original and caps["gecko"] else "Animation not supported in your browser")
    return base, ""


def font_tables(data):
    """Read SFNT directory; compare actual download with matching repo font."""
    if len(data) < 12:
        raise ValueError("truncated font")
    count = struct.unpack_from(">H", data, 4)[0]
    tables = {}
    for i in range(count):
        tag, _, offset, length = struct.unpack_from(">4sIII", data, 12+16*i)
        if offset+length > len(data):
            raise ValueError(f"truncated {tag!r}")
        tables[tag.decode("ascii")] = (offset, length)
    return tables


def font_palette(data):
    tables = font_tables(data)
    if "CPAL" not in tables:
        return []
    p, _ = tables["CPAL"]
    _, count, _, record_count, start = struct.unpack_from(">HHHHI", data, p)
    first = struct.unpack_from(">H", data, p+12)[0]
    if first+count > record_count:
        raise ValueError("CPAL entry outside record array")
    result = []
    for i in range(count):
        b,g,r,a = struct.unpack_from("BBBB", data, p+start+4*(first+i))
        result.append(f"#{r:02x}{g:02x}{b:02x}")
    return result


def compare_png(first, second):
    """Actual pixel delta, excluding alpha; dimensions also report reflow."""
    from PIL import Image, ImageChops
    a = Image.open(io.BytesIO(first)).convert("RGB")
    b = Image.open(io.BytesIO(second)).convert("RGB")
    if a.size != b.size:
        return {"changed": True, "size_changed": True, "sizes": [list(a.size),list(b.size)]}
    diff = ImageChops.difference(a,b)
    # Any channel differing > 3 counts: ignore tiny antialias noise.
    channels = [c.point(lambda p: 255 if p > 3 else 0) for c in diff.split()]
    mask = ImageChops.lighter(ImageChops.lighter(channels[0],channels[1]),channels[2])
    count = mask.histogram()[255]
    return {"changed": count > 5, "pixels": count, "size_changed": False, "sizes": [list(a.size),list(b.size)]}


def assert_ok(condition, message):
    if not condition:
        raise AssertionError(message)


def write_report(directory, report):
    directory.mkdir(parents=True, exist_ok=True)
    (directory/"report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False))
