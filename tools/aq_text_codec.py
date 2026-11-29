"""Aurora Quest (PC Engine CD) hybrid CP932 text codec and validator."""

from __future__ import annotations

import codecs
from typing import Optional

# Half-width kana (0xA1..0xDF) base tables
_PUNCT = {
    0xA1: "。",
    0xA2: "「",
    0xA3: "」",
    0xA4: "、",
    0xA5: "・",
    0xB0: "ー",
}

_KATA_BASE = {
    0xA6: "ヲ", 0xA7: "ァ", 0xA8: "ィ", 0xA9: "ゥ", 0xAA: "ェ", 0xAB: "ォ",
    0xAC: "ャ", 0xAD: "ュ", 0xAE: "ョ", 0xAF: "ッ",
    0xB1: "ア", 0xB2: "イ", 0xB3: "ウ", 0xB4: "エ", 0xB5: "オ",
    0xB6: "カ", 0xB7: "キ", 0xB8: "ク", 0xB9: "ケ", 0xBA: "コ",
    0xBB: "サ", 0xBC: "シ", 0xBD: "ス", 0xBE: "セ", 0xBF: "ソ",
    0xC0: "タ", 0xC1: "チ", 0xC2: "ツ", 0xC3: "テ", 0xC4: "ト",
    0xC5: "ナ", 0xC6: "ニ", 0xC7: "ヌ", 0xC8: "ネ", 0xC9: "ノ",
    0xCA: "ハ", 0xCB: "ヒ", 0xCC: "フ", 0xCD: "ヘ", 0xCE: "ホ",
    0xCF: "マ", 0xD0: "ミ", 0xD1: "ム", 0xD2: "メ", 0xD3: "モ",
    0xD4: "ヤ", 0xD5: "ユ", 0xD6: "ヨ",
    0xD7: "ラ", 0xD8: "リ", 0xD9: "ル", 0xDA: "レ", 0xDB: "ロ",
    0xDC: "ワ", 0xDD: "ン",
}

_HIRA_BASE = {
    0xA6: "を", 0xA7: "ぁ", 0xA8: "ぃ", 0xA9: "ぅ", 0xAA: "ぇ", 0xAB: "ぉ",
    0xAC: "ゃ", 0xAD: "ゅ", 0xAE: "ょ", 0xAF: "っ",
    0xB1: "あ", 0xB2: "い", 0xB3: "う", 0xB4: "え", 0xB5: "お",
    0xB6: "か", 0xB7: "き", 0xB8: "く", 0xB9: "け", 0xBA: "こ",
    0xBB: "さ", 0xBC: "し", 0xBD: "す", 0xBE: "せ", 0xBF: "そ",
    0xC0: "た", 0xC1: "ち", 0xC2: "つ", 0xC3: "て", 0xC4: "と",
    0xC5: "な", 0xC6: "に", 0xC7: "ぬ", 0xC8: "ね", 0xC9: "の",
    0xCA: "は", 0xCB: "ひ", 0xCC: "ふ", 0xCD: "へ", 0xCE: "ほ",
    0xCF: "ま", 0xD0: "み", 0xD1: "む", 0xD2: "め", 0xD3: "も",
    0xD4: "や", 0xD5: "ゆ", 0xD6: "よ",
    0xD7: "ら", 0xD8: "り", 0xD9: "る", 0xDA: "れ", 0xDB: "ろ",
    0xDC: "わ", 0xDD: "ん",
}

# Dakuten (0xDE) & Handakuten (0xDF) combining maps
_DAKUTEN_BASE = set(range(0xB6, 0xC5)) | set(range(0xCA, 0xCF)) | {0xB3}
_HANDAKUTEN_BASE = set(range(0xCA, 0xCF))


def _is_sjis_lead(b: int) -> bool:
    return (0x81 <= b <= 0x9F) or (0xE0 <= b <= 0xEA)


def _is_sjis_trail(b: int) -> bool:
    return (0x40 <= b <= 0x7E) or (0x80 <= b <= 0xFC)


