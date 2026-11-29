# Reusable Game Script Translation Pipeline (Antigravity + `run_workflow`)

This document explains the 5-stage translation pipeline built for **Aurora Quest: Otaku no Seiza in Another World** (`3,089` lines across `77` batches, `0` failures), along with the exact schemas, design rules, and Antigravity orchestration lessons so you can reuse this setup on future retro game translations.

---

## 1. Architecture Overview

```mermaid
flowchart LR
    ROM["ROM / Disc Binary"] --> S1["Stage 1: Codec & Extractor<br/>aq_text_codec.py + extract_script.py"]
    S1 --> DB["translation/aurora_script_db.json"]
    DB --> S2["Stage 2: Glossary Builder<br/>build_glossary.py"]
    S2 --> GL["translation/glossary.json"]
    DB --> S3["Stage 3: Context Batcher<br/>prepare_batches.py"]
    GL --> S3
    S3 --> BI["translation/batches_in/batch_001..NNN.json"]
    BI --> S4["Stage 4: Parallel Workflow<br/>define_subagent + translate_workflow.py"]
    S4 --> BO["translation/batches_out/batch_001..NNN.json"]
    BO --> S5["Stage 5: QA Merger<br/>merge_translations.py --verify"]
    S5 --> DB2["Translated script_db.json + tl_notes_catalog.md"]
```

---

## 2. Stage 1: Custom Text Codec & Structured Extraction

Files: `tools/aq_text_codec.py`, `tools/extract_script.py`

### Key Design Rules
1. **Separate the byte codec from the binary region parsers:**
   - The codec converts custom encodings (for Aurora Quest: hybrid CP932 with `{`/`}` Hiragana↔Katakana mode toggles and dakuten/handakuten combining) into clean UTF-8 `jp_clean`.
   - Inline control codes are normalized into explicit tokens that translators must preserve verbatim:
     - `0x08` → `<HERO>` (player name macro)
     - `0x07` → `<PAGE>` (wait-for-button / textbox page break)
     - `0x0D` / `0x0A` → `\n`
   - Always store `jp_raw_hex`, `terminator_hex`, `raw_byte_len`, `fixed_max_bytes`, and any binary header/icon bytes (`icon_prefix_hex`) alongside `jp_clean` so the future ROM/disc re-insertion step never loses binary metadata.
2. **Deduplication Strategy (Crucial!):**
   - **Never deduplicate `dialogue`:** Story/NPC/event lines must stay in exact sequential scene order so every line keeps its conversational context.
   - **Do deduplicate UI, battle, location, and terminal/system strings:** Store one canonical entry and record every disc location (`sector`, `file_offset`, `ptr_offsets`) inside `occurrences` so one translation patches every copy.
3. **Avoid False-Positive Binary Noise:**
   - Never scan every byte offset for random 16-bit pointer values into a block (Shift-JIS kanji bytes can accidentally look like `$A000..$DFFF` pointers and point mid-string). Instead, match actual script opcodes (`0x01`, `0x04`) and walk the sequential `0x00`-terminated string pool, or filter with strict Japanese character-ratio checks.

### Canonical `script_db.json` Entry Schema
```json
{
  "id": "DLG_0001",
  "category": "dialogue",
  "block": "S01890..S01897",
  "speaker_jp": "おじいさん",
  "speaker_en": "Old Man",
  "jp_clean": "おじいさん\n「『電送センター』は\n 『浮遊都市』を\n 行き来するための 施設だ」",
  "jp_raw_hex": "...",
  "icon_prefix_hex": null,
  "terminator_hex": "00",
  "raw_byte_len": 78,
  "fixed_max_bytes": null,
  "en": "...",
  "tl_note": null,
  "status": "translated",
  "occurrences": [
    { "sector": 1891, "file_offset": 3873920, "ptr_offsets": [3870771] }
  ]
}
```

---

## 3. Stage 2: Locked Glossary & Style Rules

File: `tools/build_glossary.py` → `translation/glossary.json`

Before translating a single line, pre-scan the extracted DB for:
- All recurring `speaker_jp` names
- All bracketed proper nouns (`『...』`)
- Existing cutscene/manual translations (e.g., `translation/cutscene_subtitles.json`)

Lock canonical English renderings (`core_terms`) and style rules (`style_rules`) in `translation/glossary.json`:
- **00s-fansub style:** Preserve honorifics (`-san`, `-kun`, `-chan`, `-sama`, `-senpai`, `-sensei`, `-hakase`) and Japanese surname-given name order (`Kotobuki Gorou`, `Souma Saburouta`).
- **Keep Japanese/otaku jokes intact:** Do not localize pop-culture references away; explain them concisely in `tl_note` (`null` when no note is needed).

