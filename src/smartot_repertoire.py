"""Conservative encoded alphabet support for script-independent experiments."""
import unicodedata as ud


def cased_letters(font, scripts=("LATIN", "GREEK", "CYRILLIC"), case=None):
    """Return unique encoded cased-letter glyphs actually present in font.

    Excludes marks, unencoded ligatures, emoji, symbols and unsupported
    complex-script segmentation rather than inventing support. Includes
    precomposed accented forms; the original font's cmap remains intact.
    """
    categories={"lower":("Ll",),"upper":("Lu","Lt"),None:("Ll","Lu","Lt")}[case]
    chars=[]
    seen=set()
    for cp,glyph in sorted(font.getBestCmap().items()):
        ch=chr(cp)
        name=ud.name(ch,"")
        if (glyph not in seen and ud.category(ch) in categories
                and any(script in name for script in scripts)):
            chars.append(ch)
            seen.add(glyph)
    return "".join(chars)

def practical_latin(font):
    """Common European and Vietnamese Latin when many states bound size.

    Basic Latin, Latin-1, Extended-A, Romanian comma-below and Vietnamese
    precomposed vowels; all entries still originate in the actual cmap.
    """
    return "".join(ch for ch in cased_letters(font,scripts=("LATIN",))
                   if ord(ch)<=0x017F or 0x0218<=ord(ch)<=0x021B
                   or 0x1EA0<=ord(ch)<=0x1EFF)
