#!/usr/bin/env python3
# Render the UI fonts into small glyph atlases (.tgf) the goggles read with no
# font engine. Run after changing sizes or glyphs; the outputs are committed:
#   python3 device/lib/ui/font/gen_font.py
# Needs Pillow. Latin: Atkinson Hyperlegible (SIL OFL 1.1, see OFL.txt).
# CJK subset: Noto Sans SC (or system CJK fallback), extracted from goggles UI strings.
#
# .tgf, little-endian:
#   "TGF1", u16 size_px, u16 line_h, u16 ascent, u16 count, u32 reserved
#   count x { u32 codepoint, u16 w, u16 h, i16 xoff, i16 yoff, u16 advance, u16 0, u32 offset }
#   8-bit coverage rows of every glyph (offset is relative to the end of the table)
# xoff/yoff place the glyph box relative to the pen position at the top of the line.
import os
import struct
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
# face -> (file, variable-font instance or None)
FACES = {"regular": ("AtkinsonHyperlegible-Regular.ttf", None), "bold": ("AtkinsonHyperlegible-Bold.ttf", None),
         "mono": ("AtkinsonHyperlegibleMono.ttf", b"Regular")}
# name -> (face, size in px)
FONTS = {"body": ("regular", 34), "strong": ("bold", 34), "small": ("regular", 26), "title": ("bold", 52),
         "mono": ("mono", 26)}
EXTRA = "·…–—‹›°×"
CJK_PUNCT = "，。：！？、（）“”‘’【】《》"
BASE_CHARS = set(chr(c) for c in range(32, 127)) | set(EXTRA)

# Goggles-side files scanned for CJK characters so the .tgf subset stays compact.
SCAN_PATHS = [
    REPO / "device/lib/ui/draw.c",
    REPO / "device/core/settings/settings.c",
    REPO / "device/core/display/mod.json",
    REPO / "device/core/settings/mod.json",
    REPO / "mods/background/mod.json",
    REPO / "mods/keep_awake/mod.json",
    REPO / "mods/osd_fonts/mod.json",
    REPO / "mods/pcdisplay/mod.json",
    REPO / "mods/pcdisplay/bridge/pcdisplay_bridge.c",
    REPO / "mods/sounds/mod.json",
]

CJK_CANDIDATES = {
    "regular": [
        os.environ.get("TG_CJK_FONT_REGULAR", ""),
        r"C:\Windows\Fonts\NotoSansSC-VF.ttf",
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
    ],
    "bold": [
        os.environ.get("TG_CJK_FONT_BOLD", ""),
        r"C:\Windows\Fonts\NotoSansSC-VF.ttf",
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
    ],
    "mono": [
        os.environ.get("TG_CJK_FONT_REGULAR", ""),
        r"C:\Windows\Fonts\NotoSansSC-VF.ttf",
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    ],
}


def load_cjk_font(face: str, px: int):
    for p in CJK_CANDIDATES[face]:
        if not p or not Path(p).is_file():
            continue
        f = ImageFont.truetype(p, px)
        if p.lower().endswith("-vf.ttf"):
            try:
                f.set_variation_by_name(b"Bold" if face == "bold" else b"Regular")
            except Exception:
                pass
        return f
    return None


TITLE_SCAN_PATHS = [
    REPO / "device/core/display/mod.json",
    REPO / "device/core/settings/mod.json",
    REPO / "mods/background/mod.json",
    REPO / "mods/keep_awake/mod.json",
    REPO / "mods/osd_fonts/mod.json",
    REPO / "mods/pcdisplay/mod.json",
    REPO / "mods/pcdisplay/bridge/pcdisplay_bridge.c",
    REPO / "mods/sounds/mod.json",
]
TITLE_EXTRA_CJK = "主页应用设置日志系统正在重启停止模组关闭"


def collect_cjk_chars(paths: list[Path], extra: str = CJK_PUNCT) -> set[str]:
    chars = set(extra)
    for p in paths:
        if not p.is_file():
            continue
        text = p.read_text(encoding="utf-8", errors="ignore")
        for ch in text:
            cp = ord(ch)
            if (0x4E00 <= cp <= 0x9FFF) or (0x3000 <= cp <= 0x303F) or (0xFF00 <= cp <= 0xFFEF):
                chars.add(ch)
    return chars - BASE_CHARS


def build(face: str, px: int, cjk_chars: set[str]) -> bytes:
    file, instance = FACES[face]
    font = ImageFont.truetype(str(HERE / file), px)
    if instance:
        font.set_variation_by_name(instance)
    ascent, descent = font.getmetrics()
    cjk_font = load_cjk_font(face, round(px * 0.94)) if cjk_chars else None
    cjk_y_shift = 0
    if cjk_font:
        cjk_ascent, _ = cjk_font.getmetrics()
        cjk_y_shift = ascent - cjk_ascent

    all_chars = sorted(BASE_CHARS | (cjk_chars if cjk_font else set()), key=ord)
    table, data = [], bytearray()
    for ch in all_chars:
        use_cjk = ch not in BASE_CHARS and cjk_font is not None
        f = cjk_font if use_cjk else font
        x0, y0, x1, y1 = f.getbbox(ch)
        w, h = max(0, x1 - x0), max(0, y1 - y0)
        adv = round(f.getlength(ch))
        img = Image.new("L", (max(w, 1), max(h, 1)), 0)
        if w and h:
            ImageDraw.Draw(img).text((-x0, -y0), ch, font=f, fill=255)
        yo = y0 + (cjk_y_shift if use_cjk else 0)
        table.append((ord(ch), w, h, x0, yo, adv, len(data)))
        if w and h:
            data += img.tobytes()
    head = b"TGF1" + struct.pack("<HHHHI", px, ascent + descent + px // 6, ascent, len(table), 0)
    tab = b"".join(struct.pack("<IHHhhHHI", cp, w, h, xo, yo, adv, 0, off) for cp, w, h, xo, yo, adv, off in table)
    return head + tab + bytes(data)


def main() -> int:
    cjk_chars = collect_cjk_chars(SCAN_PATHS)
    title_chars = collect_cjk_chars(TITLE_SCAN_PATHS, CJK_PUNCT + TITLE_EXTRA_CJK)
    print(f"Collected {len(cjk_chars)} CJK glyphs ({len(title_chars)} for title) from goggles UI files")
    for name, (face, px) in FONTS.items():
        out = HERE / f"{name}.tgf"
        chars = set() if name == "mono" else (title_chars if name == "title" else cjk_chars)
        blob = build(face, px, chars)
        out.write_bytes(blob)
        print(f"{out.name}: {len(blob)} bytes ({len(BASE_CHARS) + len(chars)} glyphs)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