---

## 4. Stage 3: Context-Aware ~60-Line Batching

File: `tools/prepare_batches.py` → `translation/batches_in/batch_001.json` .. `batch_NNN.json`

- **Why ~60 items per batch:** Large enough to minimize overhead (~77 batches for 3,089 lines), small enough to avoid output token truncation or timeouts.
- **Never split across unrelated blocks:** Group by `(category, block)` for `dialogue` and `kotobuki`.
- **Sliding context window:** Each `batch_XXX.json` gives the translator:
  - `prev_context`: up to **6 preceding lines** (`id`, `speaker_jp`, `jp_clean`) — reference only
  - `items`: the ~60 target items, with `required_tokens: {"hero": N, "page": M}`
  - `next_context`: up to **6 following lines** (`id`, `speaker_jp`, `jp_clean`) — reference only
  - `matched_glossary`: only the `core_terms` whose Japanese string appears in that batch or its context

---

## 5. Stage 4: Parallel Subagent Orchestration (`define_subagent` + `run_workflow`)

Files: `define_subagent` (`aq_translator`) + `tools/translate_workflow.py`

### 4 Critical Antigravity Lessons (Don't Repeat These Pitfalls!)

1. **Use a custom `define_subagent` (`type_name="aq_translator"`), NEVER `type_name="self"` in Plan/Execute sessions:**
   - `"self"` inherits the parent conversation's Plan/Execute pre-tool hook. Inside `run_workflow`, child agents get blocked on `finish` (`A plan review is due: finish is refused until you hand back`), and `enter_plan_mode` fails in child contexts (`no planning turn has been recorded`).
   - **Solution:** Define a clean worker via `define_subagent(Name="aq_translator", EnableWriteTools=True, EnableSubagentTools=False, EnableMCPTools=False, SystemPrompt=...)` and set `type_name="aq_translator"` in `run_workflow`.
2. **Test 1 single subagent (`batch_001`) first + add a Wave-1 Circuit Breaker:**
   - Always verify 1 batch end-to-end before fanning out 70+ agents.
   - In `translate_workflow.py`, if Wave 1 finishes with `0` successes, abort immediately rather than burning quota on remaining waves.
3. **`run_workflow` scripts use top-level `await`, NOT `if __name__ == "__main__":`:**
   - Call `summary = await main()` at module top level so `run_workflow` actually executes your workflow.
4. **Disk-First Validation + Per-Worker `try/except` + Retries (`WAVE_SIZE = 8`):**
   - Have each `aq_translator` read `batches_in/batch_XXX.json` and write `batches_out/batch_XXX.json` via `write_file(Overwrite=True)`.
   - Inside `translate_batch()`, catch all exceptions (so one failure never causes `parallel()` to cancel sibling workers in the wave), validate the output JSON on disk (`check_disk_output`) even if `agent()` raised, and retry up to 2 times passing the exact validation error message back to the worker. (In Aurora Quest, 1 JSON quote-escaping error in `batch_056` self-healed automatically on retry — `76/76` succeeded.)
   - Because completed `batches_out/batch_*.json` files are skipped on startup, the workflow is **100% checkpoint-resumable**.

---

## 6. Stage 5: Merge, Strict QA & `TL Note` Catalog

File: `tools/merge_translations.py`

Run after translation finishes:
```bash
python3 tools/merge_translations.py --verify
```
This:
1. Merges all `translation/batches_out/batch_*.json` into `translation/aurora_script_db.json` (`status = "translated"`).
2. Asserts `Pending == 0`, `HeroErr == 0` (`<HERO>` counts match), and `PageErr == 0` (`<PAGE>` counts match).
3. Flags any `fixed_max_bytes` length overflows for fixed-width ROM tables (like spells).
4. Exports `translation/tl_notes_catalog.md` with all `TL Note:` entries grouped by category, ready for review or Lua HUD subtitle/note integration.

---

## 7. Porting Checklist for Your Next Game

| Component | Reuse as-is? | What to customize |
| --- | --- | --- |
| `aq_text_codec.py` | Rewrite per game | Table/encoding rules + inline control-code tokens |
| `extract_script.py` | Rewrite per game | Pointer tables, opcodes, and ROM/ISO sector ranges |
| `build_glossary.py` | **90% reusable** | Swap `CORE_GLOSSARY` and any cutscene reference file |
| `prepare_batches.py` | **100% reusable** | Just adjust `BATCH_SIZE` / `CTX_WINDOW` if desired |
| `define_subagent` + `translate_workflow.py` | **100% reusable** | Update `SystemPrompt` game title / style notes |
| `merge_translations.py` | **100% reusable** | Add any game-specific control tokens to QA asserts |
