#!/usr/bin/env python3
"""Apply Aurora Quest English translations & HuC6280 text hooks to work/track02_english.bin."""

from __future__ import annotations

import codecs
import json
import struct
from collections import Counter
from pathlib import Path
from typing import Any

from huc6280_hook import (
    ENGINE_BANK_OFF,
    ENGINE_END,
    ENGINE_START,
    FONT_HI_BLOB,
    FONT_HI_REL,
    FONT_LO_BLOB,
    FONT_LO_REL,
    build_kernel_patches,
)

ROOT = Path(__file__).resolve().parent.parent
SRC_BIN = ROOT / "work" / "track02_data.bin"
DST_BIN = ROOT / "work" / "track02_english.bin"
DB_PATH = ROOT / "translation" / "aurora_script_db.json"
TL_RUNTIME_PATH = ROOT / "translation" / "tl_notes_runtime.json"

SEC_SIZE = 2048
KERNEL_BASE_SECS = [2, 67, 7203, 7363, 7523]

# 100% permanently resident, BSS-free end-of-bank caves (Modes 4..14)
PERM_RESIDENT_BANKS = [
    (4, 10, 0x1F94, 0x1F9F),   # +$02 (after 320B FONT_LO, strictly below $7FA0 BSS) - 12B
    (6, 18, 0x1F00, 0x1F5F),   # +$04 (strictly below $9F60 BSS) - 96B
    (8, 26, 0x1F6B, 0x1F7F),   # +$06 (strictly below $9F80 BSS) - 21B
    (12, 42, 0x01C6, 0x0269),  # +$0A lo (after 454B FONT_HI in repacked item cave) - 164B
    (12, 42, 0x1EED, 0x1F5F),  # +$0A hi (strictly below $9F60 BSS) - 115B
    (13, 2, 0x1FA9, 0x1FFD),   # +$00 (after $5F88 boot helper, zero BSS) - 85B
]
BANK_IDX_TO_MODE = {2: 4, 3: 5, 4: 6, 5: 7, 6: 8, 7: 9, 8: 10, 9: 11, 10: 12}

SKIP_IDS = {
    "SYS_0060", "SYS_0061", "SYS_0062", "SYS_0065", "SYS_0067",
    "SYS_0245", "SYS_0246", "SYS_0247", "SYS_0248", "SYS_0250",
    "SYS_0251", "SYS_0252", "SYS_0253", "SYS_0254", "SYS_0260",
    "SYS_0261", "SYS_0273", "SYS_0279", "SYS_0283", "SYS_0286", "SYS_0292",
    "SYS_0293", "SYS_0321",
    "LOC_0098", "LOC_0132", "LOC_0169", "LOC_0190", "LOC_0256",
    "LOC_0253", "BTL_0035", "BTL_0039", "BTL_0050", "BTL_0146", "BTL_0173",
}


def is_valid_entry(e: dict[str, Any]) -> bool:
    if e["id"] in SKIP_IDS:
        return False
    if any(o["sector"] in (0, 1) for o in e["occurrences"]):
        return False
    en = e["en"]
    if any(ord(c) >= 0x3000 or (0xFF00 <= ord(c) <= 0xFFEF) or (0x0400 <= ord(c) <= 0x04FF) for c in en):
        return False
    if e["category"] in ("system_ui", "locations"):
        jp = e["jp_clean"].replace("<HERO>", "").replace("<PAGE>", "")
        if en in ("---", "...") and "..." not in jp and "…" not in jp and "・" not in jp:
            return False
        if any(c in jp for c in "`~|\\^_<>@{}"):
            return False
    return True


def _display_len(s: str) -> int:
    return len(s.replace("<HERO>", "XXXXXX"))


def _wrap_words(text: str, width: int = 26) -> list[str]:
    words = text.split()
    if not words:
        return []
    lines: list[str] = []
    cur = words[0]
    for w in words[1:]:
        if _display_len(cur) + 1 + _display_len(w) <= width:
            cur += " " + w
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def wrap_dialogue_en(text: str, speaker_en: str | None = None) -> str:
    """Word-wrap dialogue/kotobuki text cleanly to 26 cols/line and <=4 lines/page."""
    pages = text.split("<PAGE>")
    out_pages: list[str] = []
    for pg in pages:
        raw_lines = [ln.strip() for ln in pg.split("\n") if ln.strip()]
        if not raw_lines:
            continue
        speaker_hdr: str | None = None
        if len(raw_lines) >= 2:
            l0 = raw_lines[0]
            if (speaker_en and l0 == speaker_en) or (
                len(l0) <= 22 and not l0.startswith(('"', "'", "<", "(")) and not l0.endswith((".", "!", "?", '"'))
            ):
                speaker_hdr = l0
                raw_lines = raw_lines[1:]
        body = " ".join(raw_lines)
        wrapped = _wrap_words(body, width=26)
        all_lines = ([speaker_hdr] if speaker_hdr else []) + wrapped
        for i in range(0, len(all_lines), 4):
            out_pages.append("\n".join(all_lines[i : i + 4]))
    return "<PAGE>".join(out_pages)


def normalize_en(s: str) -> bytes:
    s = (
        s.replace("◆", "*")
        .replace("●", "*")
        .replace("—", "-")
        .replace("–", "-")
        .replace("…", "...")
        .replace("’", "'")
        .replace("‘", "'")
        .replace("“", '"')
        .replace("”", '"')
        .replace("é", "e")
        .replace("×", "x")
        .replace("\u00a0", " ")
        .replace("{", "(")
        .replace("}", ")")
        .replace("~", "-")
        .replace("|", "/")
        .replace("\\", "/")
    )
    out = bytearray()
    i = 0
    while i < len(s):
        if s.startswith("<PAGE>", i):
            out.append(0x07)
            i += 6
        elif s.startswith("<HERO>", i):
            out.append(0x08)
            i += 6
        elif s[i] == "\n":
            out.append(0x0D)
            i += 1
        else:
            b = ord(s[i])
            out.append(b if 0x20 <= b <= 0x7A else ord("?"))
            i += 1
    return bytes(out)


def _is_sjis_lead(b: int) -> bool:
    return (0x81 <= b <= 0x9F) or (0xE0 <= b <= 0xEA)


def _is_sjis_trail(b: int) -> bool:
    return (0x40 <= b <= 0x7E) or (0x80 <= b <= 0xFC)


def snap_occurrence_span(
    data: bytes, foff: int, raw_len: int, category: str, item_icon_offsets: set[int]
) -> tuple[int, int, bool]:
    """Fix scanner boundary offsets and detect trailing 0x0D on inline JSR $40FC strings."""
    if category == "items_equips":
        if foff in item_icon_offsets and data[foff] == 0x20 and raw_len > 1:
            return foff + 1, raw_len - 1, False
        return foff, raw_len, False

    if category not in ("system_ui", "locations", "enemies_and_battle"):
        return foff, raw_len, False

    # 0a. Exact JSR $40FC inline string: `20 fc 40 80 <br_len>`
    if category in ("system_ui", "enemies_and_battle"):
        for back in range(4, 12):
            if foff >= back and data[foff - back : foff - back + 4] == b"\x20\xfc\x40\x80":
                br_len = data[foff - back + 4]
                real_start = foff - back + 5
                if real_start - 1 <= foff < real_start + br_len and real_start + br_len <= len(data):
                    if data[real_start + br_len - 1] == 0xFF:
                        new_len = br_len - 2 if (br_len >= 2 and data[real_start + br_len - 2] == 0x00) else br_len - 1
                        needs_cr = new_len > 0 and data[real_start + new_len - 1] == 0x0D
                        return real_start, new_len, needs_cr

    if category not in ("system_ui", "locations"):
        return foff, raw_len, False

    # 0b. 12x12 window struct header: 11B header (<id> <w> <h> <x1> <y1> 00 <x2> <y2> 0c 00 00)
    if category == "system_ui":
        for back in range(3, 9):
            hdr = foff - back
            if hdr >= 8 and data[hdr : hdr + 3] == b"\x0c\x00\x00":
                if (
                    data[hdr - 8] <= 0x0F
                    and 1 <= data[hdr - 7] <= 0x10
                    and 1 <= data[hdr - 6] <= 0x10
                    and data[hdr - 3] == 0x00
                ):
                    real_start = hdr + 3
                    nul = data.find(0x00, real_start, real_start + 200)
                    if nul != -1 and real_start <= foff < nul:
                        return real_start, nul - real_start, False

    # 1. Check if foff landed on byte 2 of a valid Shift-JIS char right after a delimiter
    delims = (0x00, 0xFF, 0x01, 0x04, 0x07, 0x08, 0x0D, 0x1C)
    if foff >= 2 and _is_sjis_lead(data[foff - 1]) and _is_sjis_trail(data[foff]):
        for back in range(2, 6):
            cand = foff - back
            if cand >= 0 and data[cand] in delims:
                start = cand + 1
                if _is_sjis_lead(data[start]) and _is_sjis_trail(data[start + 1]):
                    try:
                        codecs.decode(data[start : start + 2], "cp932")
                        p = start
                        while p < foff:
                            if _is_sjis_lead(data[p]) and p + 1 < len(data) and _is_sjis_trail(data[p + 1]):
                                p += 2
                            else:
                                p += 1
                        if p == foff + 1:
                            delta = foff - start
                            foff = start
                            raw_len += delta
                            break
                    except UnicodeDecodeError:
                        pass

    # 2. Check if locations/system_ui string starts with 1..3 coordinate/garbage ASCII prefix bytes
    chunk = data[foff : foff + raw_len]
    pfx = 0
    while pfx < min(3, len(chunk)) and (0x20 <= chunk[pfx] <= 0x7A) and chunk[pfx] not in (0x7B, 0x7D):
        pfx += 1
    if 0 < pfx < len(chunk):
        pref_str = chunk[:pfx].decode("ascii", "replace")
        nxt = chunk[pfx]
        if nxt in (0x7B, 0x08) or nxt >= 0x81:
            has_sym = any(c in '!"#$%&\'()*+,-./:;<=>?@[\\]^_`' for c in pref_str)
            is_coord = has_sym or (category == "locations" and len(pref_str) == 1)
            if is_coord:
                foff += pfx
                raw_len -= pfx

    if category == "locations":
        chunk = data[foff : foff + raw_len]
        if len(chunk) >= 3 and not (0x81 <= chunk[0] <= 0x9F) and chunk[0] != 0x7B:
            for k in range(1, len(chunk) - 1):
                if (0x81 <= chunk[k] <= 0x9F) and (0xD7 <= chunk[k - 1] <= 0xDF):
                    foff += k
                    raw_len -= k
                    break

    return foff, raw_len, False


def detect_jsr_bra(orig: bytes, foff: int, rlen: int) -> tuple[bytes, int] | None:
    """Detect inline JSR $40FC/$6815 ; BRA +disp strings and return (tail_orig, bra_target_foff)."""
    win_start = max(0, foff - 9)
    win = orig[win_start:foff]
    for pat in (b"\x20\xfc\x40\x80", b"\x20\x15\x68\x80"):
        idx = win.find(pat)
        if idx != -1:
            bra_op_off = win_start + idx + 3
            disp = orig[bra_op_off + 1]
            tgt_off = (bra_op_off + 2) + disp
            tail_orig = orig[foff + rlen : tgt_off]
            if 1 <= len(tail_orig) <= 2 and tail_orig[-1] == 0xFF:
                return tail_orig, tgt_off
    return None