def decode_aq_bytes(raw_bytes: bytes, strict: bool = False) -> Optional[tuple[str, str]]:
    """Decode Aurora Quest hybrid CP932 bytes into (jp_raw_repr, jp_clean).

    Returns None if strict=True and any invalid/garbage byte sequence is encountered.
    """
    kata_mode = False
    raw_out: list[str] = []
    clean_out: list[str] = []
    i = 0
    n = len(raw_bytes)

    while i < n:
        b = raw_bytes[i]

        if b == 0x7B:  # '{' switches 1-byte kana to Katakana
            kata_mode = True
            raw_out.append("{")
            i += 1
            continue
        if b == 0x7D:  # '}' switches 1-byte kana back to Hiragana
            kata_mode = False
            raw_out.append("}")
            i += 1
            continue

        if b == 0x07:
            raw_out.append("<PAGE>")
            clean_out.append("<PAGE>")
            i += 1
            continue
        if b == 0x08:
            raw_out.append("<HERO>")
            clean_out.append("<HERO>")
            i += 1
            continue
        if b in (0x0D, 0x0A):
            raw_out.append("\\r" if b == 0x0D else "\\n")
            clean_out.append("\n")
            i += 1
            continue

        if _is_sjis_lead(b):
            if i + 1 >= n or not _is_sjis_trail(raw_bytes[i + 1]):
                if strict:
                    return None
                raw_out.append(f"\\x{b:02x}")
                clean_out.append(f"\\x{b:02x}")
                i += 1
                continue
            pair = raw_bytes[i : i + 2]
            try:
                ch = codecs.decode(pair, "cp932")
            except UnicodeDecodeError:
                if strict:
                    return None
                raw_out.append(f"\\x{b:02x}\\x{raw_bytes[i+1]:02x}")
                clean_out.append(f"\\x{b:02x}\\x{raw_bytes[i+1]:02x}")
                i += 2
                continue
            raw_out.append(ch)
            clean_out.append(ch)
            i += 2
            continue

        if 0xA1 <= b <= 0xDF:
            if b in _PUNCT:
                ch = _PUNCT[b]
                raw_out.append(ch)
                clean_out.append(ch)
                i += 1
                continue
            if b in (0xDE, 0xDF):
                if strict:
                    return None
                ch = "゛" if b == 0xDE else "゜"
                raw_out.append(ch)
                clean_out.append(ch)
                i += 1
                continue
            base_map = _KATA_BASE if kata_mode else _HIRA_BASE
            ch = base_map[b]
            # Check trailing dakuten/handakuten
            if i + 1 < n and raw_bytes[i + 1] == 0xDE and b in _DAKUTEN_BASE:
                ch = chr(ord(ch) + 1) if b != 0xB3 else ("ヴ" if kata_mode else "ゔ")
                i += 2
            elif i + 1 < n and raw_bytes[i + 1] == 0xDF and b in _HANDAKUTEN_BASE:
                ch = chr(ord(ch) + 2)
                i += 2
            else:
                i += 1
            raw_out.append(ch)
            clean_out.append(ch)
            continue

        if 0x20 <= b <= 0x7E:
            ch = chr(b)
            raw_out.append(ch)
            clean_out.append(ch)
            i += 1
            continue

        # Any other control/binary byte
        if strict:
            return None
        raw_out.append(f"\\x{b:02x}")
        clean_out.append(f"\\x{b:02x}")
        i += 1

    return "".join(raw_out), "".join(clean_out)


def is_plausible_jp_text(text: str) -> bool:
    """Return True if decoded string contains genuine Japanese or valid ASCII UI text."""
    if not text or not text.strip():
        return False
    jp_chars = 0
    ascii_alnum = 0
    bad_ctrl = text.count("\\x")
    if bad_ctrl > 0:
        return False
    for ch in text:
        o = ord(ch)
        if (0x3040 <= o <= 0x30FF) or (0x4E00 <= o <= 0x9FFF) or (0xFF01 <= o <= 0xFF60) or ch in "。「」、・『』！？ー":
            jp_chars += 1
        elif ch.isalnum() or ch in " .,:;!?'-+/()%":
            ascii_alnum += 1
    if jp_chars >= 1:
        return True
    # Allow pure ASCII UI strings (e.g. "SYSTEM ALL GREEN", "CT", "EXP") if >= 3 chars
    return ascii_alnum >= 3 and len(text.strip()) >= 3


def split_speaker(jp_clean: str) -> tuple[Optional[str], str]:
    """Detect 'Speaker\\n「...' at start of dialogue lines and return (speaker_jp, jp_clean)."""
    if "\n「" in jp_clean:
        head, _ = jp_clean.split("\n「", 1)
        head_s = head.strip()
        if 1 <= len(head_s) <= 20 and "<PAGE>" not in head_s and "」" not in head_s:
            return head_s, jp_clean
    return None, jp_clean
