# Aurora Quest: Otaku no Seiza in Another World: Battle Plan

## 0. What we're working with (checked)

| Fact | Evidence | What it means |
|---|---|---|
| **PC Engine Super CD-ROM²** game (Pack-In-Video, 1993) | Track 02 boot sector: `PC Engine CD-ROM SYSTEM`, needs System Card 3.0 (`このソフトは…専用ソフトです / 旧CD-ROM2システムでは動作しません`) | CPU is a **HuC6280** (a 65C02 variant), not x86. No `.exe` and no DLLs |
| Disc layout: Track 01 audio warning, **Track 02 data**, 03–19 CD audio, **Track 20 data** | `.cue` | Normal PCE CD layout |
| Track 20 is a **byte-identical copy** of Track 02's 23,036 data sectors (Track 02 also has a 149-sector postgap) | sector compare | Every patch goes into both data tracks; rebuild script must preserve pregap (`00:02:74`) / postgap and fix Mode 1/2352 EDC/ECC |
| Raw Hudson IPL layout (**no ISO-9660 filesystem**) and **only 1 trailing zero sector** at the end of Track 02 | sector scan | P0 must map the game's custom sector/file table; extra data needs internal slack space, DTE compression, or extending Track 02 |
| Text is **plain, uncompressed Shift-JIS** (~166 KB of raw text-like runs, including tables/noise) | quick scan | 🎉 Easiest case for translation: no decompression and no custom table. Very manageable medium RPG script. Switching to 1-byte ASCII cuts byte usage in half per character vs 2-byte Shift-JIS |
| No English patch exists for the PCE CD version | web search | We're first (Famicom version has a jokey fan translation, *The Constellation Nerdulus*, useful only as a loose name reference) |

> [!NOTE]
> **About the anime cutscenes ("video files"):** *Aurora Quest* **does** have an animated anime opening plus multiple voiced story cutscenes and an ending. Technically, PCE CD doesn't use `.mp4`/`.avi` video files — the cutscenes are tile/sprite/palette animations driven by the game engine and synced to CD audio (Tracks 03–19) or ADPCM voices. That actually helps us, because the game knows which scene/track is playing (to be confirmed in P0).

---

## 1. Can we reuse the d3d8 proxy approach?

The idea carries over, but the "DLL" is now **the emulator** or **the disc itself**. Each piece of the old setup has an equivalent here:

| Aselia (PC, x86) | Aurora Quest (PCE CD) |
|---|---|
| `d3d8.dll` proxy gets loaded automatically | **BizHawk Lua script** loads with the game *(layer A)* **or** our code is patched into the disc's boot code *(layer B)* |
| `EndScene` → ImGui overlay | `gui.drawText/drawImage` every frame *(A)*, or our own sprites/tiles drawn on the PCE's video chip (VDC) *(B)* |
| Trampoline detours | `event.onmemoryexecute(addr)` *(A)*, or `JSR`/`JMP` patches into free bank space *(B)* |
| `TickCheats()` direct memory read/write | `memory.read_u8/write_u8` every frame *(A)* |
| IAT input hooks | `joypad.get/set` *(A)* |
| Ghidra on the `.exe` | Ghidra on **RAM snapshots** taken from the emulator. Code loads from CD into banked RAM, so a snapshot shows the real layout better than the raw ISO |

**Two layers, used in order:**
- **Layer A: Lua (prototype and overlay).** Very fast to iterate on, needs no free space on the disc, and lets us map out RAM addresses. Downside: it only works in BizHawk.
- **Layer B: disc patch (`.xdelta`).** The permanent version. It works in any emulator (Mednafen, RetroArch Beetle PCE, MiSTer) and on real hardware. **The translation has to be layer B.**

### Is a recomp needed for the battle system?
**No.** A static recompilation of HuC6280 code would be a huge job and wouldn't buy us anything. Sluggish battles in PCE RPGs almost always come from a few specific causes, and each has a targeted fix:

| Cause | Fix |
|---|---|
| Fixed wait frames after each message | Patch the wait value, or skip the wait while a button is held |
| Text printed one character at a time | Instant text |
| Long attack/damage animations | Shorten or skip them (option) |
| Re-entering the same commands every turn | "Repeat last turn" or auto-battle |
| CD seek or load when a battle starts | Keep battle data cached in Super CD RAM (192 KB) *(stretch goal)* |
| (cheap fallback) | Lua: automatic turbo while the in-battle flag is set |

---

## 2. Phases

```mermaid
flowchart LR
  P0["P0 Recon and toolchain"] --> P1["P1 Lua 'Aurora Assist' overlay"]
  P1 --> P2["P2 Battle QoL disc patch"]
  P0 --> P3["P3 Translation"]
  P3 --> P4["P4 Cutscene subs"]
  P2 --> P5["P5 Packaging"]
  P4 --> P5
```

### P0: Recon and toolchain *(small; mostly me)*
- Scripts to extract Track 02 raw data sectors, map the custom sector/file table, and rebuild both Track 02 and Track 20 (preserving pregap/postgap and fixing Mode 1/2352 EDC/ECC checksums).
- Use the emulator to locate key RAM: step counter, encounter value, party EXP, battle-state flag, cutscene/scene ID, active dialogue pointer.
- Ghidra project built from RAM snapshots, mapped by memory bank.
- Confirm how the cutscenes work (CD audio vs ADPCM, and what drives the timing) and whether battle sluggishness is mostly wait-frames/text speed or CD/ADPCM loading.

### P1: "Aurora Assist" Lua overlay *(small; quick win)*
- Press F1 to open a menu:
  - **Encounters ×1/3**: adjust the step counter or encounter check
  - **EXP ×3** (also Gold ×N)
  - **Battle turbo**: speed the emulator up only while a battle is running
  - Optional debug cheats