class PoolAllocator:
    """Allocates overflow strings into BSS-free resident caves, in-block dialogue/map pools, and +$10 local pools."""

    def __init__(
        self,
        buf: bytearray,
        engine_pool_start_va: int,
        item_repack_end_va: int,
        kern_end_va: int,
    ) -> None:
        self.buf = buf
        self.dlg_bases: dict[str, int] = {}
        self.dlg_pools: dict[str, list[dict[str, int]]] = {}
        for k in range(18):
            s = 1890 + 8 * k
            bname = f"S{s:05d}..S{s+7:05d}"
            base = s * SEC_SIZE
            self.dlg_bases[bname] = base
            blk = buf[base : base + 8 * SEC_SIZE]
            end = len(blk)
            while end > 0 and blk[end - 1] == 0x00:
                end -= 1
            ff_end = end
            while end > 0 and blk[end - 1] == 0xFF:
                end -= 1
            # End-of-block cave lives in the second 8KB (+0x2000..+0x3FFF -> Mode 1 SAVED_MPR6 at $C000)
            self.dlg_pools[bname] = [
                {
                    "mode": 1,
                    "base": base + 0x2000,
                    "cur": max(0, (end + 4) - 0x2000),
                    "end": min((ff_end - 1) - 0x2000, 0x1FFD),
                }
            ]

        # Mode 15 ($2848+$31D8): Per-map 4-sector 0xFF caves (S01378 + 4*k mapped at $C000..$DFFF)
        self.map_pools: dict[int, list[dict[str, int]]] = {}
        for m_s0 in range(1378, 1550, 4):
            m_base = m_s0 * SEC_SIZE
            mb = buf[m_base : m_base + 4 * SEC_SIZE]
            end = len(mb)
            while end > 0 and mb[end - 1] == 0x00:
                end -= 1
            ff_end = end
            while end > 0 and mb[end - 1] == 0xFF:
                end -= 1
            if ff_end - (end + 4) >= 8:
                self.map_pools[m_s0] = [
                    {"mode": 15, "base": m_base, "cur": end + 4, "end": min(ff_end - 1, 0x1FFD)}
                ]

        # Modes 4..14: 100% permanently resident, BSS-free pools
        self.perm_pools: list[dict[str, int]] = [
            {"mode": mode_id, "base": start_sec * SEC_SIZE, "cur": free_s, "end": free_e}
            for mode_id, start_sec, free_s, free_e in PERM_RESIDENT_BANKS
        ]
        if item_repack_end_va < 0xBFFD:
            self.perm_pools.append(
                {"mode": 11, "base": 38 * SEC_SIZE, "cur": item_repack_end_va - 0xA000, "end": 0x1FFD}
            )
        if kern_end_va < 0x7460:
            self.perm_pools.append(
                {"mode": 14, "base": 6 * SEC_SIZE, "cur": kern_end_va - 0x6000, "end": 0x1463}
            )

        # Mode 2 (+$10): Shared Battle pool ($DF39..$DFB5, replicated to all 54 Battle overlays)
        self.btl_shared_pools: list[dict[str, int]] = [
            {
                "mode": 2,
                "base": 2478 * SEC_SIZE,
                "cur": engine_pool_start_va - 0xC000,
                "end": 0x1FB5,
            }
        ]

        # Mode 2 (+$10): Final Battle S07682 local pools ($DFB6..$DFFD + $DADF..$DAEF)
        self.btl_fb_pools: list[dict[str, int]] = [
            {"mode": 2, "base": 7682 * SEC_SIZE, "cur": 0x1FB6, "end": 0x1FFD},
            {"mode": 2, "base": 7682 * SEC_SIZE, "cur": 0x1ADF, "end": 0x1AEF},
        ]

        # Mode 2 (+$10): Per-monster Battle tail ($DFB6..$DFFD, 72B each)
        self.btl_monster_pools: dict[int, list[dict[str, int]]] = {
            k: [{"mode": 2, "base": (2466 + 16 * k + 12) * SEC_SIZE, "cur": 0x1FB6, "end": 0x1FFD}]
            for k in range(53)
        }

        # Mode 2 (+$10): Per-Kotobuki local pools (strictly below $DAF0 engine start!)
        self.kotobuki_pools: dict[int, list[dict[str, int]]] = {}
        for k in range(21):
            if k == 12:
                continue
            s0 = 4738 + 16 * k
            b10_base = (s0 + 12) * SEC_SIZE
            b10 = buf[b10_base : b10_base + 4 * SEC_SIZE]
            i = 0x1AEF
            while i >= 0 and b10[i] == 0xFF:
                i -= 1
            cur = max(i + 5, 0x1790)
            k_pools = [{"mode": 2, "base": b10_base, "cur": engine_pool_start_va - 0xC000, "end": 0x1FFD}]
            if cur <= 0x1AED:
                k_pools.append({"mode": 2, "base": b10_base, "cur": cur, "end": 0x1AED})
            self.kotobuki_pools[s0] = k_pools

        self.perm_cache: dict[bytes, tuple[int, int]] = {}
        self.btl_shared_cache: dict[bytes, tuple[int, int]] = {}

    def add_dlg_subpool(self, bname: str, file_start: int, file_end_incl: int) -> None:
        if bname not in self.dlg_pools:
            return
        b_off = self.dlg_bases[bname]
        s_rel = file_start - b_off
        e_rel = file_end_incl - b_off
        if s_rel < 0x2000:
            hi0 = min(e_rel, 0x1FFD)
            if hi0 - s_rel + 1 >= 6:
                self.dlg_pools[bname].append({"mode": 3, "base": b_off, "cur": s_rel, "end": hi0})
        if e_rel >= 0x2000:
            lo1 = max(s_rel - 0x2000, 0)
            hi1 = min(e_rel - 0x2000, 0x1FFD)
            if hi1 - lo1 + 1 >= 6:
                self.dlg_pools[bname].append({"mode": 1, "base": b_off + 0x2000, "cur": lo1, "end": hi1})

    def add_perm_subpool(self, mode: int, bank_base: int, file_start: int, file_end_incl: int) -> None:
        s_rel = file_start - bank_base
        e_rel = min(file_end_incl - bank_base, 0x1FFD)
        if e_rel - s_rel + 1 >= 6:
            self.perm_pools.append({"mode": mode, "base": bank_base, "cur": s_rel, "end": e_rel})

    def add_btl_shared_subpool(self, file_start: int, file_end_incl: int) -> None:
        base = 2478 * SEC_SIZE
        s_rel = file_start - base
        e_rel = min(file_end_incl - base, 0x1FFD)
        if e_rel - s_rel + 1 >= 6:
            self.btl_shared_pools.append({"mode": 2, "base": base, "cur": s_rel, "end": e_rel})

    def add_btl_fb_subpool(self, file_start: int, file_end_incl: int) -> None:
        base = 7682 * SEC_SIZE
        s_rel = file_start - base
        e_rel = min(file_end_incl - base, 0x1FFD)
        if e_rel - s_rel + 1 >= 6:
            self.btl_fb_pools.append({"mode": 2, "base": base, "cur": s_rel, "end": e_rel})

    def _alloc_in(self, pool: dict[str, int], va_base: int, payload: bytes) -> int | None:
        cur = pool["cur"]
        addr = va_base + cur
        while (addr & 0xFF) in (0x00, 0xFF) or ((addr >> 8) & 0xFF) in (0x00, 0xFF):
            cur += 1
            addr = va_base + cur
        if cur + len(payload) - 1 > pool["end"]:
            return None
        off = pool["base"] + cur
        self.buf[off : off + len(payload)] = payload
        pool["cur"] = cur + len(payload)
        return addr

    def _alloc_list(self, pools: list[dict[str, int]], payload: bytes) -> tuple[int, int] | None:
        # 1. Single contiguous best-fit
        for p in sorted(pools, key=lambda x: x["end"] - x["cur"]):
            addr = self._alloc_in(p, 0xC000, payload)
            if addr is not None:
                return p["mode"], addr
        # 2. Atomic multi-chunk chain via \x05 <next_mode> <lo> <hi>
        temp_curs = {id(p): p["cur"] for p in pools}
        plan: list[tuple[dict[str, int], int, int, bytes]] = []
        rem = payload
        while rem:
            best_p = None
            best_cur = 0
            best_avail = -1
            for p in pools:
                c = temp_curs[id(p)]
                a = 0xC000 + c
                while (a & 0xFF) in (0x00, 0xFF) or ((a >> 8) & 0xFF) in (0x00, 0xFF):
                    c += 1
                    a = 0xC000 + c
                avail = p["end"] - c + 1
                if avail > best_avail:
                    best_avail = avail
                    best_p = p
                    best_cur = c
            if best_p is None:
                return None
            if best_avail >= len(rem):
                plan.append((best_p, best_cur, 0xC000 + best_cur, rem))
                temp_curs[id(best_p)] = best_cur + len(rem)
                rem = b""
                break
            if best_avail < 8:
                return None
            take = best_avail - 4
            if take >= len(rem):
                take = len(rem) - 1
            if rem[0] == 0x04 and take == 1:
                return None
            plan.append((best_p, best_cur, 0xC000 + best_cur, rem[:take]))
            temp_curs[id(best_p)] = best_cur + take + 4
            rem = rem[take:]

        for i, (p, c, _a, chunk) in enumerate(plan):
            off = p["base"] + c
            if i + 1 < len(plan):
                nxt_p, _, nxt_a, _ = plan[i + 1]
                link = bytes([0x05, nxt_p["mode"], nxt_a & 0xFF, (nxt_a >> 8) & 0xFF])
                assert 0x00 not in link and 0xFF not in link, f"Bad link byte in {link.hex()}"
                full_chunk = chunk + link
            else:
                full_chunk = chunk
            self.buf[off : off + len(full_chunk)] = full_chunk
            p["cur"] = c + len(full_chunk)
        return plan[0][0]["mode"], plan[0][2]

    def alloc(self, category: str, block: str, payload: bytes, foff: int | None = None) -> tuple[int, int]:
        if category == "dialogue":
            if block in self.dlg_pools:
                res = self._alloc_list(self.dlg_pools[block], payload)
                if res is not None:
                    return res
        elif category == "locations":
            sec = (foff // SEC_SIZE) if foff is not None else (
                int(block[1:6]) if block.startswith("S") and block[1:6].isdigit() else -1
            )
            if 1378 <= sec <= 1549:
                m_s0 = 1378 + 4 * ((sec - 1378) // 4)
                if m_s0 in self.map_pools:
                    res = self._alloc_list(self.map_pools[m_s0], payload)
                    if res is not None:
                        return res
        elif category == "kotobuki":
            sec = (foff // SEC_SIZE) if foff is not None else (
                int(block[1:6]) if block.startswith("S") and block[1:6].isdigit() else -1
            )
            if 4738 <= sec <= 5073:
                s0 = 4738 + 16 * ((sec - 4738) // 16)
                if s0 in self.kotobuki_pools:
                    res = self._alloc_list(self.kotobuki_pools[s0], payload)
                    if res is not None:
                        return res
        elif category == "enemies_and_battle":
            sec = (foff // SEC_SIZE) if foff is not None else (
                int(block[1:6]) if block.startswith("S") and block[1:6].isdigit() else -1
            )
            if sec in (2478, 2479, 2480, 2481):
                if payload in self.btl_shared_cache:
                    return self.btl_shared_cache[payload]
                res = self._alloc_list(self.btl_shared_pools, payload)
                if res is not None:
                    self.btl_shared_cache[payload] = res
                    return res
            elif sec in (7682, 7683, 7684, 7685):
                if payload in self.btl_shared_cache and self.btl_shared_cache[payload][1] >= 0xDAF0:
                    return self.btl_shared_cache[payload]
                res = self._alloc_list(self.btl_fb_pools, payload)
                if res is not None:
                    return res
            elif 2466 <= sec <= 3313:
                if payload in self.btl_shared_cache:
                    return self.btl_shared_cache[payload]
                k = (sec - 2466) // 16
                if k in self.btl_monster_pools:
                    res = self._alloc_list(self.btl_monster_pools[k], payload)
                    if res is not None:
                        return res
                res = self._alloc_list(self.btl_shared_pools, payload)
                if res is not None:
                    self.btl_shared_cache[payload] = res
                    return res

        if payload in self.perm_cache:
            return self.perm_cache[payload]
        res = self._alloc_list(self.perm_pools, payload)
        if res is not None:
            self.perm_cache[payload] = res
            return res
        raise RuntimeError(f"Out of pool space allocating {len(payload)}B for {category}/{block}")


def patch_casino_overlay(orig: bytearray | bytes, buf: bytearray) -> tuple[int, int]:
    """Translate the Cave Hotel Black Jack casino overlay (0x8D1000..0x8D9000) in-place."""
    # 1a. Window 6 header at 0x8D331C..0x8D3342 (39 bytes + NUL at 0x8D3343)
    win6_off, win6_end = 0x8D331C, 0x8D3343
    assert orig[win6_off] == ord("{") and orig[win6_end] == 0x00, "Unexpected casino Win6 header"
    win6_hdr = b"DOUBLE\rUP PAST\r CARD\r DATA"
    assert len(win6_hdr) <= win6_end - win6_off
    buf[win6_off:win6_end] = win6_hdr + b"\x00" * (win6_end - win6_off - len(win6_hdr))

    # 1b. Repack 48 NUL-terminated strings (39 ptr-table + 9 immediate-ptr; idx 47 shares idx 0)
    ptr_entries: list[tuple[int, int, bytes]] = [
        (0, 0x834D, b"BET\rEXIT"),
        (1, 0x8356, b"HIT\rSTAY"),
        (2, 0x835F, b"YES\rNO"),
        (3, 0x8369, b"HIGH\rLOW"),
        (4, 0x8372, b"PLAY\rQUIT"),
        (5, 0x837A, b"Not enough CT!\rCome back with\x07more money..."),
        (6, 0x83AC, b"D-Pad: Set bet.\rUnit: 10CT."),
        (7, 0x83D6, b"Congrats,\r\x08!\x07Try Double Up?"),
        (8, 0x83FA, b"Over 7 (HIGH)\ror under (LOW)!"),
        (9, 0x841A, b"Play to double\ryour winnings!"),
        (10, 0x8433, b"Nice, \x08!\r  JACKPOT!!!"),
        (11, 0x8454, b"Whoa, amazing!\rAre you psychic\x07or what,\r\x08?!"),
        (12, 0x847C, b"Whew, \x08...\rI'm no match\x07for you!"),
        (13, 0x849F, b"How do you keep\rwinning?!\x07Are you\rcheating?!"),
        (14, 0x84C2, b"Should've quit\rwhile ahead...\x07Tough luck,\r\x08..."),
        (15, 0x84E6, b"Sigh... That's\rjust how life\x07goes..."),
        (16, 0x850A, b"Heh, \x08,\ryou got greedy!"),
        (17, 0x8521, b"Don't give up!\rTry again!"),
        (18, 0x8535, b"A 7 is a draw!\rNothing happens"),
        (19, 0x8547, b"No running off\rwith my CT!\x07One more round?"),
        (20, 0x856C, b"Quitting now?!\rYou're no true\x07gambler!"),
        (21, 0x858F, b"We're just\rgetting started\x07One more try?"),
        (22, 0x85B1, b"KEEP\rDROP"),
        (23, 0x85BA, b"TAKE\rPASS"),
        (24, 0x87E3, b"Don't want the\rprize?"),
        (25, 0x87F6, b"Drop this item?"),
        (26, 0x8804, b"Inventory full!\rDrop an item!"),
        (27, 0x8823, b"You can't drop\rthis item!"),
        (28, 0x8858, b"Don't want the\rbooby prize?"),
        (29, 0x85C2, b"Nice, \x08!\x07Try Double Up?"),
        (30, 0x85E5, b"Impressive!\rLone wolf\x07\x08!!"),
        (31, 0x85F8, b"Tch... Lucky\rbastard..."),
        (32, 0x8612, b"Hmph... Just\rbeginner's\x07luck."),
        (33, 0x8636, b"Can't beat the\rthrill, eh,\x07\x08?"),
        (34, 0x8655, b"Too tense!\rRelax a little!"),
        (35, 0x867C, b"Still green,\r\x08...\x07Trying too hard\rmakes you lose!"),
        (36, 0x86A3, b"Aaargh! So bad!\rTry again soon!"),
        (37, 0x86C3, b"Easy come,\reasy go, right?"),
        (38, 0x86ED, b"You won!\rNice, \x08!\x07Double your\rwinnings in\x07Double Up?"),
    ]

    imm_entries: list[tuple[list[int], bytes, bytes]] = [
        ([0x8D23D5], bytes.fromhex("a934850aa987"), b"Bravo, \x08!\rBlackjacks: "),
        ([0x8D23E9], bytes.fromhex("a94d850aa987"), b" times!\x07You win a nice\rprize!\x07Your prize is:\x07"),
        ([0x8D24BF], bytes.fromhex("a984850aa987"), b'"'),
        ([0x8D24DA], bytes.fromhex("a987850aa987"), b'" x'),
        ([0x8D24FD], bytes.fromhex("a98c850aa987"), b"\rreceived!"),
        ([0x8D235A], bytes.fromhex("a996850aa987"), b"Heh... Looks\rlike you lost!\x07Here's a booby\rprize, \x08!\x07Your prize is:\x07"),
        ([0x8D2375, 0x8D2436], bytes.fromhex("a938850aa988"), b'"!'),
        ([0x8D2454], bytes.fromhex("a940850aa988"), b" of them!"),
        ([0x8D24ED], bytes.fromhex("a94a850aa988"), b"Got it!"),
        ([0x8D2440], bytes.fromhex("a952850aa988"), b'" x'),
    ]

    def validate_casino_str(s: bytes) -> None:
        line_len = 0
        for b in s:
            if b in (0x07, 0x0D):
                assert line_len <= 15, f"Casino line >15 chars ({line_len}): {s!r}"
                line_len = 0
            elif b == 0x08:
                line_len += 6  # 'Pakkun'
            else:
                assert 0x20 <= b <= 0x7A, f"Unsafe casino byte 0x{b:02X} in {s!r}"
                line_len += 1
        assert line_len <= 15, f"Casino line >15 chars ({line_len}): {s!r}"

    pool_start, pool_end = 0x8D334D, 0x8D386E
    cur = pool_start

    # Check idx 47 (0x8D325E) matches idx 0 ($834D)
    assert int.from_bytes(orig[0x8D325E:0x8D3260], "little") == 0x834D, "Unexpected casino ptr[47]"

    for idx, orig_va, text in ptr_entries:
        validate_casino_str(text)
        pt_off = 0x8D3200 + idx * 2
        assert int.from_bytes(orig[pt_off : pt_off + 2], "little") == orig_va, (
            f"Unexpected casino ptr[{idx}] at 0x{pt_off:06X}"
        )
        new_va = 0x8000 + (cur - 0x8D3000)
        buf[pt_off : pt_off + 2] = new_va.to_bytes(2, "little")
        if idx == 0:
            buf[0x8D325E:0x8D3260] = new_va.to_bytes(2, "little")
        buf[cur : cur + len(text) + 1] = text + b"\x00"
        cur += len(text) + 1

    for refs, orig_seq, text in imm_entries:
        validate_casino_str(text)
        new_va = 0x8000 + (cur - 0x8D3000)
        lo, hi = new_va & 0xFF, (new_va >> 8) & 0xFF
        new_seq = bytes([0xA9, lo, 0x85, 0x0A, 0xA9, hi])
        for ref_off in refs:
            assert orig[ref_off : ref_off + 6] == orig_seq, (
                f"Unexpected casino imm seq at 0x{ref_off:06X}: {orig[ref_off:ref_off+6].hex()}"
            )
            buf[ref_off : ref_off + 6] = new_seq
        buf[cur : cur + len(text) + 1] = text + b"\x00"
        cur += len(text) + 1

    assert cur <= pool_end, f"Casino strings overflow: 0x{cur:06X} > 0x{pool_end:06X}"
    buf[cur:pool_end] = b"\x00" * (pool_end - cur)

    # 1c. Restore Bank 0x78 (+$10 English text engine + DTE table) on casino exit
    assert orig[0x8D1293:0x8D1297] == bytes.fromhex("68534060"), (
        f"Unexpected casino exit epilogue: {orig[0x8D1293:0x8D1297].hex()}"
    )
    buf[0x8D1293:0x8D1297] = bytes.fromhex("4c0080ea")  # JMP $8000; NOP

    casino_exit_restore = bytes.fromhex(
        "685340"          # PLA; TAM #$40
        "a90085fc"        # LDA #$00; STA $FC (CL)
        "a90985fd"        # LDA #$09; STA $FD (CH)
        "a9ae85fe"        # LDA #$AE; STA $FE (DL -> sector 2478)
        "a90485ff"        # LDA #$04; STA $FF (DH = $04 bank mode)
        "a90485f8"        # LDA #$04; STA $F8 (AL = 4 sectors = 8KB)
        "ad5a2885fa"      # LDA $285A; STA $FA (BL = Bank 0x78)
        "2009e0"          # JSR $E009 (CD_READ)
        "0900d0e0"        # ORA #$00; BNE $8003 (retry)
        "a9ff8d6131"      # LDA #$FF; STA $3161 (invalidate cached casino overlay)
        "8d6231"          # STA $3162 (clear active event overlay so $4DEE doesn't clobber $3165)
        "8d5f31"          # STA $315F (invalidate cached battle overlay)
        "60"              # RTS
    )
    assert all(b == 0xFF for b in orig[0x8D3000 : 0x8D3000 + len(casino_exit_restore)]), (
        "Casino Bank 0x76 $8000 cave not 0xFF!"
    )
    buf[0x8D3000 : 0x8D3000 + len(casino_exit_restore)] = casino_exit_restore

    return 1 + len(ptr_entries) + len(imm_entries), cur - pool_start


def main() -> None:
    orig = SRC_BIN.read_bytes()
    buf = bytearray(orig)
    db = json.loads(DB_PATH.read_text(encoding="utf-8"))

    # Precompute item pointer table ($A000..$A1FB in S00038) and rel+19 icon offsets
    item_icon_offsets: set[int] = set()
    item_base = 38 * SEC_SIZE
    item_ptrs: list[int] = []
    for i in range(260):
        ptr = struct.unpack_from("<H", orig, item_base + i * 2)[0]
        if ptr == 0xFFFF:
            break
        item_ptrs.append(ptr)
        rel = ptr - 0xA000
        if 0 <= rel < 5 * SEC_SIZE - 20:
            item_icon_offsets.add(item_base + rel + 19)
    assert len(item_ptrs) == 254, f"Expected 254 items, got {len(item_ptrs)}"

    # Precompute all dialogue script pointer targets so Mode-1/3 slack reclamation never clobbers a target
    dlg_ptr_targets: dict[str, set[int]] = {}
    for k in range(18):
        s = 1890 + 8 * k
        bname = f"S{s:05d}..S{s+7:05d}"
        b_off = s * SEC_SIZE
        blk = orig[b_off : b_off + 8 * SEC_SIZE]
        tgts: set[int] = set()
        for off in range(len(blk) - 2):
            if blk[off] in (0x01, 0x04):
                val = struct.unpack_from("<H", blk, off + 1)[0]
                if 0xA000 <= val <= 0xDFFF:
                    tgts.add(b_off + (val - 0xA000))
        dlg_ptr_targets[bname] = tgts

    cat_order = {
        "enemies_and_battle": 0,
        "system_ui": 1,
        "items_equips": 2,
        "locations": 3,
        "dialogue": 4,
        "kotobuki": 5,
    }
    valid_entries = [e for e in db["entries"] if is_valid_entry(e)]

    # Match all 254 item records ($A200..$C26A) so they can be repacked contiguously in +$09..+$0A
    idx_to_item_entry: dict[int, dict[str, Any]] = {}
    for idx, ptr in enumerate(item_ptrs):
        name_start = item_base + (ptr - 0xA000) + 20
        name_end = orig.find(b"\x00", name_start)
        for e in valid_entries:
            if e["category"] == "spells":
                continue
            if any(name_start - 1 <= occ["file_offset"] <= name_end for occ in e["occurrences"]):
                idx_to_item_entry[idx] = e
                break
    assert len(idx_to_item_entry) == 254, f"Unmatched items: {[i for i in range(254) if i not in idx_to_item_entry]}"

    non_spell_raw = sorted(
        [e for e in valid_entries if e["category"] != "spells"],
        key=lambda e: (cat_order.get(e["category"], 9), e["id"]),
    )
    spells = [e for e in valid_entries if e["category"] == "spells"]

    # 1. Assign TL Note IDs and build raw pre-DTE byte streams (filtering overlaps & repacked item-table spans)
    tl_notes_runtime: dict[str, dict[str, str]] = {}
    note_id_counter = 1
    non_spell: list[dict[str, Any]] = []
    pre_dte_streams: list[bytes] = []
    snapped_occs_per_entry: list[list[tuple[int, int]]] = []
    patched_ranges: list[tuple[int, int]] = []
    stats = Counter()

    def overlaps(a0: int, a1: int) -> bool:
        return any(not (a1 <= b0 or a0 >= b1) for b0, b1 in patched_ranges)

    for e in non_spell_raw:
        snapped_list: list[tuple[int, int]] = []
        any_needs_cr = False
        for occ in e["occurrences"]:
            if item_base + 0x0200 <= occ["file_offset"] < item_base + 0x226A:
                continue
            foff, rlen, needs_cr = snap_occurrence_span(
                orig, occ["file_offset"], e["raw_byte_len"], e["category"], item_icon_offsets
            )
            if overlaps(foff, foff + rlen):
                stats["skipped_overlap"] += 1
                continue
            patched_ranges.append((foff, foff + rlen))
            snapped_list.append((foff, rlen))
            if needs_cr:
                any_needs_cr = True
        if not snapped_list:
            continue

        en_text = e["en"]
        if e["category"] in ("dialogue", "kotobuki"):
            en_text = wrap_dialogue_en(en_text, e.get("speaker_en"))
        raw_en = normalize_en(en_text)

        if any_needs_cr and not raw_en.endswith((b"\x0d", b"\x07")):
            raw_en = raw_en + b"\x0d"

        tl = (e.get("tl_note") or "").strip()
        if tl:
            if note_id_counter in (0x00, 0xFF):
                note_id_counter += 1
            nid = note_id_counter
            note_id_counter += 1
            tl_notes_runtime[str(nid)] = {
                "id": e["id"],
                "speaker": e.get("speaker_en") or "",
                "tl_note": tl,
            }
            raw_en = bytes([0x04, nid]) + raw_en
        non_spell.append(e)
        snapped_occs_per_entry.append(snapped_list)
        pre_dte_streams.append(raw_en)

    # 2. Build 128 non-recursive DTE pairs weighted toward tight resident/battle/S01994 pools & item table
    dte_codes = (
        list(range(0xA0, 0xDE))
        + list(range(0xEB, 0xFD))
        + list(range(0x0E, 0x20))
        + list(range(0x88, 0xA0))
        + list(range(0xE0, 0xE6))
    )
    dte_pairs: list[tuple[int, int]] = []
    work_streams = list(pre_dte_streams)
    item_work_streams = [normalize_en(idx_to_item_entry[i]["en"]) for i in range(254)]

    for code in dte_codes:
        pc: Counter[tuple[int, int]] = Counter()
        for e, strm, slist in zip(non_spell, work_streams, snapped_occs_per_entry):
            min_rlen = min(r for _, r in slist)
            if len(strm) <= min_rlen:
                continue
            sec = slist[0][0] // SEC_SIZE
            bname = e.get("block", "")
            if bname == "S01994..S02001":
                w_mult = 35
            elif 10 <= sec <= 45:
                w_mult = 35
            elif sec in (2478, 2479, 2480, 2481):
                w_mult = 40
            else:
                w_mult = 1
            for j in range(len(strm) - 1):
                p0, p1 = strm[j], strm[j + 1]
                if j > 0 and strm[j - 1] == 0x04:
                    continue
                if 0x20 <= p0 <= 0x7E and 0x20 <= p1 <= 0x7E:
                    pc[(p0, p1)] += w_mult
        for istrm in item_work_streams:
            for j in range(len(istrm) - 1):
                p0, p1 = istrm[j], istrm[j + 1]
                if 0x20 <= p0 <= 0x7E and 0x20 <= p1 <= 0x7E:
                    pc[(p0, p1)] += 20
        if not pc:
            break
        best_p, _ = pc.most_common(1)[0]
        dte_pairs.append(best_p)
        pat = bytes(best_p)
        rep = bytes([code])
        new_work = []
        for strm in work_streams:
            if strm.startswith(b"\x04"):
                new_work.append(strm[:2] + strm[2:].replace(pat, rep))
            else:
                new_work.append(strm.replace(pat, rep))
        work_streams = new_work
        item_work_streams = [s.replace(pat, rep) for s in item_work_streams]

    # 2b. Repack all 254 item records ($A200..$C269 in S00038..S00042) and free $BE52..$BFFD & $C000..$C269!
    item_cur_va = 0xA200
    new_item_blob = bytearray()
    for idx in range(254):
        orig_rel = item_ptrs[idx] - 0xA000
        orig_p17 = struct.unpack_from("<H", orig, item_base + orig_rel + 17)[0]
        next_va = item_ptrs[idx + 1] if idx < 253 else orig_p17
        extra = orig[item_base + (orig_p17 - 0xA000) : item_base + (next_va - 0xA000)]
        hdr17 = orig[item_base + orig_rel : item_base + orig_rel + 17]
        icon_b = orig[item_base + orig_rel + 19]
        enc_name = item_work_streams[idx]
        new_p17 = item_cur_va + 20 + len(enc_name) + 1
        rec = hdr17 + struct.pack("<H", new_p17) + bytes([icon_b]) + enc_name + b"\x00" + extra
        struct.pack_into("<H", buf, item_base + idx * 2, item_cur_va)
        new_item_blob.extend(rec)
        item_cur_va += len(rec)
        stats["repacked_items"] += 1
    assert item_cur_va <= 0xBFFD, f"Repacked items exceeded +$09: ${item_cur_va:04X}"
    item_span_len = 0xC26A - 0xA200
    buf[item_base + 0x0200 : item_base + 0x0200 + len(new_item_blob)] = new_item_blob
    buf[item_base + 0x0200 + len(new_item_blob) : item_base + 0x0200 + item_span_len] = b"\xff" * (
        item_span_len - len(new_item_blob)
    )

    # 3. Assemble HuC6280 hooks & Bank +$10 engine/DTE block + BSS-safe split font + boot staging hook
    hook_info = build_kernel_patches(dte_pairs)
    kern_patches: dict[int, bytes] = hook_info["kernel_patches"]  # type: ignore[assignment]
    bank0c_blob: bytes = hook_info["bank0c_blob"]  # type: ignore[assignment]
    pool_start_va: int = hook_info["pool_start_va"]  # type: ignore[assignment]
    kern_end_va: int = hook_info["kern_end_va"]  # type: ignore[assignment]

    for s10_base in (2478, 7682):
        eng_off = s10_base * SEC_SIZE + (ENGINE_START - 0xC000)
        assert all(b == 0xFF for b in buf[eng_off : eng_off + len(bank0c_blob)]), f"S{s10_base} +$10 engine target not 0xFF!"
        buf[eng_off : eng_off + len(bank0c_blob)] = bank0c_blob

    font_lo_off = 10 * SEC_SIZE + FONT_LO_REL
    assert FONT_LO_REL + len(FONT_LO_BLOB) <= 0x1FA0, "FONT_LO_BLOB overlaps +$02 BSS ($7FA0)!"
    assert all(b == 0xFF for b in buf[font_lo_off : font_lo_off + len(FONT_LO_BLOB)]), "Bank +$02 font_lo target not 0xFF!"
    buf[font_lo_off : font_lo_off + len(FONT_LO_BLOB)] = FONT_LO_BLOB

    font_hi_off = 42 * SEC_SIZE + FONT_HI_REL
    assert FONT_HI_REL + len(FONT_HI_BLOB) <= 0x01C6, "FONT_HI_BLOB exceeds +$0A item cave!"
    assert all(b == 0xFF for b in buf[font_hi_off : font_hi_off + len(FONT_HI_BLOB)]), "Bank +$0A font_hi target not 0xFF!"
    buf[font_hi_off : font_hi_off + len(FONT_HI_BLOB)] = FONT_HI_BLOB

    boot_helper = bytes.fromhex("8d5a28432048434048ad59285320ad5a28534073f0baf0da0e0568534068532060")
    boot_helper_off = 2 * SEC_SIZE + 0x1F88
    assert all(b == 0xFF for b in buf[boot_helper_off : boot_helper_off + len(boot_helper)]), "Boot helper $5F88 not 0xFF!"
    buf[boot_helper_off : boot_helper_off + len(boot_helper)] = boot_helper
    boot_hook_off = 3 * SEC_SIZE + 0x02CE
    assert orig[boot_hook_off : boot_hook_off + 3] == b"\x8d\x5a\x28", "Unexpected STA $285A at S00003+0x2CE!"
    buf[boot_hook_off : boot_hook_off + 3] = b"\x20\x88\x5f"

    for k_sec in KERNEL_BASE_SECS:
        k_base_off = k_sec * SEC_SIZE
        for va, patch_bytes in kern_patches.items():
            off = k_base_off + (va - 0x4000)
            if va == 0x7353:
                assert all(b == 0xFF for b in buf[off : off + len(patch_bytes)]), f"S{k_sec} $7353 not FF!"
            buf[off : off + len(patch_bytes)] = patch_bytes

    # Widen narrow 12x12 menu window structs & fix SYS_0333
    assert buf[0x7BE6:0x7BEF] == bytes.fromhex("000205020200020200"), "Unexpected SYS_0106 window struct"
    buf[0x7BE7] = 0x05
    assert buf[0x1693E:0x16947] == bytes.fromhex("030203020400020400"), "Unexpected SYS_0298 window struct"
    buf[0x1693F] = 0x03

    # Translate Name Entry screen + Config speed/option labels (S00055 and copies S04931, S04939)
    name_rows_20 = [
        "ABCDEFGHIJabcdefghij",
        "KLMNOPQRSTklmnopqrst",
        "UVWXYZ    uvwxyz    ",
        "0123456789!?.  -'   ",
        "                    ",
        "               < \x01\x01\x01",
    ]
    disp_lines = [
        "ABCDE FGHIJ  abcde fghij",
        "KLMNO PQRST  klmno pqrst",
        "UVWXY Z      uvwxy z    ",
        "01234 56789  !?.   -'   ",
        "                        ",
        "                   < END  ",
    ]
    disp_blob = ("\r".join(disp_lines) + "\x00").encode("ascii")
    assert len(disp_blob) <= 174
    disp_padded = disp_blob + b"\x00" * (174 - len(disp_blob))

    col_major = bytearray()
    for col in range(20):
        for row in range(6):
            col_major.append(ord(name_rows_20[row][col]))
    assert len(col_major) == 120

    for base_sec in (55, 4931, 4939):
        base = base_sec * SEC_SIZE
        assert buf[base + 0x0702 : base + 0x0707] == b"\xb1\xb2\xb3\xb4\xb5"
        buf[base + 0x0702 : base + 0x07B0] = disp_padded
        buf[base + 0x08A2 : base + 0x091A] = bytes(col_major)
        assert buf[base + 0x097E : base + 0x0983] == b"\x96\xbc\x91\x4f\x00"
        buf[base + 0x097E : base + 0x0983] = b"Name\x00"
        assert buf[base + 0x0A0F : base + 0x0A11] == b"\xC9\x45"
        buf[base + 0x0A0F : base + 0x0A11] = b"\xC9\x01"
        assert buf[base + 0x0C1C : base + 0x0C1E] == b"\xC9\x45"
        buf[base + 0x0C1C : base + 0x0C1E] = b"\xC9\x01"
        assert buf[base + 0x0C2D : base + 0x0C30] == b"\xAD\x75\x9F"
        buf[base + 0x0C2D : base + 0x0C30] = b"\x4C\x4C\x73"

        assert buf[base + 0x0447 : base + 0x044B] == b"\x06\x02\x05\x06", f"Unexpected SYS_0333 hdr at S{base_sec}"
        buf[base + 0x0447] = 0x08

        for rel_off, orig_b, new_b in (
            (0x00E8, b"\x96\xb3\x82\xb5\x00\xff", b"None\x00\xff"),
            (0x00FD, b"\x97\x4c\x82\xe8\x00\xff", b"On  \x00\xff"),
            (0x0162, b"\x95\x81\x92\xca\x00\xff", b"Norm\x00\xff"),
            (0x017C, b"\x91\xac\x82\xa2\x00\xff", b"Fast\x00\xff"),
            (0x0196, b"\x8d\xc5\x91\xac\x00\xff", b"Max \x00\xff"),
            (0x01B0, b"\x92\x78\x82\xa2\x00\xff", b"Slow\x00\xff"),
        ):
            assert buf[base + rel_off : base + rel_off + len(orig_b)] == orig_b, f"Unexpected config label at S{base_sec}+0x{rel_off:X}"
            buf[base + rel_off : base + rel_off + len(new_b)] = new_b

    # Patch Save-slot " ﾅﾏｴ\r M P" label -> "Name\r M P"
    assert buf[0xFF48 : 0xFF53] == bytes.fromhex("20c5cfb40d204d205000ff"), "Unexpected Save-slot Name/MP bytes at 0xFF48"
    buf[0xFF48 : 0xFF4C] = b"Name"

    # Patch Spells header "\r 選択" at 0x08F20 -> "\r Cast"
    assert buf[0x08F20 : 0x08F26] == bytes.fromhex("0d20914991f0"), "Unexpected Spells header at 0x08F20"
    buf[0x08F20 : 0x08F26] = b"\r Cast"

    # 4. Patch fixed 12-byte spells (S00043)
    for e in spells:
        en_s = e["en"].replace("Ra-Chokeneck", "RaChokeneck")
        b_en = normalize_en(en_s)
        assert len(b_en) <= 11, f"Spell {e['id']} too long: {en_s!r}"
        foff = e["occurrences"][0]["file_offset"]
        buf[foff : foff + 12] = b_en + b"\x00" * (12 - len(b_en))

    # 4b. Patch fixed 12-byte spells in Sector 42 (0x1526B..0x157E7, stride 0x1A)
    s42_spells = (
        (0x1526B, "Teleport"),
        (0x15285, "Yan Flame"),
        (0x1529F, "Lin Thunder"),
        (0x152B9, "Yun Repair"),
        (0x152D3, "Run Shield"),
        (0x152ED, "Min Quake"),
        (0x15307, "Heal"),
        (0x15321, "Heal II"),
        (0x1533B, "Heal III"),
        (0x15355, "Full Heal"),
        (0x1536F, "Heal All"),
        (0x15389, "Revive"),
        (0x153A3, "Antidote"),
        (0x153BD, "Re-Paralyze"),
        (0x153D7, "Re-Moaify"),
        (0x153F1, "Clarity"),
        (0x1540B, "Fire"),
        (0x15425, "Fire II"),
        (0x1543F, "Fire III"),
        (0x15459, "Inferno"),
        (0x15473, "Ice"),
        (0x1548D, "Ice II"),
        (0x154A7, "Ice III"),
        (0x154C1, "Blizzard"),
        (0x154DB, "Bolt"),
        (0x154F5, "Bolt II"),
        (0x1550F, "Bolt III"),
        (0x15529, "Bolt Raid"),
        (0x15543, "Slash"),
        (0x1555D, "Slash II"),
        (0x15577, "Slash III"),
        (0x15591, "Tempest"),
        (0x155AB, "Quake"),
        (0x155C5, "Quake II"),
        (0x155DF, "Quake III"),
        (0x155F9, "Quake IV"),
        (0x15613, "QuakeGuard"),
        (0x1562D, "FireGuard"),
        (0x15647, "IceGuard"),
        (0x15661, "BoltGuard"),
        (0x1567B, "SlashGuard"),
        (0x15695, "Evade Up"),
        (0x156AF, "Barrier"),
        (0x156C9, "Barrier II"),
        (0x156E3, "Aim Up"),
        (0x156FD, "Aim Up II"),
        (0x15717, "Aim Up All"),
        (0x15731, "Power Up"),
        (0x1574B, "Power Up II"),
        (0x15765, "Magic Up"),
        (0x1577F, "Power Down"),
        (0x15799, "Def Down"),
        (0x157B3, "Mirage"),
        (0x157CD, "Sleep"),
        (0x157E7, "Silence"),
    )
    for foff, en_s in s42_spells:
        assert orig[foff] == 0x7B, f"Unexpected Sector 42 spell byte at 0x{foff:X}: {orig[foff]:#x}"
        b_en = normalize_en(en_s)
        assert len(b_en) <= 11, f"Sector 42 spell too long at 0x{foff:X}: {en_s!r}"
        buf[foff : foff + 12] = b_en + b"\x00" * (12 - len(b_en))

    # 5. Two-pass placement for all non-spell entries (reclaiming subpools safely without overwriting in Pass 2!)
    allocator = PoolAllocator(buf, pool_start_va, item_cur_va, kern_end_va)
    pending_redirects: list[tuple[dict[str, Any], bytes, list[tuple[int, int, bytes]]]] = []

    def donate_bra_slack(sec: int, s_off: int, e_off: int) -> None:
        if e_off - s_off + 1 < 6:
            return
        if 10 <= sec <= 45:
            bidx = (sec - 2) // 4
            pmode = BANK_IDX_TO_MODE.get(bidx)
            if pmode is not None:
                allocator.add_perm_subpool(pmode, (2 + 4 * bidx) * SEC_SIZE, s_off, e_off)
        elif sec in (2478, 2479, 2480, 2481):
            allocator.add_btl_shared_subpool(s_off, e_off)
        elif sec in (7682, 7683, 7684, 7685):
            allocator.add_btl_fb_subpool(s_off, e_off)

    # Pass 1: In-place writes & subpool registration (never clobbered in Pass 2!)
    for e, encoded, raw_en, snapped_list in zip(non_spell, work_streams, pre_dte_streams, snapped_occs_per_entry):
        overflow_occs: list[tuple[int, int, bytes]] = []
        for foff, rlen in snapped_list:
            sec = foff // SEC_SIZE
            jbra = detect_jsr_bra(orig, foff, rlen)
            in_place_bytes = raw_en if (e["category"] == "locations" and len(raw_en) <= rlen) else encoded
            if len(in_place_bytes) <= rlen:
                if jbra is not None and (10 <= sec <= 45 or sec in (2478, 2479, 2480, 2481, 7682, 7683, 7684, 7685)):
                    tail_orig, tgt_off = jbra
                    used = len(in_place_bytes) + len(tail_orig)
                    buf[foff : tgt_off] = in_place_bytes + tail_orig + b"\xff" * (tgt_off - foff - used)
                    donate_bra_slack(sec, foff + used, tgt_off - 1)
                elif (
                    10 <= sec <= 45
                    and e["category"] == "system_ui"
                    and orig[foff + rlen] == 0x00
                    and rlen - (len(in_place_bytes) + 1) >= 6
                    and foff >= 11
                    and (
                        (orig[foff - 3 : foff] == b"\x0c\x00\x00" and orig[foff - 6] == 0x00)
                        or (orig[foff - 1] == 0x00 and orig[foff - 4] == 0x00 and orig[foff - 9] <= 0x0F and 1 <= orig[foff - 8] <= 0x1E)
                    )
                ):
                    buf[foff : foff + rlen] = in_place_bytes + b"\x0b" + b"\x7d" * (rlen - len(in_place_bytes) - 1)
                    bidx = (sec - 2) // 4
                    pmode = BANK_IDX_TO_MODE.get(bidx)
                    if pmode is not None:
                        allocator.add_perm_subpool(pmode, (2 + 4 * bidx) * SEC_SIZE, foff + len(in_place_bytes) + 1, foff + rlen - 1)
                elif (
                    e["category"] == "dialogue"
                    and orig[foff + rlen] == 0x00
                    and rlen - (len(in_place_bytes) + 1) >= 6
                    and not any(foff < t < foff + rlen for t in dlg_ptr_targets.get(e["block"], set()))
                ):
                    buf[foff : foff + rlen] = in_place_bytes + b"\x0b" + b"\x7d" * (rlen - len(in_place_bytes) - 1)
                    allocator.add_dlg_subpool(e["block"], foff + len(in_place_bytes) + 1, foff + rlen - 1)
                else:
                    buf[foff : foff + rlen] = in_place_bytes + b"\x7d" * (rlen - len(in_place_bytes))
                stats["in_place"] += 1
            elif rlen < 4:
                buf[foff : foff + rlen] = encoded[:rlen]
                stats["truncated_lt4"] += 1
            else:
                if jbra is not None and (10 <= sec <= 45 or sec in (2478, 2479, 2480, 2481, 7682, 7683, 7684, 7685)):
                    tail_orig, tgt_off = jbra
                    used = 4 + len(tail_orig)
                    buf[foff : tgt_off] = b"\x7d" * 4 + tail_orig + b"\xff" * (tgt_off - foff - used)
                    donate_bra_slack(sec, foff + used, tgt_off - 1)
                    overflow_occs.append((foff, rlen, b"\x0a"))
                elif (
                    10 <= sec <= 45
                    and e["category"] == "system_ui"
                    and orig[foff + rlen] == 0x00
                    and foff >= 11
                    and (
                        (orig[foff - 3 : foff] == b"\x0c\x00\x00" and orig[foff - 6] == 0x00)
                        or (orig[foff - 1] == 0x00 and orig[foff - 4] == 0x00 and orig[foff - 9] <= 0x0F and 1 <= orig[foff - 8] <= 0x1E)
                    )
                ):
                    buf[foff : foff + rlen] = b"\x7d" * rlen
                    if rlen >= 10:
                        bidx = (sec - 2) // 4
                        pmode = BANK_IDX_TO_MODE.get(bidx)
                        if pmode is not None:
                            allocator.add_perm_subpool(pmode, (2 + 4 * bidx) * SEC_SIZE, foff + 4, foff + rlen - 1)
                    overflow_occs.append((foff, rlen, b"\x0b"))
                elif e["category"] == "dialogue" and orig[foff + rlen] == 0x00:
                    buf[foff : foff + rlen] = b"\x7d" * rlen
                    if rlen >= 10 and not any(foff < t < foff + rlen for t in dlg_ptr_targets.get(e["block"], set())):
                        allocator.add_dlg_subpool(e["block"], foff + 4, foff + rlen - 1)
                    overflow_occs.append((foff, rlen, b"\x0b"))
                else:
                    buf[foff : foff + rlen] = b"\x7d" * rlen
                    overflow_occs.append((foff, rlen, b"\x0a"))
        if overflow_occs:
            pending_redirects.append((e, encoded, overflow_occs))

    # Pass 2: Allocate redirects (resident/battle first so perm_pools serves its primary banks before any dialogue spill)
    pending_redirects.sort(key=lambda x: (1 if x[0]["category"] == "dialogue" else 0, -len(x[1])))
    for e, encoded, overflow_occs in pending_redirects:
        occ_stub_cache: dict[tuple[int, bytes], bytes] = {}
        for foff, _rlen, term_b in overflow_occs:
            sec = foff // SEC_SIZE
            if e["category"] == "locations" and 1378 <= sec <= 1549:
                cache_key = (1378 + 4 * ((sec - 1378) // 4), term_b)
            elif e["category"] == "enemies_and_battle" and 2466 <= sec <= 3313 and sec not in (2478, 2479, 2480, 2481):
                cache_key = ((sec - 2466) // 16, term_b)
            elif e["category"] == "enemies_and_battle" and sec >= 7682:
                cache_key = (7682, term_b)
            elif e["category"] == "kotobuki" and 4738 <= sec <= 5073:
                cache_key = (4738 + 16 * ((sec - 4738) // 16), term_b)
            else:
                cache_key = (-1, term_b)
            if cache_key not in occ_stub_cache:
                mode, addr = allocator.alloc(e["category"], e["block"], encoded + term_b, foff=foff)
                stub = bytes([0x05, mode, addr & 0xFF, (addr >> 8) & 0xFF])
                assert 0x00 not in stub and 0xFF not in stub, f"Bad stub byte in {stub.hex()}"
                occ_stub_cache[cache_key] = stub
                stats[f"redirect_mode_{mode}"] += 1
            buf[foff : foff + 4] = occ_stub_cache[cache_key]

    # 6. Hardcoded Status Drive inline strings (S00018..S00019)
    assert buf[0x097D1 : 0x097D7] == bytes.fromhex("96b382b500ff"), "Unexpected Drive None at 0x097D1"
    buf[0x097D1 : 0x097D7] = b"None\x00\xff"
    for off, orig_h, en_label in (
        (0x097EB, "97468fee00ff", b"Friendship\x0a"),
        (0x09805, "937797cd00ff", b"Effort\x0a"),
        (0x0981F, "8f9f979800ff", b"Victory\x0a"),
    ):
        assert buf[off : off + 6] == bytes.fromhex(orig_h), f"Unexpected Drive label at 0x{off:X}"
        mode, addr = allocator.alloc("system_ui", "S00018", en_label)
        stub = bytes([0x05, mode, addr & 0xFF, (addr >> 8) & 0xFF])
        assert 0x00 not in stub and 0xFF not in stub
        buf[off : off + 6] = stub + b"\x00\xff"

    # 6b. Fix standalone opening bracket `『\x00` after SYS_0177 (`"\rObtained!`) at 0x000D18D
    assert buf[0x000D18D : 0x000D190] == b"\x81\x77\x00", "Unexpected 『 at 0x000D18D"
    buf[0x000D18D : 0x000D190] = b'"\x7d\x00'

    # 7. Patch standalone 1-byte kana JSR $40FC battle/field particles in S00014..S00061 & S02478..S03320, S07680..S07690
    particle_map = {
        bytes.fromhex("ca20ff"): b"  \xff",
        bytes.fromhex("c60dff"): b" \r\xff",
        bytes.fromhex("ca0dff"): b" \r\xff",
        bytes.fromhex("a60dff"): b" \r\xff",
        bytes.fromhex("caff"): b" \xff",
        bytes.fromhex("c9ff"): b" \xff",
        bytes.fromhex("4d50a6ff"): b"MP \xff",
        bytes.fromhex("8177ff"): b' "\xff',
        bytes.fromhex("95aa906707ff"): b"Copy\x07\xff",
    }
    particle_count = 0
    for s_lo, s_hi in ((14, 45), (54, 61), (2478, 3320), (7680, 7690)):
        pos = s_lo * SEC_SIZE
        end_pos = (s_hi + 1) * SEC_SIZE
        while pos < end_pos:
            idx = orig.find(b"\x20\xfc\x40\x80", pos, end_pos)
            if idx == -1:
                break
            br_len = orig[idx + 4]
            so = idx + 5
            if so + br_len <= len(orig):
                raw_p = orig[so : so + br_len]
                if raw_p in particle_map and buf[so : so + br_len] == raw_p:
                    buf[so : so + br_len] = particle_map[raw_p]
                    particle_count += 1
            pos = idx + 1

    # 7b. Patch 15 inline JSR $6815 enemy special-attack strings in battle overlays (S02478..S03310, S07682)
    btl_6815_map = {
        bytes.fromhex("93c582cc91c182f0936682a282bd07ff"): "spat toxic saliva!<PAGE>",
        bytes.fromhex("837d83718d558c8207ff"): "paralyzing attack!<PAGE>",
        bytes.fromhex("90ce89bb8d558c8207ff"): "petrifying attack!<PAGE>",
        bytes.fromhex("898a82cc91a782f0908182ab82a982af82bd07ff"): "breathed flames!<PAGE>",
        bytes.fromhex("908190e182cc91a782f0908182ab82a982af82bd07ff"): "breathed a blizzard!<PAGE>",
        bytes.fromhex("8ac382a290ba82c582b382b382e282a282bd07ff"): "whispered sweetly!<PAGE>",
        bytes.fromhex("8e718ee789cc82f08fa582c182bd07ff"): "sang a lullaby!<PAGE>",
        bytes.fromhex("90b696bd97cd8b7a88f882b582bd07ff"): "drained life energy!<PAGE>",
        bytes.fromhex("90b8905f97cd8b7a88f882b582bd07ff"): "drained mental energy!<PAGE>",
        bytes.fromhex("96bd928697a682f092e189ba82b382b982bd07ff"): "lowered accuracy!<PAGE>",
        bytes.fromhex("96688ce497cd82f092e189ba82b382b982bd07ff"): "lowered defense!<PAGE>",
        bytes.fromhex("97cd82f082bd82df82bd07ff"): "focused its power!<PAGE>",
        bytes.fromhex("82cd82a882bd82af82d182f082a082b082bd07ff"): "let out a war cry!<PAGE>",
        bytes.fromhex("82cd8ea9949a82b582bd07ff"): "self-destructed!<PAGE>",
        bytes.fromhex("96688ce497cd82f083418362837682b382b982bd07ff"): "boosted its defense!<PAGE>",
    }
    btl_6815_stubs: dict[tuple[bool, bytes], bytes] = {}
    btl_6815_count = 0
    for s_lo, s_hi in ((2478, 3320), (7680, 7690)):
        pos = s_lo * SEC_SIZE
        end_pos = (s_hi + 1) * SEC_SIZE
        while pos < end_pos:
            idx = orig.find(b"\x20\x15\x68\x80", pos, end_pos)
            if idx == -1:
                break
            br_len = orig[idx + 4]
            so = idx + 5
            if so + br_len <= len(orig) and br_len >= 6:
                raw_p = orig[so : so + br_len]
                if raw_p in btl_6815_map and buf[so : so + br_len] == raw_p:
                    k6815 = (s_lo >= 7680, raw_p)
                    if k6815 not in btl_6815_stubs:
                        enc6815 = normalize_en(btl_6815_map[raw_p])
                        for _code, _pair in zip(dte_codes, dte_pairs):
                            enc6815 = enc6815.replace(bytes(_pair), bytes([_code]))
                        if len(enc6815) <= br_len - 1:
                            btl_6815_stubs[k6815] = enc6815 + b"\x7d" * (br_len - 1 - len(enc6815)) + b"\xff"
                        else:
                            b_lbl = "S07682" if s_lo >= 7680 else "S02478"
                            mode, addr = allocator.alloc(
                                "enemies_and_battle",
                                b_lbl,
                                enc6815 + b"\x0a",
                                foff=so if s_lo >= 7680 else None,
                            )
                            stub = bytes([0x05, mode, addr & 0xFF, (addr >> 8) & 0xFF])
                            assert 0x00 not in stub and 0xFF not in stub, f"Bad stub byte in {stub.hex()}"
                            btl_6815_stubs[k6815] = stub + b"\x7d" * (br_len - 5) + b"\xff"
                    buf[so : so + br_len] = btl_6815_stubs[k6815]
                    btl_6815_count += 1
            pos = idx + 1

    # 7c. Patch battle enemy defeat message table (11 strings x 54 overlays in S02481..S03313 & S07685)
    defeat_orig = (
        b"\x8e\x55\x82\xc1\x82\xbd\x00"                  # 散った (6B)
        b"\x90\xaf\x82\xc9\x82\xc8\x82\xc1\x82\xbd\x00"  # 星になった (10B)
        b"\x8a\x44\x82\xc9\x82\xc8\x82\xc1\x82\xbd\x00"  # 灰になった (10B)
        b"\x95\xf6\x82\xea\x97\x8e\x82\xbf\x82\xbd\x00"  # 崩れ落ちた (10B)
        b"\x94\x52\x82\xa6\x90\x73\x82\xab\x82\xbd\x00"  # 燃え尽きた (10B)
        b"\x8c\xcc\x8b\xbd\x82\xd6\x8b\x41\x82\xc1\x82\xbd\x00"  # 故郷へ帰った (12B)
        b"\x90\xac\x95\xa7\x82\xb5\x82\xbd\x00"          # 成仏した (8B)
        b"\x89\xf5\x8a\xb4\x82\xc9\x93\x4d\x82\xea\x82\xbd\x00"  # 快感に溺れた (12B)
        b"\x90\xaf\x82\xc9\x82\xc8\x82\xc1\x82\xbd\x00"  # 星になった (10B)
        b"\x95\x89\x82\xaf\x82\xf0\x94\x46\x82\xdf\x82\xbd\x00"  # 負けを認めた (12B)
        b"\x8b\x43\x90\xe2\x82\xb5\x82\xbd\x00"          # 気絶した (8B)
    )
    defeat_en = (
        b"fell!\x00\x00"
        b"vanished!\x00\x00"
        b"is ashes!\x00\x00"
        b"collapsed!\x00"
        b"burned up!\x00"
        b"went home!\x00\x00\x00"
        b"is gone!\x00"
        b"blissed out!\x00"
        b"vanished!\x00\x00"
        b"surrendered!\x00"
        b"fainted!\x00"
    )
    assert len(defeat_en) == len(defeat_orig) == 119, f"Defeat table len mismatch: {len(defeat_en)} vs {len(defeat_orig)}"
    defeat_count = 0
    pos = 0
    while True:
        idx = orig.find(defeat_orig, pos)
        if idx == -1:
            break
        buf[idx : idx + len(defeat_orig)] = defeat_en
        defeat_count += 1
        pos = idx + len(defeat_orig)
    assert defeat_count == 54, f"Expected 54 defeat tables, found {defeat_count}"

    # 7d. Patch all 81 remaining 0x1A <b1> <b2> <SJIS>\x00 enemy custom attack strings in battle overlays
    btl_1a_map: dict[bytes, bytes] = {
        bytes.fromhex("898a82f082cd82a282bd8149"): b"blew fire!",
        bytes.fromhex("96ad82c8835f8393835882f082a882c782c182bd8149"): b"did a weird dance!",
        bytes.fromhex("82b582d182ea91a782f082cd82a282bd8149"): b"blew numb breath!",
        bytes.fromhex("90b88b4382f08b7a82c182bd8149"): b"drained vigor!",
        bytes.fromhex("89d482cc8d8182e882f082dc82ab8e5582e782b582bd21"): b"spread floral scent!",
        bytes.fromhex("82d082c182a982a282bd8149"): b"scratched!",
        bytes.fromhex("82dc82c782ed82b582bd8149"): b"bewitched!",
        bytes.fromhex("97e28b4382f082cd82a282bd8149"): b"blew chill!",
        bytes.fromhex("8bad97f382c982d482f182c882ae82c182bd8149"): b"punched hard!",
        bytes.fromhex("9166918182ad8e6182e882c282af82bd81498149"): b"slashed swiftly!!",
        bytes.fromhex("90b98c9582c593cb82a282bd8149"): b"holy thrust!",
        bytes.fromhex("82a982b682c182bd8149"): b"bit!",
        bytes.fromhex("82a982dd82c282a282bd81498149"): b"bit down!!",
        bytes.fromhex("82b182e082e889cc82f082a482bd82c182bd8149"): b"sang a lullaby!",
        bytes.fromhex("82b382ed82e882dc82ad82c182bd8149"): b"groped wildly!",
        bytes.fromhex("82b582d182ea82e98363836f82f082bd82e782b582bd8149"): b"dripped numb spit!",
        bytes.fromhex("82bd82bd82ab82dc82ad82c182bd8149"): b"pummeled!",
        bytes.fromhex("82c782b682e582a482b782ad82a282f082a882c782c182bd8149"): b"did a loach dance!",
        bytes.fromhex("82cd82b382dd82c593ae82af82c882ad82b582bd8149"): b"pinned with claws!",
        bytes.fromhex("82d082c182cf82bd82a282bd81498149"): b"slapped hard!!",
        bytes.fromhex("82e282b382b582ad82a982f182be8149"): b"nibbled gently!",
        bytes.fromhex("835c83748367835e8362836082b582bd8149"): b"softly touched!",
        bytes.fromhex("835e835282c882ae82e882b582bd8149"): b"pounded wildly!",
        bytes.fromhex("83708393836082c582b582d182ea82b382b982bd8149"): b"numbed with a punch!",
        bytes.fromhex("8380836082c582b582ce82a282bd81498149"): b"lashed with whip!!",
        bytes.fromhex("8dc396b0834b835882f082e082e782b582bd8149"): b"leaked sleep gas!",
        bytes.fromhex("908190e182cc91a782f082cd82a282bd8149"): b"blew blizzard!",
        bytes.fromhex("926e8d9682cc89ce898a82f08cc482d182be82b582bd8149"): b"summoned hellfire!",
        bytes.fromhex("95bd8ee891c582bf82b582bd81498149"): b"slapped!!",
        bytes.fromhex("9053926e82e682a289cc90ba82f082cd82c182b582bd8149"): b"sang a sweet song!",
        bytes.fromhex("8b7d8f8a82f093cb82a282bd81498149"): b"struck vitals!!",
        bytes.fromhex("95fa8ecb945c89ce898a82f082cd82a282bd8149"): b"blew atomic fire!",
        bytes.fromhex("93c5906a82c58d558c8282b582bd8149"): b"poison sting!",
        bytes.fromhex("955882cc91a782f082cd82a282bd8149"): b"blew icy breath!",
        bytes.fromhex("8c8382b582ad82d082c182a982a282bd8149"): b"clawed fiercely!",
        bytes.fromhex("898a82cc91a782f082cd82a282bd8149"): b"blew fire!",
        bytes.fromhex("898a82f082cd82ab82be82b582bd81498149"): b"spat out flames!!",
        bytes.fromhex("8ac382a291a782f082cd82ab82a982af82bd8149"): b"blew sweet breath!",
        bytes.fromhex("8ac382a28d8182e882f08f6f82b582bd8149"): b"let out a scent!",
        bytes.fromhex("90ce89bb82b582e682a482c682b582bd81498149"): b"tried to petrify!!",
        bytes.fromhex("90b8905f97cd82f08b7a82c182bd8149"): b"drained MP!",
        bytes.fromhex("9166918182ad82c282a282bd8149"): b"struck fast!",
        bytes.fromhex("8cd28ad482f082b182b782c182bd8149"): b"rubbed groin!",
        bytes.fromhex("984191b182c593cb82a282bd81498149"): b"multi-thrust!!",
        bytes.fromhex("968297cd8b7a88f88f7082f08e6782c182bd8149"): b"used MP Drain!",
        bytes.fromhex("82a882d482b382c182bd8149"): b"clung on!",
        bytes.fromhex("82a982b382f089f182b582bd8149"): b"spun umbrella!",
        bytes.fromhex("82ad82ed82a68d9e82f182c597a382b382c882a281498149"): b"latched on tight!!",
        bytes.fromhex("82b582df82a082b082bd"): b"squeezed!",
        bytes.fromhex("82b582df82a082b082bd8149"): b"constricted!",
        bytes.fromhex("82bd82ab82dc82ad82c182bd8149"): b"bashed wildly!",
        bytes.fromhex("8358834c82f08ca982c482a282bd8149"): b"watched closely!",
        bytes.fromhex("837d837182b382b982bd8149"): b"paralyzed!",
        bytes.fromhex("8dc396b0834b835882f082cd82a282bd8149"): b"blew sleep gas!",
        bytes.fromhex("8dc396b0946782f082cd82c182b582bd8149"): b"sent sleep waves!",
        bytes.fromhex("97e28b4382cc91a782f082cd82a282bd8149"): b"blew cold breath!",
        bytes.fromhex("8ba982d190ba82f082a082b082bd81498149"): b"let out a shriek!!",
        bytes.fromhex("908190e182f08b4e82b182b582bd8149"): b"conjured snow!",
        bytes.fromhex("89c682d68b4182c182bd8149"): b"went home!",
        bytes.fromhex("8bad97f382c982bd82bd82a282bd8149"): b"struck hard!",
        bytes.fromhex("8bad97f382c982bd82bd82a282bd81498149"): b"struck hard!!",
        bytes.fromhex("8bad97f382c982d082c182a982a282bd8149"): b"clawed hard!",
        bytes.fromhex("8bad97f382c982d082c182cf82bd8149"): b"slapped hard!",
        bytes.fromhex("8bad97f382c98e6182e882c282af82bd81498149"): b"slashed fiercely!!",
        bytes.fromhex("93c582f082cd82a282bd8149"): b"spat poison!",
        bytes.fromhex("93c5834c836f82c582a982b682c182bd8149"): b"venom fang bite!",
        bytes.fromhex("93c58f6082f082d382ab8f6f82b582bd8149"): b"sprayed venom!",
        bytes.fromhex("93c596b682f082d382a282bd8149"): b"blew poison!",
        bytes.fromhex("93c596b682f082d382ab82a082b082bd8149"): b"blew poison mist!",
        bytes.fromhex("899895a882f082cd82ab82be82b582bd8149"): b"spewed filth!",
        bytes.fromhex("8c8382b582ad8e6182c182bd81498149"): b"slashed hard!!",
        bytes.fromhex("89ce82f082cd82a282bd8149"): b"blew flame!",
        bytes.fromhex("89ce928c82f08cc482d182be82b582bd8149"): b"called firestorm!",
        bytes.fromhex("898a82f082cd82a282bd81498149"): b"blew fire!!",
        bytes.fromhex("89e582c582a982b682c182bd8149"): b"fang bite!",
        bytes.fromhex("90ce89bb82b582e682a482c682b582bd8149"): b"tried to petrify!",
        bytes.fromhex("8e8582f082cd82a282bd8149"): b"shot silk!",
        bytes.fromhex("8c8c82f08b7a82c182bd8149"): b"drank blood!",
        bytes.fromhex("93a682b082be82b582bd8149"): b"ran away!",
        bytes.fromhex("906a82c58e6882b582bd8149"): b"stung!",
        bytes.fromhex("96c282ab90ba82f082a082b082bd8149"): b"let out a cry!",
    }
    for k, v in btl_1a_map.items():
        assert len(v) <= len(k), f"btl_1a_map entry too long: {v!r} ({len(v)}) > {len(k)}"
    btl_1a_count = 0
    for s_lo, s_hi in ((2478, 3320), (7680, 7690)):
        pos = s_lo * SEC_SIZE
        end_pos = (s_hi + 1) * SEC_SIZE
        while pos < end_pos:
            idx = orig.find(b"\x1a", pos, end_pos)
            if idx == -1 or idx + 4 >= end_pos:
                break
            nul = orig.find(b"\x00", idx + 3, min(end_pos, idx + 45))
            if nul != -1:
                raw_p = orig[idx + 3 : nul]
                if raw_p in btl_1a_map and buf[idx + 3 : nul] == raw_p:
                    en_b = btl_1a_map[raw_p]
                    buf[idx + 3 : nul] = en_b + b"\x7d" * (len(raw_p) - len(en_b))
                    btl_1a_count += 1
            pos = idx + 1

    # 7e. Patch untranslated \x1c<JP>\x00 area banners & corrupted location prefixes in S01370..S01550
    loc_inplace_4b = {
        bytes.fromhex("836f815b"): b"Bar\x7d",
        bytes.fromhex("82508a4b"): b"1F\x7d\x7d",
        bytes.fromhex("82518a4b"): b"2F\x7d\x7d",
        bytes.fromhex("82528a4b"): b"3F\x7d\x7d",
        bytes.fromhex("82538a4b"): b"4F\x7d\x7d",
        bytes.fromhex("89ae8fe3"): b"Roof",
        bytes.fromhex("93b48c41"): b"Cave",
        bytes.fromhex("8ef08fea"): b"Pub\x7d",
        bytes.fromhex("985389ae"): b"Jail",
        bytes.fromhex("91718cc9"): b"Shed",
        bytes.fromhex("96af89c6"): b"Home",
    }
    loc_redirect_4b = {
        bytes.fromhex("89d489ae"): "Flower Shop",
        bytes.fromhex("905f9361"): "Shrine",
    }
    loc_redirect_stubs: dict[tuple[int, bytes], bytes] = {}
    loc_banner_count = 0
    pos = 1370 * SEC_SIZE
    end_pos = 1550 * SEC_SIZE
    while pos < end_pos:
        idx = orig.find(b"\x1c", pos, end_pos)
        if idx == -1 or idx + 6 > end_pos:
            break
        if orig[idx + 5] == 0x00:
            raw_p = orig[idx + 1 : idx + 5]
            if raw_p in loc_inplace_4b and buf[idx + 1 : idx + 5] == raw_p:
                buf[idx + 1 : idx + 5] = loc_inplace_4b[raw_p]
                loc_banner_count += 1
            elif raw_p in loc_redirect_4b and buf[idx + 1 : idx + 5] == raw_p:
                sec = idx // SEC_SIZE
                m_s0 = 1378 + 4 * ((sec - 1378) // 4) if 1378 <= sec <= 1549 else -1
                ck = (m_s0, raw_p)
                if ck not in loc_redirect_stubs:
                    enc_loc = normalize_en(loc_redirect_4b[raw_p])
                    for _c, _p in zip(dte_codes, dte_pairs):
                        enc_loc = enc_loc.replace(bytes(_p), bytes([_c]))
                    mode, addr = allocator.alloc("locations", f"S{sec:05d}", enc_loc + b"\x0b", foff=idx + 1)
                    stub = bytes([0x05, mode, addr & 0xFF, (addr >> 8) & 0xFF])
                    assert 0x00 not in stub and 0xFF not in stub, f"Bad stub byte in {stub.hex()}"
                    loc_redirect_stubs[ck] = stub
                buf[idx + 1 : idx + 5] = loc_redirect_stubs[ck]
                loc_banner_count += 1
        pos = idx + 1

    # Sector-boundary-straddling \x1c area names & mid-string corrupted location prefixes in S01370..S01550
    exact_loc_fixes: list[tuple[int, bytes, str | bytes]] = [
        # Sector-boundary \x1c area names
        (0x02BE7F9, bytes.fromhex("838983438375836e83458358"), b"Live House\x7d\x7d"),
        (0x02C27FA, bytes.fromhex("838983438375836e83458358"), b"Live House\x7d\x7d"),
        (0x02DE7F9, bytes.fromhex("836883898362834f835883678341"), b"Drugstore\x7d\x7d\x7d\x7d\x7d"),
        # Corrupted mid-string location prefixes (start at exact Japanese start byte, preserve map header bytes!)
        (0x02B696A, bytes.fromhex("cac5d420c920bfc4"), "Outside Flower Shop"),
        (0x02B698B, bytes.fromhex("baafc4b3d420c920bfc4"), "Outside Antique Shop"),
        (0x02B8708, bytes.fromhex("7bbcdecadfddb8de7d"), b"Zipangu\x7d\x7d"),
        (0x02B87AC, bytes.fromhex("7bd4dd7dc9207bc3dea8bdba7dc920bfc4"), "Outside Yang's Disco"),
        (0x02BC732, bytes.fromhex("7bbedab0c87d"), b"Selene"),
        (0x02BEB0E, bytes.fromhex("7bb7ddb8debd7d"), b"Kings\x7d\x7d"),
        (0x02C075B, bytes.fromhex("7bb1c3a8afb87d"), b"Attic\x7d\x7d"),
        (0x02C0952, bytes.fromhex("7bc3dea8bdba7dc9bfc4"), "Outside the Disco"),
        (0x02C0C50, bytes.fromhex("7bb7ddb8debd7d"), b"Kings\x7d\x7d"),
        (0x02CE864, bytes.fromhex("83578383834f838c815b8393"), b"Jagrain\x7d\x7d\x7d\x7d\x7d"),
        (0x02CE878, bytes.fromhex("8375838a8367838982cc8fe9"), "Vritra Castle"),
        (0x02CE889, bytes.fromhex("836883818358836583428362834e"), b"Domestic\x7d\x7d\x7d\x7d\x7d\x7d"),
        (0x02D0861, bytes.fromhex("834183828368815b838b"), b"Amodor\x7d\x7d\x7d\x7d"),
        (0x02D27FA, bytes.fromhex("7bccaab2a5cfb0c3dea8bd7d"), b"Fei Mardis\x7d\x7d"),
        (0x02D284A, bytes.fromhex("836f815b834e838983938355"), b"Barkranza\x7d\x7d\x7d"),
        (0x02D285B, bytes.fromhex("836f815b834e838983938355"), b"Barkranza\x7d\x7d\x7d"),
        (0x02D286D, bytes.fromhex("8341835883898fe9"), "Asura Castle"),
        (0x02D288D, bytes.fromhex("834f838a83418358"), b"Grias\x7d\x7d\x7d"),
        (0x02D4854, bytes.fromhex("838d834e83678145837d815b836683428358"), b"Rocto Mardis\x7d\x7d\x7d\x7d\x7d\x7d"),
        (0x02D48A0, bytes.fromhex("8374834683438145837d815b836683428358"), b"Fei Mardis\x7d\x7d\x7d\x7d\x7d\x7d\x7d\x7d"),
        (0x02D48B8, bytes.fromhex("837583898374837d815b8fe9"), "Brahma Castle"),
        (0x02D8833, bytes.fromhex("7bccded8c4d77dc9bcdb20c920bfc47d"), "Outside Vritra's Castle"),
        (0x02DC806, bytes.fromhex("836f815b838c836a8341926e95fb"), b"Barenia Region"),
        (0x02D8704, bytes.fromhex("926e89ba82508a4b"), b"B1F\x7d\x7d\x7d\x7d\x7d"),
        (0x02DC706, bytes.fromhex("926e89ba82508a4b"), b"B1F\x7d\x7d\x7d\x7d\x7d"),
    ]
    for foff, orig_b, repl in exact_loc_fixes:
        assert orig[foff : foff + len(orig_b)] == orig_b, f"Unexpected orig bytes at 0x{foff:07X}"
        if isinstance(repl, bytes):
            assert len(repl) == len(orig_b), f"Length mismatch at 0x{foff:07X}: {len(repl)} vs {len(orig_b)}"
            buf[foff : foff + len(orig_b)] = repl
        else:
            enc_repl = normalize_en(repl)
            for _c, _p in zip(dte_codes, dte_pairs):
                enc_repl = enc_repl.replace(bytes(_p), bytes([_c]))
            mode, addr = allocator.alloc("locations", f"S{foff // SEC_SIZE:05d}", enc_repl + b"\x0a", foff=foff)
            stub = bytes([0x05, mode, addr & 0xFF, (addr >> 8) & 0xFF])
            assert 0x00 not in stub and 0xFF not in stub, f"Bad stub byte in {stub.hex()}"
            buf[foff : foff + len(orig_b)] = stub + b"\x7d" * (len(orig_b) - 4)
        loc_banner_count += 1

    # Restore 6-byte pointer table at 0x02DE700 clobbered by LOC_0215 and write Twilanea Region cleanly at 0x02DE706
    assert orig[0x02DE700 : 0x02DE716] == bytes.fromhex("fcd853d748d88367834483438389836c8341926e95fb")
    buf[0x02DE700 : 0x02DE706] = orig[0x02DE700 : 0x02DE706]
    buf[0x02DE706 : 0x02DE716] = b"Twilanea Region\x7d"
    loc_banner_count += 1

    # 7f. Patch fixed-stride shop header table (SYS_0286) & party default names in all 9 kernel/sec-8 copies
    shop_table = (
        b" " * 16 +                 # +0  ($D2E1): 16-byte space clear template (TII $D2E1, $D2BB, $0010)
        b"Boutique        " +       # +16 ($D2F1): shop_id 0
        b"Drugstore       " +       # +32 ($D301): shop_id 1
        b"Weapon Shop     " +       # +48 ($D311): shop_id 2
        b"Thank you!       "        # +64 ($D321): shop_id 3 (17 bytes, ends at 0x16331 before \x00)
    )
    assert len(shop_table) == 81
    buf[0x162E1 : 0x162E1 + 81] = shop_table

    PARTY_NAME_SECS = [8, 73, 7144, 7209, 7304, 7369, 7464, 7529, 7624]
    orig_tii = bytes.fromhex("733b733c3008007343737c300b00734e73bc300500")
    new_tii = bytes.fromhex("733b733c3008007343737c300700734a73bc300900")
    party_names = b"Pakkun\x09\x00" + b"Jonjon\x09" + b"Nekketsu\x09"
    assert len(party_names) == 24
    for p_sec in PARTY_NAME_SECS:
        tii_off = p_sec * SEC_SIZE + 0x2CC
        name_off = p_sec * SEC_SIZE + 0x33B
        assert orig[tii_off : tii_off + 21] == orig_tii, f"S{p_sec} TII mismatch!"
        buf[tii_off : tii_off + 21] = new_tii
        buf[name_off : name_off + 24] = party_names

    casino_count, casino_used = patch_casino_overlay(orig, buf)
    print(f"Patched casino overlay: {casino_count} strings ({casino_used}/1313B used)")

    # 8. Mirror +$01 cave across kernel copies, mirror Field Restore (+$0D/+$0E), and replicate +$10 engine+shared pool
    k1_cave_s = kern_end_va - 0x6000
    k1_cave_blob = bytes(buf[6 * SEC_SIZE + k1_cave_s : 6 * SEC_SIZE + 0x1464])
    for k_sec in KERNEL_BASE_SECS[1:]:
        dst_k1 = (k_sec + 4) * SEC_SIZE + k1_cave_s
        buf[dst_k1 : dst_k1 + len(k1_cave_blob)] = k1_cave_blob

    mirrored_secs = 0
    for off_s in range(4):
        src_d = bytes(buf[(54 + off_s) * SEC_SIZE : (55 + off_s) * SEC_SIZE])
        for dst_s in (4930 + off_s, 4938 + off_s):
            buf[dst_s * SEC_SIZE : (dst_s + 1) * SEC_SIZE] = src_d
            mirrored_secs += 1
        src_e = bytes(buf[(58 + off_s) * SEC_SIZE : (59 + off_s) * SEC_SIZE])
        dst_e = 4934 + off_s
        buf[dst_e * SEC_SIZE : (dst_e + 1) * SEC_SIZE] = src_e
        mirrored_secs += 1

    # Replicate +$10 engine + shared Battle pool ($DAF0..$DFB5 = 1,222B) to all 54 Battle blocks,
    # and engine-only ($DAF0..$DF38 = 1,097B) to ALL 34 Event/Kotobuki/Field-Restore +$10 overlays (k=1..34) + Boot +$0F!
    eng_rel = ENGINE_START - 0xC000  # 0x1AF0
    shared_10_len = 0x1FB6 - eng_rel  # 1,222 bytes ($DAF0..$DFB5)
    shared_10_blob = bytes(buf[2478 * SEC_SIZE + eng_rel : 2478 * SEC_SIZE + 0x1FB6])
    full_btl10_blob = bytes(buf[2478 * SEC_SIZE : 2478 * SEC_SIZE + 0x1FB6])
    btl_rep_targets = [2478 + 16 * k for k in range(1, 53)] + [7682]
    for tgt_s in btl_rep_targets:
        if tgt_s != 7682:
            assert orig[tgt_s * SEC_SIZE : (tgt_s + 4) * SEC_SIZE] == orig[2478 * SEC_SIZE : 2482 * SEC_SIZE], f"Battle S{tgt_s} +$10 differs from S02478!"
            buf[tgt_s * SEC_SIZE : tgt_s * SEC_SIZE + 0x1FB6] = full_btl10_blob
        else:
            t_off = tgt_s * SEC_SIZE + eng_rel
            buf[t_off : t_off + shared_10_len] = shared_10_blob

    eng_only_targets = [4514 + 16 * k + 12 for k in range(1, 35)]
    for tgt_s in eng_only_targets:
        t_off = tgt_s * SEC_SIZE + eng_rel
        if tgt_s != 4942:
            assert all(b == 0xFF for b in orig[t_off : t_off + len(bank0c_blob)]), f"Engine S{tgt_s} +0x1AF0 not 0xFF in orig!"
        buf[t_off : t_off + len(bank0c_blob)] = bank0c_blob
    rep_targets = btl_rep_targets + eng_only_targets

    boot_stage_len = 0x1FFE - eng_rel  # 0x050E bytes ($BAF0..$BFFD -> $DAF0..$DFFD)
    boot_stage_off = 65 * SEC_SIZE + 0x02F0
    assert all(b == 0x00 for b in orig[boot_stage_off : boot_stage_off + boot_stage_len]), "Boot stage S65+0x2F0 not 0x00!"
    buf[boot_stage_off : boot_stage_off + boot_stage_len] = bank0c_blob + b"\xff" * (boot_stage_len - len(bank0c_blob))

    DST_BIN.write_bytes(buf)

    runtime_meta = {
        "addr_tl_store": hook_info["addr_tl_store"],
        "addr_d1_new": hook_info["addr_d1_new"],
        "addr_d1_entry": hook_info["addr_d1_entry"],
        "addr_d2_entry": hook_info["addr_d2_entry"],
        "addr_tl_note_id": hook_info["addr_tl_note_id"],
        "notes": tl_notes_runtime,
    }
    TL_RUNTIME_PATH.write_text(json.dumps(runtime_meta, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Wrote {DST_BIN} ({len(buf):,} bytes)")
    print(f"Wrote {TL_RUNTIME_PATH} ({len(tl_notes_runtime)} TL notes, tl_store=${hook_info['addr_tl_store']:04X}, d1_new=${hook_info['addr_d1_new']:04X})")
    print(f"Kernel hook: {hook_info['kern_bytes']}B (free_left={hook_info['kern_free_left']}B) | Bank +$10 engine+DTE: {pool_start_va - ENGINE_START}B | DTE pairs: {len(dte_pairs)}")
    print(f"Repacked items end: ${item_cur_va:04X} | Patched particles: {particle_count} | Patched JSR $6815: {btl_6815_count} ({len(btl_6815_stubs)} unique) | +$10 targets: {len(rep_targets) + 1}")
    print("Placement stats:", dict(stats))
    print(f"  Battle +$10 shared remaining: {sum(max(0, p['end'] - p['cur'] + 1) for p in allocator.btl_shared_pools)}B")
    print(f"  Perm resident (Modes 4..14) remaining: {sum(max(0, p['end'] - p['cur'] + 1) for p in allocator.perm_pools)}B")


if __name__ == "__main__":
    main()
