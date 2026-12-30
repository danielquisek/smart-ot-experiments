"""Preserve base positioning when an experiment recompiles GSUB.

Identity, same-advance composites used as substitution outputs borrow
positioning from their source glyph. Reviewed typographic demonstration
variants (Kern, Guides, Ligature, ModeSwitch, Nested) borrow positioning
because their artwork overlays the original letter. Carry likewise keeps
its original operand digit and baseline metrics. Other artwork,
width-changing twins, annotations, and transformed outlines are not treated
as geometrically neutral.
"""
from collections import defaultdict
import io
from copy import copy
from fontTools.ttLib.tables import otTables as ot
from fontTools.otlLib.maxContextCalc import maxCtxFont


def remember_base_layout(font):
    # feaLib's default build removes layout tables absent from the feature
    # source. Keep their original objects before building experiment GSUB;
    # neither the feature builder nor the drawing helpers mutate those tables.
    font._smartot_base_layout = {
        tag: font[tag] for tag in ("GPOS", "GDEF") if tag in font
    }
    font._smartot_base_metrics = dict(font["hmtx"].metrics)


def _substitution_outputs(font):
    out = set()
    if "GSUB" not in font:
        return out
    table = font["GSUB"].table
    if not table.LookupList:
        return out
    for lookup in table.LookupList.Lookup:
        for st in lookup.SubTable:
            st = getattr(st, "ExtSubTable", st)
            for value in getattr(st, "mapping", {}).values():
                out.update(value if isinstance(value, (list, tuple)) else [value])
            for value in getattr(st, "alternates", {}).values():
                out.update(value)
            for ligatures in getattr(st, "ligatures", {}).values():
                out.update(lig.LigGlyph for lig in ligatures)
            out.update(getattr(st, "Substitute", []))
    return out


def _is_positioning_demo(name, src, components):
    extra = [c.glyphName for c in components if c.glyphName != src]
    if name in {f"{src}.kern{role}" for role in "LRB"}:
        return all(g.startswith((f"{src}.kernbar", f"{src}.kerntick")) for g in extra)
    if name == f"{src}.guide":
        return all(g.startswith("guide.line") for g in extra)
    # These expressive overlays retain the original ink, origin and
    # advance. Only their separate decorative artwork is positioned
    # above/below it. Keep the known source's original Inter spacing;
    # never broaden this to arbitrary composites or transformed outlines.
    if name == f"{src}.echo":
        return extra == [f"{src}.e1", f"{src}.e2"]
    for stage in range(1,8):
        if name == f"{src}.f{stage}":
            return extra == [f"{src}.sp{stage}"]
    for stage in range(6):
        if name == f"{src}.b{stage}e":
            return extra == [f"{src}.spark{stage}"]
    for stage in range(3):
        if name == f"{src}.spr{stage}":
            return extra == [f"{src}.shoot{stage}", f"{src}.root{stage}"]
    if name == f"{src}.nestError":
        # The extra underline indicates a parse error; it never replaces
        # the bracket outline or changes its advance.
        return extra == [f"{src}.nestErrorBar"]
    # ModeSwitch overlays mark the original outline and its metrics.
    # No contour, origin or advance of the original letter is moved.
    if name == f"{src}.modeconstruction":
        return all(g in {f"{src}.mode.{kind}" for kind in ("handle","on","off")} for g in extra)
    if name == f"{src}.modemetrics":
        return all(g in {f"{src}.mode.{kind}" for kind in ("guide","positive","negative","labels")} for g in extra)
    if name in {f"{src}.lig{role}" for role in "LMR"}:
        return all(g.startswith((f"{src}.ligbar", f"{src}.ligtick")) for g in extra)
    digits = ("zero", "one", "two", "three", "four", "five",
              "six", "seven", "eight", "nine")
    if src in digits and name.startswith(f"carry.b{digits.index(src)}.r"):
        # Carry keeps the exact operand outline; only the separate answer
        # row and carry badge are added, outside its baseline.
        b = digits.index(src)
        return all(g.startswith(f"carry.answer{b}.") or
                   g in (f"carry.mark{b}", f"carry.overflow{b}") for g in extra)
    return False


