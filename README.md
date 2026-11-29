# Aurora Quest: Otaku no Seiza in Another World — English Translation

Full English fan translation and live CD-DA cutscene subtitle overlay for **Aurora Quest: Otaku no Seiza in Another World** (*オーロラクエスト おたくの星座 IN ANOTHER WORLD*, PC Engine Super CD-ROM², 1993).

> **Legal notice:** This repository contains **no copyrighted game files, disc images, or BIOS ROMs**. You must provide your own legally dumped Japanese Redump `.cue`/`.bin` image of the game.

---

## Features

- **Complete in-game English text translation:** Dialogue, menus, items, equipment, spells, enemies, battle messages, status/config screens, and casino UI, patched directly into Track 02 and Track 20 with an 8×12 half-width English font + DTE compression hook on the HuC6280.
- **Works on any PCE emulator or real hardware:** The patched disc image itself has zero emulator dependencies.
- **Live CD-DA cutscene subtitles (Mesen 2 Lua):** [`lua/aurora_subs.lua`](lua/aurora_subs.lua) renders synchronized English subtitles and toggleable translator notes (TL notes) during voiced CD-DA cutscenes, plus an optional **F7** cheat/debug menu.
- **Optional Mesen 2 performance patch:** [`patches/mesen2_pce_fastdebug.patch`](patches/mesen2_pce_fastdebug.patch) eliminates the PCE CPU/VDC/VPC debugger slowdown in vanilla Mesen 2 when running Lua scripts.
- **Spoiler-free walkthrough:** [`aurora-quest-spoiler-free-guide.html`](aurora-quest-spoiler-free-guide.html).

---

## Building the English Disc

### Prerequisites

- Python 3.10+
- A Japanese Redump dump placed in:
  ```text
  Aurora Quest - Otaku no Seiza in Another World (Japan)/
  ```

### Steps

1. Extract the original Track 02 binary into `work/`:
   ```bash
   python3 tools/extract_track02.py
   ```
2. Apply the English translation, font, and HuC6280 text-engine hook:
   ```bash
   python3 tools/apply_translation.py
   ```
3. Rebuild the patched Track 02 and Track 20 disc image into `Aurora Quest - Otaku no Seiza in Another World (English)/`:
   ```bash
   python3 tools/rebuild_disc.py
   ```
4. *(Optional)* Regenerate the Mesen 2 cutscene subtitle Lua script:
   ```bash
   python3 tools/build_subs_lua.py
   ```

You can now load `Aurora Quest - Otaku no Seiza in Another World (English)/Aurora Quest - Otaku no Seiza in Another World (English).cue` in any PC Engine Super CD-ROM² emulator (Mednafen, RetroArch Beetle PCE, Ares, BizHawk, Mesen 2, etc.) or burn/run it on real hardware.

---

## Using Live Cutscene Subtitles in Mesen 2

Load the patched `.cue` together with [`lua/aurora_subs.lua`](lua/aurora_subs.lua):

```bash
./Mesen "Aurora Quest - Otaku no Seiza in Another World (English)/Aurora Quest - Otaku no Seiza in Another World (English).cue" lua/aurora_subs.lua
```

Or on Linux with a local Mesen 2 build at `Mesen2/bin/linux-x64/Release/Mesen`:

```bash
./launch_mesen.sh
```

### Optional Mesen 2 Fast-Debug Patch

In vanilla Mesen 2, loading any Lua script enables the full PCE debugger loop, which can cause frame drops or audio crackles on slower CPUs. Applying [`patches/mesen2_pce_fastdebug.patch`](patches/mesen2_pce_fastdebug.patch) to a Mesen 2 source checkout adds fast-path gating so Lua scripts run at full speed:

```bash
git -C Mesen2 apply ../patches/mesen2_pce_fastdebug.patch
```

---

## Repository Structure

| Path | Description |
| --- | --- |
| `tools/` | Python extraction, font, HuC6280 hook, translation patcher, disc rebuilder, and subtitle generator |
| `translation/` | Master script database (`aurora_script_db.json`), cutscene subtitles (`cutscene_subtitles.json`), glossary, and TL notes |
| `lua/aurora_subs.lua` | Mesen 2 Lua overlay for live CD-DA cutscene subtitles, TL notes, and optional F7 menu |
| `patches/mesen2_pce_fastdebug.patch` | Optional Mesen 2 PCE fast-debug patch for smooth 60fps Lua execution |
| `docs/` | Technical notes on the translation pipeline and subtitle audio calibration |
| `aurora-quest-spoiler-free-guide.html` | Spoiler-free player guide |
