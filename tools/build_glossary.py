"""Build unified 00s-fansub glossary at translation/glossary.json from aurora_script_db.json and cutscene lore."""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "translation" / "aurora_script_db.json"
SUBS_PATH = ROOT / "translation" / "cutscene_subtitles.json"
OUT_PATH = ROOT / "translation" / "glossary.json"

# Canonical 00s-fansub glossary (aligned with battle_plan.md & cutscene_subtitles.json)
CORE_GLOSSARY: dict[str, str] = {
    "オーロラ5人娘": "Aurora Five Maidens",
    "オーロラ５人娘": "Aurora Five Maidens",
    "ガード・オブ・オーロラ": "Guard of Aurora",
    "おたく": "Otaku",
    "オタク": "Otaku",
    "オタクちゃん": "Otaku-chan",
    "行き倒れのオタクちゃん": "The Collapsed Otaku-chan",
    "熱血": "Nekketsu",
    "ジョンジョン": "Jonjon",
    "寿 五郎": "Kotobuki Gorou",
    "寿五郎": "Kotobuki Gorou",
    "ことぶきごろう": "Kotobuki Gorou",
    "コトブキ": "Kotobuki",
    "相馬 三郎太": "Souma Saburouta",
    "相馬三郎太": "Souma Saburouta",
    "光の女神マーヤ": "Maya, Goddess of Light",
    "マーヤ": "Maya",
    "女神様": "Goddess-sama",
    "女神の神殿": "Temple of the Goddess",
    "めがみのしんでん": "Temple of the Goddess",
    "暗黒神インドラ": "Dark God Indra",
    "インドラ": "Indra",
    "インドラの矢": "Arrow of Indra",
    "勇者ユイマ": "Hero Yuima",
    "ユイマ": "Yuima",
    "竜神": "Dragon God",
    "四天王": "Four Heavenly Kings",
    "聖剣": "Sacred Sword",
    "オーロラペンダント": "Aurora Pendant",
    "浮遊都市": "Floating City",
    "ジュピター": "Jupiter",
    "バルカン": "Vulcan",
    "ネプチュン": "Neptune",
    "ネプチューン": "Neptune",
    "ヘリオス": "Helios",
    "電送センター": "Teleportation Center",
    "電脳クリニック": "Cyber Clinic",
    "パラノイア": "Paranoia",
    "合成生命体": "Synthetic Lifeform",
    "黄金のディスク": "Golden Disc",
    "おたくの記録": "Otaku's Log",
    "おたくの星座": "Otaku no Seiza",
    "マカオ": "Macao",
    "ユン": "Yun",
    "ラカン": "Lakan",
    "サラ": "Sara",
    "テカビタD": "Tekavita D",
    "レゲイン": "Regain",
    "かいふくざい": "Recovery Potion",
    "おじいさん": "Old Man",
    "おばあさん": "Old Woman",
    "おにいさん": "Young Man",
    "おねえさん": "Young Woman",
    "おとこのこ": "Boy",
    "おんなのこ": "Girl",
    "おやじ": "Old Guy",
    "店員": "Clerk",
    "博士": "Hakase",
}


def main() -> None:
    db = json.loads(DB_PATH.read_text(encoding="utf-8"))
    entries = db["entries"]

    speaker_counts: Counter[str] = Counter()
    bracketed_terms: Counter[str] = Counter()

    for e in entries:
        if e.get("speaker_jp"):
            speaker_counts[e["speaker_jp"]] += 1
        for m in re.findall(r"『([^』]{1,32})』", e["jp_clean"]):
            bracketed_terms[m] += 1

    subs_lore = []
    if SUBS_PATH.exists():
        subs_data = json.loads(SUBS_PATH.read_text(encoding="utf-8"))
        for item in subs_data if isinstance(subs_data, list) else subs_data.get("entries", []):
            en_txt = item.get("en") or item.get("text") or ""
            if en_txt:
                subs_lore.append(en_txt)

    glossary = {
        "style_rules": [
            "Authentic 00s-fansub style: preserve Japanese honorifics (-san, -kun, -chan, -sama, -senpai, -sensei, -hakase).",
            "Keep Japanese surname-given name order (e.g., Kotobuki Gorou, Souma Saburouta).",
            "Do NOT localize or erase Japanese pop-culture/otaku jokes, parodies, or puns; keep them faithful and add a concise 1-2 sentence explanation in tl_note (or null when no note is needed).",
            "Preserve <HERO> and <PAGE> tokens verbatim (exact same count as jp_clean).",
            "Keep item/spell/location/UI names concise and punchy; dialogue/kotobuki should read like natural 00s RPG fansub prose.",
        ],
        "core_terms": CORE_GLOSSARY,
        "top_speakers": [{"jp": k, "count": v, "en": CORE_GLOSSARY.get(k)} for k, v in speaker_counts.most_common(60)],
        "top_bracketed_terms": [{"jp": k, "count": v, "en": CORE_GLOSSARY.get(k)} for k, v in bracketed_terms.most_common(80)],
        "cutscene_reference_count": len(subs_lore),
    }

    OUT_PATH.write_text(json.dumps(glossary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {OUT_PATH} ({len(CORE_GLOSSARY)} core terms, {len(speaker_counts)} unique speakers, {len(bracketed_terms)} unique 『...』 terms)")


if __name__ == "__main__":
    main()