def _neutral_aliases(font):
    original = font._smartot_base_metrics
    glyf = font["glyf"]
    metrics = font["hmtx"].metrics
    aliases = defaultdict(list)
    for name in sorted(_substitution_outputs(font) - original.keys()):
        if name not in glyf:
            continue
        glyph = glyf[name]
        if not glyph.isComposite() or not glyph.components:
            continue
        base = [c for c in glyph.components if c.glyphName in original]
        if len(base) != 1:
            continue
        c = base[0]
        src = c.glyphName
        if (getattr(c, "x", None) != 0 or getattr(c, "y", None) != 0
                or hasattr(c, "transform") or metrics[src] != original[src]
                or metrics[name][0] != metrics[src][0]):
            continue
        if len(glyph.components) == 1:
            # The ink outline and advance are the same as the base glyph.
            # An LSB of zero would move its monochrome rendering left in
            # FreeType; keep exactly the source sidebearing.
            metrics[name] = metrics[src]
        elif _is_positioning_demo(name, src, glyph.components):
            # Kern/Guides explicitly illustrate original font positioning;
            # Ligature's aligned annotation also keeps the original letter.
            # Only these reviewed decorations may borrow base positioning,
            # and their LSB must account for the added artwork.
            if not hasattr(glyph, "xMin"):
                glyph.recalcBounds(glyf)
            metrics[name] = (metrics[src][0], glyph.xMin)
        else:
            continue
        aliases[src].append(name)
    return aliases


def _extend_classdef(classdef, aliases):
    if classdef is None:
        return
    for glyph, cls in list(classdef.classDefs.items()):
        for alias in aliases.get(glyph, ()):
            classdef.classDefs[alias] = cls


def _expand_coverage(coverage, aliases, gid, records=None):
    if records is None:
        coverage.glyphs = sorted(
            {a for g in coverage.glyphs
             for a in (g, *aliases.get(g, ()))}, key=gid.__getitem__)
        return
    assert len(coverage.glyphs) == len(records)
    pairs = sorted(((a, record) for g, record in zip(coverage.glyphs, records)
                    for a in (g, *aliases.get(g, ()))),
                   key=lambda item: gid[item[0]])
    coverage.glyphs = [g for g, _ in pairs]
    records[:] = [record for _, record in pairs]


def _expand_pairpos1(st, aliases, gid):
    """Expand explicit pairs, splitting into bounded disjoint subtables.

    Format 1 matches only listed pairs, not all glyphs in the first
    coverage. Splitting it preserves the lookup's fallthrough to a later
    class-pair subtable. All aliases of a source first glyph share one
    PairSet; avoid the quadratic Python object allocation of duplicating
    pair records across every first alias. Size limits avoid overflowing
    16-bit offsets even in state-heavy experiments. The base Inter font
    has simple XAdvance-only pairs; other formats are left untouched rather
    than guessing at their device/variation-table binary size.
    """
    if st.ValueFormat1 != 4 or st.ValueFormat2 != 0:
        return [st]
    out, chunk, size = [], [], 16

    def flush():
        nonlocal chunk, size
        if not chunk:
            return
        table = copy(st)
        table.Coverage = copy(st.Coverage)
        chunk.sort(key=lambda item: gid[item[0]])
        table.Coverage.glyphs = [g for g, _ in chunk]
        table.PairSet = [ps for _, ps in chunk]
        table.PairSetCount = len(chunk)
        out.append(table)
        chunk, size = [], 16

    for first, src_ps in zip(st.Coverage.glyphs, st.PairSet):
        records = []
        for record in src_ps.PairValueRecord:
            records.append(record)
            for alias in aliases.get(record.SecondGlyph, ()):
                changed = copy(record)
                changed.SecondGlyph = alias
                records.append(changed)
        records.sort(key=lambda r: gid[r.SecondGlyph])
        firsts = [first, *aliases.get(first, ())]
        # Each pair record is four bytes (GID, XAdvance). Split a
        # very large PairSet into disjoint second-glyph slices; a missed
        # pair in one slice falls through to the next within this lookup.
        for start in range(0, len(records), 9500):
            piece = records[start:start + 9500]
            ps = copy(src_ps)
            ps.PairValueRecord = piece
            ps.PairValueCount = len(piece)
            for i in range(0, len(firsts), 1800):
                fg = firsts[i:i+1800]
                cost = 2 + 4 * len(piece) + 4 * len(fg)
                # The estimated size includes both coverage and pair
                # offset arrays (4 bytes per first glyph). Leave 12K+
                # slack below the 64K OpenType offset limit.
                if size + cost > 52000:
                    flush()
                chunk.extend((g, ps) for g in fg)
                size += cost
                # Repeated first glyphs across different PairSet slices
                # cannot appear in the same coverage table.
                if len(records) > 9500:
                    flush()
    flush()
    return out or [st]


