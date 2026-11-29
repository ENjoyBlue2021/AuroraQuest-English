"""Parallel context-aware translation workflow for Aurora Quest using aq_translator."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
BATCHES_IN_DIR = ROOT / "translation" / "batches_in"
BATCHES_OUT_DIR = ROOT / "translation" / "batches_out"
WAVE_SIZE = 8
MAX_RETRIES = 2


def validate_output(batch: dict[str, Any], result: Any) -> tuple[bool, list[dict[str, Any]], str]:
    if not isinstance(result, dict) or not isinstance(result.get("translations"), list):
        return False, [], "Output must be a JSON object with a 'translations' array."

    expected = {item["id"]: item for item in batch["items"]}
    got_map: dict[str, dict[str, Any]] = {}
    errors: list[str] = []

    for row in result["translations"]:
        if not isinstance(row, dict):
            errors.append("Non-object entry in translations.")
            continue
        eid = row.get("id")
        if eid not in expected:
            errors.append(f"Unexpected id: {eid!r}")
            continue
        en = (row.get("en") or "").strip()
        if not en:
            errors.append(f"{eid}: empty 'en'")
            continue
        req = expected[eid]["required_tokens"]
        if en.count("<HERO>") != req["hero"]:
            errors.append(f"{eid}: expected {req['hero']} <HERO> tokens, got {en.count('<HERO>')}")
        if en.count("<PAGE>") != req["page"]:
            errors.append(f"{eid}: expected {req['page']} <PAGE> tokens, got {en.count('<PAGE>')}")
        speaker_en = row.get("speaker_en")
        if isinstance(speaker_en, str) and not speaker_en.strip():
            speaker_en = None
        tl_note = row.get("tl_note")
        if isinstance(tl_note, str) and not tl_note.strip():
            tl_note = None
        got_map[eid] = {
            "id": eid,
            "speaker_en": speaker_en,
            "en": en,
            "tl_note": tl_note,
        }

    missing = [eid for eid in expected if eid not in got_map]
    if missing:
        errors.append(f"Missing ids: {missing[:10]}")

    if errors:
        return False, [], "; ".join(errors[:8])

    ordered = [got_map[item["id"]] for item in batch["items"]]
    return True, ordered, ""


def check_disk_output(batch: dict[str, Any], out_p: Path) -> tuple[bool, list[dict[str, Any]], str]:
    if not out_p.exists():
        return False, [], f"Output file not found: {out_p}"
    try:
        out_data = json.loads(out_p.read_text(encoding="utf-8"))
    except Exception as exc:
        return False, [], f"Invalid JSON in {out_p.name}: {exc}"
    ok, ordered, err = validate_output(batch, out_data)
    if ok:
        out_p.write_text(
            json.dumps({"batch_id": batch["batch_id"], "translations": ordered}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    return ok, ordered, err


async def main() -> dict[str, Any]:
    BATCHES_OUT_DIR.mkdir(parents=True, exist_ok=True)
    in_files = sorted(BATCHES_IN_DIR.glob("batch_*.json"))
    pending: list[Path] = []
    for p in in_files:
        out_p = BATCHES_OUT_DIR / p.name
        batch = json.loads(p.read_text(encoding="utf-8"))
        ok, _, _ = check_disk_output(batch, out_p)
        if not ok:
            pending.append(p)

    log(f"Found {len(in_files)} total batches; {len(pending)} pending.")
    if not pending:
        return {"total": len(in_files), "completed": len(in_files), "failed": []}

    async def translate_batch(batch_path: Path) -> dict[str, Any]:
        batch = json.loads(batch_path.read_text(encoding="utf-8"))
        batch_id = batch["batch_id"]
        out_p = BATCHES_OUT_DIR / batch_path.name
        feedback = ""
        for attempt in range(1, MAX_RETRIES + 2):
            try:
                prompt = (
                    f"Translate {batch_path} and write the validated JSON output to {out_p} "
                    f"using write_file(Overwrite=True). Do NOT run shell commands. "
                    f"Ensure all {len(batch['items'])} item IDs match and exact <HERO>/<PAGE> counts are preserved."
                    + (f"\n\nFIX PREVIOUS VALIDATION ERROR: {feedback}" if feedback else "")
                )
                await agent(
                    prompt=prompt,
                    schema={"type": "string"},
                    role=f"Translator {batch_id}",
                    type_name="aq_translator",
                    workspace="inherit",
                )
            except Exception as exc:
                feedback = str(exc)
                log(f"{batch_id} attempt {attempt} agent exception: {exc}")

            # Disk-first validation: even if agent() raised after writing the file, check disk!
            ok, ordered, err = check_disk_output(batch, out_p)
            if ok:
                return {"batch": batch_id, "ok": True, "count": len(ordered)}
            feedback = err
            log(f"{batch_id} attempt {attempt} disk validation failed: {err}")

        return {"batch": batch_id, "ok": False, "error": feedback}

    results: list[dict[str, Any]] = []
    for i in range(0, len(pending), WAVE_SIZE):
        wave = pending[i : i + WAVE_SIZE]
        wave_idx = i // WAVE_SIZE + 1
        phase(f"wave_{wave_idx}")
        wave_res = await parallel(wave, translate_batch)
        results.extend(wave_res)
        if wave_idx == 1 and sum(1 for r in wave_res if r.get("ok")) == 0:
            log("Circuit breaker triggered: 0 batches succeeded in wave 1; aborting workflow.")
            break

    failed = [r for r in results if not r.get("ok")]
    log(f"Finished run: {len(results) - len(failed)}/{len(results)} succeeded, {len(failed)} failed.")
    return {
        "total": len(in_files),
        "processed_now": len(results),
        "failed": failed,
    }


summary = await main()
print(json.dumps(summary, indent=2))
