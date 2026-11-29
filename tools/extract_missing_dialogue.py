#!/usr/bin/env python3
"""Extract dialogue strings missed by extract_script.py (max_len=512 truncation) into batches."""

from __future__ import annotations

import json
import struct
from pathlib import Path
from typing import Any

from aq_text_codec import decode_aq_bytes
from extract_script import is_clean_japanese_entry, make_entry, read_cstr

ROOT = Path(__file__).resolve().parent.parent
BIN_PATH = ROOT / "work" / "track02_data.bin"
DB_PATH = ROOT / "translation" / "aurora_script_db.json"
BATCH_DIR = ROOT / "translation" / "missing_batches"
SEC_SIZE = 2048


def main() -> None:
    data = BIN_PATH.read_bytes()
    db = json.loads(DB_PATH.read_text(encoding="utf-8"))
    existing_offs = {o["file_offset"] for e in db["entries"] for o in e["occurrences"]}

    max_dlg_num = max(
        (int(e["id"].split("_")[1]) for e in db["entries"] if e["id"].startswith("DLG_")),
        default=0,
    )
    next_id = max_dlg_num + 1

    missed_entries: list[dict[str, Any]] = []
    for k in range(18):
        start_sec = 1890 + 8 * k
        base_off = start_sec * SEC_SIZE
        blk = data[base_off : base_off + 8 * SEC_SIZE]
        block_name = f"S{start_sec:05d}..S{start_sec+7:05d}"

        rel_to_ptrs: dict[int, list[int]] = {}
        for off in range(0, len(blk) - 2):
            if blk[off] in (0x01, 0x04):
                val = struct.unpack_from("<H", blk, off + 1)[0]
                if 0xA000 <= val <= 0xDFFF:
                    rel = val - 0xA000
                    res = read_cstr(blk, rel, max_len=4096, terminators=(0x00,))
                    if res and len(res[0]) >= 2:
                        dec = decode_aq_bytes(res[0], strict=True)
                        if dec and is_clean_japanese_entry(dec[1], min_jp=2):
                            rel_to_ptrs.setdefault(rel, []).append(base_off + off + 1)

        if not rel_to_ptrs:
            continue

        pool_start = min(rel_to_ptrs)
        pos = pool_start
        while pos < len(blk):
            if blk[pos] == 0xFF:
                break
            res = read_cstr(blk, pos, max_len=4096, terminators=(0x00,))
            if not res:
                break
            raw, term = res
            if len(raw) >= 2:
                dec = decode_aq_bytes(raw, strict=True)
                if dec and is_clean_japanese_entry(dec[1], min_jp=2):
                    file_off = base_off + pos
                    if file_off not in existing_offs:
                        ptrs = rel_to_ptrs.get(pos, [])
                        e = make_entry(
                            f"DLG_{next_id:04d}",
                            "dialogue",
                            block_name,
                            raw,
                            term,
                            [{"sector": file_off // SEC_SIZE, "file_offset": file_off, "ptr_offsets": ptrs}],
                        )
                        if e:
                            missed_entries.append(e)
                            next_id += 1
            pos += len(raw) + 1

    print(f"Extracted {len(missed_entries)} missed dialogue entries (DLG_{max_dlg_num+1:04d}..DLG_{next_id-1:04d})")

    BATCH_DIR.mkdir(parents=True, exist_ok=True)
    n_batches = 6
    chunk_size = (len(missed_entries) + n_batches - 1) // n_batches
    for b_idx in range(n_batches):
        chunk = missed_entries[b_idx * chunk_size : (b_idx + 1) * chunk_size]
        out_path = BATCH_DIR / f"batch_m{b_idx+1:02d}.json"
        out_path.write_text(json.dumps(chunk, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"  Wrote {out_path.name}: {len(chunk)} entries")


if __name__ == "__main__":
    main()
