"""Merge translated batches into translation/aurora_script_db.json, validate QA, and export docs."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "translation" / "aurora_script_db.json"
BATCHES_OUT_DIR = ROOT / "translation" / "batches_out"
TL_NOTES_PATH = ROOT / "translation" / "tl_notes_catalog.md"
DOCS_PATH = ROOT / "docs" / "translation_pipeline.md"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()

    db = json.loads(DB_PATH.read_text(encoding="utf-8"))
    by_id: dict[str, dict[str, Any]] = {e["id"]: e for e in db["entries"]}

    merged_count = 0
    for out_file in sorted(BATCHES_OUT_DIR.glob("batch_*.json")):
        data = json.loads(out_file.read_text(encoding="utf-8"))
        for row in data.get("translations", []):
            eid = row["id"]
            if eid not in by_id:
                continue
            entry = by_id[eid]
            entry["en"] = row["en"]
            entry["speaker_en"] = row.get("speaker_en") or None
            entry["tl_note"] = row.get("tl_note") or None
            entry["status"] = "translated" if entry["en"].strip() else "pending"
            merged_count += 1

    DB_PATH.write_text(json.dumps(db, ensure_ascii=False, indent=2), encoding="utf-8")

    entries = db["entries"]
    pending = [e for e in entries if e["status"] != "translated" or not e["en"].strip()]
    hero_err = [e for e in entries if e["jp_clean"].count("<HERO>") != e["en"].count("<HERO>")]
    page_err = [e for e in entries if e["jp_clean"].count("<PAGE>") != e["en"].count("<PAGE>")]
    notes = [e for e in entries if e.get("tl_note")]
    note_by_cat = Counter(e["category"] for e in notes)

    budget_flags = [
        e for e in entries if e.get("fixed_max_bytes") and len(e["en"].encode("ascii", errors="replace")) > e["fixed_max_bytes"]
    ]

    print(
        f"Merged={merged_count} Total={len(entries)} Pending={len(pending)} "
        f"HeroErr={len(hero_err)} PageErr={len(page_err)} TLNotes={len(notes)} FixedBudgetFlags={len(budget_flags)}"
    )

    # Export TL Notes catalog
    note_lines = [
        "# Aurora Quest — Translation Notes Catalog",
        "",
        f"Total `TL Note:` entries: **{len(notes)}** across {len(entries)} script entries.",
        "",
        "| Category | Count |",
        "| --- | ---: |",
    ]
    for cat, cnt in sorted(note_by_cat.items()):
        note_lines.append(f"| `{cat}` | {cnt} |")
    note_lines.append("")

    for e in notes:
        note_lines.extend([
            f"### {e['id']} (`{e['category']}`, `{e['block']}`)",
            f"- **JP:** {e['jp_clean'].replace(chr(10), ' / ')}",
            f"- **EN:** {e['en'].replace(chr(10), ' / ')}",
            f"- **TL Note:** {e['tl_note']}",
            "",
        ])
    TL_NOTES_PATH.write_text("\n".join(note_lines), encoding="utf-8")

    # Export pipeline docs
    DOCS_PATH.parent.mkdir(parents=True, exist_ok=True)
    DOCS_PATH.write_text(
        "\n".join([
            "# Aurora Quest Translation Pipeline",
            "",
            "## Files",
            "- `tools/aq_text_codec.py`: Hybrid CP932 + `{`/`}` Hiragana/Katakana mode decoder (`<HERO>`, `<PAGE>`).",
            "- `tools/extract_script.py`: Extracts all 6 binary text regions from `work/track02_data.bin` into `translation/aurora_script_db.json`.",
            "- `tools/build_glossary.py`: Generates locked 00s-fansub terminology in `translation/glossary.json`.",
            "- `tools/prepare_batches.py`: Slices pending entries into ~60-item context-aware batches in `translation/batches_in/`.",
            "- `tools/translate_workflow.py`: Antigravity `run_workflow` script (waves of 6 parallel agents, checkpointed in `translation/batches_out/`).",
            "- `tools/merge_translations.py`: Merges `batches_out/` into `translation/aurora_script_db.json`, verifies `<HERO>`/`<PAGE>` tokens, and exports `translation/tl_notes_catalog.md`.",
            "",
            "## Re-running or Editing",
            "1. To re-translate a specific batch, delete its `translation/batches_out/batch_XXX.json` and re-run `tools/translate_workflow.py`.",
            "2. Run `python3 tools/merge_translations.py --verify` to update `translation/aurora_script_db.json` and `translation/tl_notes_catalog.md`.",
        ]),
        encoding="utf-8",
    )

    if args.verify:
        assert len(pending) == 0, f"{len(pending)} pending entries remain!"
        assert len(hero_err) == 0, f"{len(hero_err)} <HERO> mismatches!"
        assert len(page_err) == 0, f"{len(page_err)} <PAGE> mismatches!"


if __name__ == "__main__":
    main()