def _expand_position(st, aliases, gid):
    if isinstance(st, ot.SinglePos):
        _expand_coverage(st.Coverage, aliases, gid,
                         st.Value if st.Format == 2 else None)
        if st.Format == 2:
            st.ValueCount = len(st.Value)
    elif isinstance(st, ot.PairPos):
        if st.Format == 1:
            return _expand_pairpos1(st, aliases, gid)
        if st.Format == 2:
            _expand_coverage(st.Coverage, aliases, gid)
            _extend_classdef(st.ClassDef1, aliases)
            _extend_classdef(st.ClassDef2, aliases)
    elif isinstance(st, ot.MarkBasePos):
        _expand_coverage(st.BaseCoverage, aliases, gid, st.BaseArray.BaseRecord)
        _expand_coverage(st.MarkCoverage, aliases, gid, st.MarkArray.MarkRecord)
        st.BaseArray.BaseCount = len(st.BaseArray.BaseRecord)
        st.MarkArray.MarkCount = len(st.MarkArray.MarkRecord)
    elif isinstance(st, ot.MarkMarkPos):
        _expand_coverage(st.Mark1Coverage, aliases, gid, st.Mark1Array.MarkRecord)
        _expand_coverage(st.Mark2Coverage, aliases, gid, st.Mark2Array.Mark2Record)
        st.Mark1Array.MarkCount = len(st.Mark1Array.MarkRecord)
        st.Mark2Array.Mark2Count = len(st.Mark2Array.Mark2Record)
    return [st]


def restore_base_layout(font):
    """Restore base GPOS/GDEF destroyed by calt-only compilation.

    Current experiment feature sources define GSUB only, not GPOS/GDEF.
    If a future builder defines its own positioning table, leave that
    table alone. Avoid dropping a custom GDEF table and avoid reapplying
    expansion if the font is renamed twice.
    """
    saved = getattr(font, "_smartot_base_layout", None)
    if saved is None:
        return
    del font._smartot_base_layout
    aliases = _neutral_aliases(font)
    gid = font.getReverseGlyphMap()
    for tag in ("GPOS", "GDEF"):
        if tag in saved and tag not in font:
            font[tag] = saved[tag]
    if aliases and "GPOS" in saved and font.get("GPOS") is saved["GPOS"]:
        gpos = font["GPOS"].table
        if gpos.LookupList:
            for lookup in gpos.LookupList.Lookup:
                tables = []
                for st in lookup.SubTable:
                    if isinstance(st, ot.ExtensionPos):
                        for inner in _expand_position(st.ExtSubTable, aliases, gid):
                            ext = copy(st)
                            ext.ExtSubTable = inner
                            tables.append(ext)
                    else:
                        tables.extend(_expand_position(st, aliases, gid))
                lookup.SubTable = tables
                lookup.SubTableCount = len(tables)
    if aliases and "GDEF" in saved and font.get("GDEF") is saved["GDEF"]:
        gdef = font["GDEF"].table
        _extend_classdef(gdef.GlyphClassDef, aliases)
        _extend_classdef(getattr(gdef, "MarkAttachClassDef", None), aliases)
        sets = getattr(gdef, "MarkGlyphSetsDef", None)
        if sets is not None:
            for coverage in sets.Coverage:
                _expand_coverage(coverage, aliases, gid)
    if "OS/2" in font:
        font["OS/2"].usMaxContext = maxCtxFont(font)
    del font._smartot_base_metrics
    return sum(map(len, aliases.values()))


def _layout_xml(font, tag):
    out = io.BytesIO()
    font.saveXML(out, tables=[tag])
    return out.getvalue()


def repair_published_layout(font, base, refresh_existing=False):
    """Apply the same preservation pass to a legacy, already-built font.

    Refuse to guess how to merge existing positioning tables or a different
    source repertoire. Explicit refresh is allowed only if both existing
    tables are semantically identical to the base (e.g. a recent targeted
    GSUB-only fix). The release's glyph order stays unchanged, and the
    existing experiment GSUB and drawing tables are left intact.
    """
    has_layout = "GPOS" in font and "GDEF" in font
    if "GPOS" in font or "GDEF" in font:
        if not has_layout:
            raise ValueError("Font has only one of GPOS/GDEF; review manually")
        if not refresh_existing:
            return False
    order = base.getGlyphOrder()
    if (font["head"].unitsPerEm != base["head"].unitsPerEm
            or font.getGlyphOrder()[:len(order)] != order):
        raise ValueError("Font is not built from expected base glyph order/UPM")
    if has_layout:
        for tag in ("GPOS", "GDEF"):
            if _layout_xml(font, tag) != _layout_xml(base, tag):
                raise ValueError(f"{tag} already differs from base; do not overwrite")
    remember_base_layout(base)
    font._smartot_base_layout = base._smartot_base_layout
    font._smartot_base_metrics = base._smartot_base_metrics
    if has_layout:
        # Known-equivalent existing tables: substitute fresh originals so
        # the alias extension below can start from exactly the base table.
        for tag in ("GPOS", "GDEF"):
            font[tag] = font._smartot_base_layout[tag]
    alias_count = restore_base_layout(font)
    return not has_layout or bool(alias_count)
