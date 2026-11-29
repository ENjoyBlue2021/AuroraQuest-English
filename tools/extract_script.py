"""Extract all Japanese text regions from Aurora Quest track02_data.bin into translation/aurora_script_db.json."""

from __future__ import annotations

import json
import struct
from pathlib import Path
from typing import Any

from aq_text_codec import decode_aq_bytes, is_plausible_jp_text, split_speaker

ROOT = Path(__file__).resolve().parent.parent
BIN_PATH = ROOT / "work" / "track02_data.bin"
OUT_PATH = ROOT / "translation" / "aurora_script_db.json"
SEC_SIZE = 2048


def read_cstr(buf: bytes, start: int, max_len: int = 512, terminators: tuple[int, ...] = (0x00,)) -> tuple[bytes, int] | None:
    end = min(len(buf), start + max_len)
    for idx in range(start, end):
        if buf[idx] in terminators:
            return buf[start:idx], buf[idx]
    return None


def is_clean_japanese_entry(clean: str, min_jp: int = 2) -> bool:
    """Strict filter to reject 6502 code/tile-table noise that accidentally decodes as 1-2 kana."""
    if not is_plausible_jp_text(clean):
        return False
    jp_chars = [c for c in clean if ord(c) >= 0x3000]
    if len(jp_chars) < min_jp:
        # Allow pure ASCII UI strings (e.g. "SYSTEM ALL GREEN", "HUDSON SOFT")
        stripped = clean.strip()
        return len(stripped) >= 4 and all(c.isalnum() or c in " .,:;!?'-+/" for c in stripped) and any(c.isalpha() for c in stripped)
    # Reject strings with suspicious binary ASCII chars mixed with kana (like "C HゅP(S C@HゅQ")
    ascii_weird = sum(1 for c in clean if c in "@`~|\\^_<>=")
    if ascii_weird > 0 and "<HERO>" not in clean and "<PAGE>" not in clean:
        return False
    # Reject if >40% of characters are ASCII symbols/spaces/digits when jp_chars < 4
    if len(jp_chars) < 4:
        non_jp = len(clean) - len(jp_chars)
        if non_jp > len(jp_chars) * 2 and not any(w in clean for w in ("HP", "EP", "CT", "EXP", "LEVEL", "LV")):
            return False
    return True


def make_entry(
    entry_id: str,
    category: str,
    block: str,
    raw_bytes: bytes,
    term_byte: int,
    occurrences: list[dict[str, Any]],
    icon_prefix_hex: str | None = None,
    fixed_max_bytes: int | None = None,
) -> dict[str, Any] | None:
    decoded = decode_aq_bytes(raw_bytes, strict=False)
    if decoded is None:
        return None
    _, jp_clean = decoded
    speaker_jp = None
    if category in ("dialogue", "kotobuki"):
        speaker_jp, jp_clean = split_speaker(jp_clean)
    return {
        "id": entry_id,
        "category": category,
        "block": block,
        "speaker_jp": speaker_jp,
        "speaker_en": None,
        "jp_clean": jp_clean,
        "jp_raw_hex": raw_bytes.hex(),
        "icon_prefix_hex": icon_prefix_hex,
        "terminator_hex": f"{term_byte:02x}",
        "raw_byte_len": len(raw_bytes),
        "fixed_max_bytes": fixed_max_bytes,
        "en": "",
        "tl_note": None,
        "status": "pending",
        "occurrences": occurrences,
    }


