"""Generate context-aware ~60-item translation batches under translation/batches_in/."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "translation" / "aurora_script_db.json"
GLOSSARY_PATH = ROOT / "translation" / "glossary.json"
BATCHES_IN_DIR = ROOT / "translation" / "batches_in"
BATCH_SIZE = 60
CTX_WINDOW = 6


def compact_ctx(entry: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": entry["id"],
        "speaker_jp": entry.get("speaker_jp"),
        "jp_clean": entry["jp_clean"],
    }


def compact_item(entry: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": entry["id"],
        "category": entry["category"],
        "speaker_jp": entry.get("speaker_jp"),
        "jp_clean": entry["jp_clean"],
        "raw_byte_len": entry["raw_byte_len"],
        "fixed_max_bytes": entry.get("fixed_max_bytes"),
        "required_tokens": {
            "hero": entry["jp_clean"].count("<HERO>"),
            "page": entry["jp_clean"].count("<PAGE>"),
        },
    }


def main() -> None:
    db = json.loads(DB_PATH.read_text(encoding="utf-8"))
    glossary = json.loads(GLOSSARY_PATH.read_text(encoding="utf-8"))
    core_terms: dict[str, str] = glossary["core_terms"]

    BATCHES_IN_DIR.mkdir(parents=True, exist_ok=True)
    for old in BATCHES_IN_DIR.glob("batch_*.json"):
        old.unlink()

    # Group pending entries by (category, block) for dialogue/kotobuki, and by category for small tables
    groups: list[tuple[str, str, list[dict[str, Any]]]] = []
    by_cat_block: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)

    for e in db["entries"]:
        if e.get("status") != "pending":
            continue
        cat = e["category"]
        blk = e["block"] if cat in ("dialogue", "kotobuki") else cat
        by_cat_block[(cat, blk)].append(e)

    for (cat, blk), items in by_cat_block.items():
        groups.append((cat, blk, items))

    batch_num = 1
    for cat, blk, group_items in groups:
        for start in range(0, len(group_items), BATCH_SIZE):
            chunk = group_items[start : start + BATCH_SIZE]
            prev_ctx = [compact_ctx(x) for x in group_items[max(0, start - CTX_WINDOW) : start]]
            next_ctx = [compact_ctx(x) for x in group_items[start + len(chunk) : start + len(chunk) + CTX_WINDOW]]

            combined_text = "\n".join(
                [x["jp_clean"] for x in prev_ctx]
                + [x["jp_clean"] for x in chunk]
                + [x["jp_clean"] for x in next_ctx]
            )
            matched_glossary = {jp: en for jp, en in core_terms.items() if jp in combined_text}

            batch_id = f"batch_{batch_num:03d}"
            payload = {
                "batch_id": batch_id,
                "category_summary": cat,
                "block": blk,
                "prev_context": prev_ctx,
                "items": [compact_item(x) for x in chunk],
                "next_context": next_ctx,
                "matched_glossary": matched_glossary,
            }
            (BATCHES_IN_DIR / f"{batch_id}.json").write_text(
                json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            batch_num += 1

    print(f"Generated {batch_num - 1} batches in {BATCHES_IN_DIR}")


if __name__ == "__main__":
    main()