- **Top-of-screen `TL Note:` popups** *(shared hook with P3)*: watch the active dialogue pointer/ID and display a styled 00s-fansub `TL Note:` banner at the top of the screen when a joke/reference hits.
- All settings toggle live. This also confirms the addresses that P2 needs.

### P2: Battle QoL disc patch *(medium)*
- First profile one battle round (wait frames vs text speed vs animation length vs CD/ADPCM delays). Then apply the targeted fixes and measure again.
- Move the encounter and EXP options from P1 into the disc patch too. They'd be switchable in-game, e.g. via a button combo on the title screen or a new entry in the options menu.

### P3: Translation *(large; the main job)*
1. **Dump** the script with its pointer tables into a readable format (`ID | JP | EN | TL note | byte/width budget`), plus fixed-size menu/item/spell/enemy name tables.
2. **Glossary first**: names, honorifics, otaku in-jokes, place names (`電脳クリニック`, `浮遊都市ヘリオス`…). Cross-check the Famicom fan translation (*The Constellation Nerdulus*) only for lore/name reference — keep our tone faithful.
3. **Translate**: faithful first pass in 00s-fansub style (keep `-san`/`-kun`/`-chan`/`senpai`, don't localize jokes, assume basic Japan/otaku culture knowledge). You review.
4. **Font & textboxes (start simple, upgrade only if needed)**:
   - **First choice:** hook the glyph lookup and add a clean **fixed-width 8×12 or 8×16 (1-byte ASCII)** font. Way simpler than VWF (1 glyph = 1 tile column, no bit-shifting across tiles), immediately gives **2× the characters per line** over 16×16 Japanese, and uses **half the bytes per character** vs 2-byte Shift-JIS.
   - **Fallback if space still feels tight:** widen/redraw the textbox tile borders or upgrade to a true **VWF** later.
5. **Insert**: rebuild pointers, auto-check line widths and fixed-size menu/item buffers, and relocate text blocks to internal sector slack space (or use lightweight DTE compression) if any block runs long.
6. **Graphics**: re-draw the title logo, menu tiles, and any other text stored as images.
7. **TL notes**:
   - **Lua overlay (Layer A):** pop-up `TL Note:` banners at the top of the screen during gameplay and cutscenes. *kek*
   - **Disc patch (Layer B):** short inline `TL Note:` lines where a joke would be lost without Lua, plus long explanations in the readme.

### P4: Cutscene subs: cheap first, proper later
- **Authoring (cheap, 00s-fansub style):** record each cutscene (opening, story cinemas, ending) from the emulator, time and style the subs (including top-of-screen `TL Note:`s) in **Aegisub**, save as `.ass`. This one subtitle source feeds both options below.
- **Option A, cheap:** a Lua script reads the `.ass` timings, starts at the scene's start (detected via the scene-ID RAM address / CD track), and draws the subs over the video. Works within days, emulator-only.
- **Option B, proper:** add subtitle rendering inside the game engine (sprites or a background-layer strip), timed against CD audio position or a frame counter. Note PCE's **64-sprite / 16-sprites-per-scanline** hardware limit — check VRAM/sprite headroom per cutscene before committing. Works everywhere.

### P5: Packaging *(small)*
- `xdelta` patches for Track 02 and Track 20, a new `.cue`, and a readme with the long TL notes.
- Test in Mednafen / Mesen 2 / RetroArch (Beetle PCE), plus BizHawk/Mesen 2 for the Lua extras.

---

## 3. What I need from you

> [!IMPORTANT]
> **Don't open anything in Ghidra yet.** There's no binary worth loading until we have RAM snapshots from P0. Setup to do now:

1. **Emulator with a debugger:**
   - **Mesen 2 / MesenCE** (recommended for Linux HuC6280 reverse engineering — native Linux build, great VRAM/tilemap/sprite viewer, Code/Data Logger, CD register breakpoints, and Lua scripting), **and/or**
   - **BizHawk** (great Lua `gui` API for overlays/images and popular for sharing Lua scripts). Mednafen is also a fine backup debugger (no Lua).
2. **System Card 3.0 BIOS** (`syscard3.pce`), dumped from your own card. I can't provide it.
3. **Ghidra** (11.x) running with the GhidraMCP plugin, plus the **[TiCoKH/Ghidra_HuC6280](https://github.com/TiCoKH/Ghidra_HuC6280)** processor module installed. I'll tell you what to load once the snapshots exist.
4. **Savestates** at these points: walking on the overworld, inside a battle, in a shop, during a cutscene, on the title screen.

---

## 4. Risks

| Risk | Mitigation |
|---|---|
| English runs longer in bytes than Japanese (and Track 02 has only 1 trailing zero sector) | 1-byte ASCII gives 2× chars per byte vs 2-byte Shift-JIS (usually fits in-place!). If a block still overflows, use internal sector slack space, lightweight DTE compression, or extend Track 02 (only if CD audio plays by track number, not raw LBA) |
| Fixed-size UI buffers (item, spell, enemy, character names) are too short | Audit menu/UI buffers early in P3; abbreviate cleanly or expand table/window widths where needed |
| 8×16 fixed-width font feels too cramped in dialogue | Widen textbox tile borders or upgrade to a true VWF later |
| In-engine cutscene subs hit PCE sprite/VRAM limits (64 sprites / 16 per scanline) or drift from CD audio | Use Lua `.ass` overlay first; for Layer B, sync to BIOS audio position and check per-scene sprite budget |
| Battle code might be shared with event scenes | Make every QoL change an option and test thoroughly |