def extract_items_equips(data: bytes) -> list[dict[str, Any]]:
    base_sec = 38
    base_off = base_sec * SEC_SIZE
    blob = data[base_off : base_off + 5 * SEC_SIZE]
    entries: list[dict[str, Any]] = []
    idx = 1
    for ptr_off in range(0, 512, 2):
        ptr = struct.unpack_from("<H", blob, ptr_off)[0]
        if ptr == 0xFFFF:
            break
        rel = ptr - 0xA000
        if not (0 <= rel < len(blob) - 22):
            continue
        hdr0 = blob[rel]
        if hdr0 == 0x04 and (blob[rel + 19] in (0x20, 0x7B) or blob[rel + 19] >= 0xA1):
            name_start = rel + 19
            icon_hex = None
        else:
            name_start = rel + 20
            icon_hex = blob[rel + 18 : rel + 20].hex()
        res = read_cstr(blob, name_start, max_len=64, terminators=(0x00,))
        if not res:
            continue
        raw, term = res
        if not raw:
            continue
        file_off = base_off + name_start
        e = make_entry(
            f"ITM_{idx:04d}",
            "items_equips",
            "S00038..S00042",
            raw,
            term,
            [{"sector": file_off // SEC_SIZE, "file_offset": file_off, "ptr_offsets": [base_off + ptr_off]}],
            icon_prefix_hex=icon_hex,
        )
        if e:
            entries.append(e)
            idx += 1
    return entries


def extract_spells(data: bytes) -> list[dict[str, Any]]:
    base_sec = 43
    base_off = base_sec * SEC_SIZE
    blob = data[base_off : base_off + SEC_SIZE]
    entries: list[dict[str, Any]] = []
    idx = 1
    for rec_off in range(0, len(blob) - 26, 26):
        rec = blob[rec_off : rec_off + 26]
        if rec[1] == 0x00:
            break
        raw = rec[1:13].split(b"\x00", 1)[0]
        if not raw:
            continue
        file_off = base_off + rec_off + 1
        e = make_entry(
            f"SPL_{idx:04d}",
            "spells",
            "S00043",
            raw,
            0x00,
            [{"sector": base_sec, "file_offset": file_off}],
            fixed_max_bytes=12,
        )
        if e:
            entries.append(e)
            idx += 1
    return entries


def extract_dialogue(data: bytes) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    idx = 1
    for k in range(18):
        start_sec = 1890 + 8 * k
        base_off = start_sec * SEC_SIZE
        blk = data[base_off : base_off + 8 * SEC_SIZE]
        block_name = f"S{start_sec:05d}..S{start_sec+7:05d}"

        # Find all script opcode 0x01 / 0x04 / 0x0A 0x04 pointers into $A000..$DFFF
        rel_to_ptrs: dict[int, list[int]] = {}
        for off in range(0, len(blk) - 2):
            if blk[off] in (0x01, 0x04):
                val = struct.unpack_from("<H", blk, off + 1)[0]
                if 0xA000 <= val <= 0xDFFF:
                    rel = val - 0xA000
                    res = read_cstr(blk, rel, max_len=512, terminators=(0x00,))
                    if res and len(res[0]) >= 2:
                        dec = decode_aq_bytes(res[0], strict=True)
                        if dec and is_clean_japanese_entry(dec[1], min_jp=2):
                            rel_to_ptrs.setdefault(rel, []).append(base_off + off + 1)

        if not rel_to_ptrs:
            continue

        # Walk the sequential string pool starting from the earliest valid opcode-referenced string
        pool_start = min(rel_to_ptrs)
        pos = pool_start
        while pos < len(blk):
            if blk[pos] == 0xFF:
                break
            res = read_cstr(blk, pos, max_len=512, terminators=(0x00,))
            if not res:
                break
            raw, term = res
            if len(raw) >= 2:
                dec = decode_aq_bytes(raw, strict=True)
                if dec and is_clean_japanese_entry(dec[1], min_jp=2):
                    file_off = base_off + pos
                    ptrs = rel_to_ptrs.get(pos, [])
                    e = make_entry(
                        f"DLG_{idx:04d}",
                        "dialogue",
                        block_name,
                        raw,
                        term,
                        [{"sector": file_off // SEC_SIZE, "file_offset": file_off, "ptr_offsets": ptrs}],
                    )
                    if e:
                        entries.append(e)
                        idx += 1
            pos += len(raw) + 1
    return entries


def extract_kotobuki(data: bytes) -> list[dict[str, Any]]:
    seen: dict[str, dict[str, Any]] = {}
    ordered_keys: list[str] = []
    for start_sec in range(4738, 5074, 16):
        if start_sec == 4930:
            continue
        base_off = start_sec * SEC_SIZE
        blk = data[base_off : base_off + 16 * SEC_SIZE]
        block_name = f"S{start_sec:05d}..S{start_sec+15:05d}"
        i = 0x1000
        while i < len(blk) - 4:
            if blk[i] in (0x01, 0x04):
                res = read_cstr(blk, i + 1, max_len=384, terminators=(0x00,))
                if res:
                    raw, term = res
                    if len(raw) >= 4:
                        dec = decode_aq_bytes(raw, strict=True)
                        if dec is not None and is_clean_japanese_entry(dec[1], min_jp=3):
                            file_off = base_off + i + 1
                            occ = {"sector": file_off // SEC_SIZE, "file_offset": file_off, "opcode": f"0x{blk[i]:02x}"}
                            key = raw.hex()
                            if key not in seen:
                                seen[key] = {"block": block_name, "raw": raw, "term": term, "occurrences": [occ]}
                                ordered_keys.append(key)
                            else:
                                seen[key]["occurrences"].append(occ)
                            i += 1 + len(raw) + 1
                            continue
            i += 1

    entries: list[dict[str, Any]] = []
    for idx, key in enumerate(ordered_keys, 1):
        rec = seen[key]
        e = make_entry(f"KTB_{idx:04d}", "kotobuki", rec["block"], rec["raw"], rec["term"], rec["occurrences"])
        if e:
            entries.append(e)
    return entries


def extract_enemies_and_battle(data: bytes) -> tuple[list[dict[str, Any]], set[int]]:
    seen: dict[str, dict[str, Any]] = {}
    ordered_keys: list[str] = []
    captured_offsets: set[int] = set()

    def add_str(block_name: str, raw: bytes, term: int, file_off: int, extra: dict[str, Any] | None = None) -> None:
        key = raw.hex()
        occ = {"sector": file_off // SEC_SIZE, "file_offset": file_off}
        if extra:
            occ.update(extra)
        captured_offsets.add(file_off)
        if key not in seen:
            seen[key] = {"block": block_name, "raw": raw, "term": term, "occurrences": [occ]}
            ordered_keys.append(key)
        else:
            seen[key]["occurrences"].append(occ)

    # 1. Battle module enemy structs (S02459..S03322 stride 16)
    for start_sec in range(2459, 3323, 16):
        base_off = start_sec * SEC_SIZE
        blk = data[base_off : base_off + 16 * SEC_SIZE]
        tbl_off = 0x3800
        if tbl_off + 32 > len(blk):
            continue
        ptrs = [struct.unpack_from("<H", blk, tbl_off + 2 * j)[0] for j in range(16)]
        valid_ptrs = sorted({p for p in ptrs if 0xA000 <= p <= 0xDFFF})
        if not valid_ptrs:
            continue
        block_name = f"S{start_sec:05d}..S{start_sec+15:05d}"
        for p_idx, ptr in enumerate(valid_ptrs):
            rel = tbl_off + (ptr - 0xA000)
            if rel >= len(blk) - 4:
                continue
            res = read_cstr(blk, rel, max_len=48, terminators=(0x00,))
            if res:
                raw, term = res
                dec = decode_aq_bytes(raw, strict=True)
                if dec and is_clean_japanese_entry(dec[1], min_jp=2):
                    add_str(block_name, raw, term, base_off + rel, {"kind": "enemy_name"})
            # Custom attack strings inside enemy struct are preceded by opcode 0x01
            next_rel = tbl_off + (valid_ptrs[p_idx + 1] - 0xA000) if p_idx + 1 < len(valid_ptrs) else min(len(blk), rel + 0x180)
            scan_end = min(len(blk), max(rel + 0x24, next_rel))
            pos = rel + 0x18
            while pos < scan_end - 4:
                if blk[pos] == 0x01:
                    ares = read_cstr(blk, pos + 1, max_len=96, terminators=(0x00,))
                    if ares:
                        araw, aterm = ares
                        if len(araw) >= 4:
                            adec = decode_aq_bytes(araw, strict=True)
                            if adec and is_clean_japanese_entry(adec[1], min_jp=3):
                                add_str(block_name, araw, aterm, base_off + pos + 1, {"kind": "enemy_attack"})
                                pos += 1 + len(araw) + 1
                                continue
                pos += 1

    # 2. Inline JSR $40FC ; BRA +len across S00000..S08519
    code_end = 8520 * SEC_SIZE
    pos = 0
    while True:
        hit = data.find(b"\x20\xfc\x40\x80", pos, code_end - 6)
        if hit == -1:
            break
        slen = data[hit + 4]
        if 2 <= slen <= 96 and hit + 5 + slen <= code_end:
            chunk = data[hit + 5 : hit + 5 + slen]
            if chunk[-1] in (0x00, 0xFF):
                raw = chunk[:-1]
                dec = decode_aq_bytes(raw, strict=True)
                if dec and is_clean_japanese_entry(dec[1], min_jp=2):
                    sec = (hit + 5) // SEC_SIZE
                    add_str(f"S{sec:05d}", raw, chunk[-1], hit + 5, {"kind": "jsr_40fc"})
        pos = hit + 4

    entries: list[dict[str, Any]] = []
    for idx, key in enumerate(ordered_keys, 1):
        rec = seen[key]
        e = make_entry(f"BTL_{idx:04d}", "enemies_and_battle", rec["block"], rec["raw"], rec["term"], rec["occurrences"])
        if e:
            entries.append(e)
    return entries, captured_offsets


def scan_clean_strings_in_range(
    data: bytes,
    start_sec: int,
    end_sec_excl: int,
    skip_secs: set[int],
    skip_offsets: set[int],
    category: str,
    prefix: str,
) -> list[dict[str, Any]]:
    seen: dict[str, dict[str, Any]] = {}
    ordered_keys: list[str] = []

    for sec in range(start_sec, end_sec_excl):
        if sec in skip_secs:
            continue
        base_off = sec * SEC_SIZE
        buf = data[base_off : base_off + SEC_SIZE]
        i = 0
        while i < len(buf) - 4:
            file_off = base_off + i
            if file_off in skip_offsets:
                i += 1
                continue
            b = buf[i]
            if not (
                b in (0x7B, 0x07, 0x08)
                or (0x81 <= b <= 0x9F)
                or (0xE0 <= b <= 0xEA)
                or (0xA1 <= b <= 0xDD)
                or (0x41 <= b <= 0x5A)
                or (0x30 <= b <= 0x39)
            ):
                i += 1
                continue
            if i > 0 and buf[i - 1] not in (0x00, 0xFF, 0x1C, 0x01, 0x04, 0x80, 0x0A, 0x0D) and (0x20 <= buf[i - 1] <= 0x7E):
                i += 1
                continue

            res = read_cstr(buf, i, max_len=256, terminators=(0x00, 0xFF))
            if not res:
                i += 1
                continue
            raw, term = res
            if len(raw) < 4:
                i += 1
                continue
            dec = decode_aq_bytes(raw, strict=True)
            if dec is None:
                i += 1
                continue
            _, clean = dec
            if not is_clean_japanese_entry(clean, min_jp=3):
                i += 1
                continue

            key = raw.hex()
            occ = {"sector": sec, "file_offset": file_off}
            if key not in seen:
                seen[key] = {"block": f"S{sec:05d}", "raw": raw, "term": term, "occurrences": [occ]}
                ordered_keys.append(key)
            else:
                seen[key]["occurrences"].append(occ)
            i += len(raw) + 1

    entries: list[dict[str, Any]] = []
    for idx, key in enumerate(ordered_keys, 1):
        rec = seen[key]
        e = make_entry(f"{prefix}_{idx:04d}", category, rec["block"], rec["raw"], rec["term"], rec["occurrences"])
        if e:
            entries.append(e)
    return entries


def main() -> None:
    data = BIN_PATH.read_bytes()
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    items = extract_items_equips(data)
    spells = extract_spells(data)
    dialogue = extract_dialogue(data)
    kotobuki = extract_kotobuki(data)
    battle, captured_offsets = extract_enemies_and_battle(data)
    locations = scan_clean_strings_in_range(
        data, 1380, 1486, skip_secs=set(), skip_offsets=captured_offsets, category="locations", prefix="LOC"
    )
    skip_sys = {8} | set(range(38, 44))
    system_ui = scan_clean_strings_in_range(
        data, 0, 67, skip_secs=skip_sys, skip_offsets=captured_offsets, category="system_ui", prefix="SYS"
    )

    all_entries = items + spells + system_ui + locations + battle + kotobuki + dialogue
    stats = {
        "total_entries": len(all_entries),
        "by_category": {
            "items_equips": len(items),
            "spells": len(spells),
            "system_ui": len(system_ui),
            "locations": len(locations),
            "enemies_and_battle": len(battle),
            "kotobuki": len(kotobuki),
            "dialogue": len(dialogue),
        },
    }

    db = {
        "game": "Aurora Quest: Otaku no Seiza in Another World",
        "source": "work/track02_data.bin",
        "stats": stats,
        "entries": all_entries,
    }
    OUT_PATH.write_text(json.dumps(db, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(stats, indent=2))

    for cat in stats["by_category"]:
        cat_entries = [e for e in all_entries if e["category"] == cat]
        print(f"\n--- {cat} ({len(cat_entries)}) ---")
        for sample in cat_entries[:3]:
            print(f"  {sample['id']} [{sample['block']}]: {sample['jp_clean']!r}")
        if len(cat_entries) > 3:
            last = cat_entries[-1]
            print(f"  {last['id']} [{last['block']}]: {last['jp_clean']!r}")


if __name__ == "__main__":
    main()
