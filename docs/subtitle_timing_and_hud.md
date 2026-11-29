# Subtitle Timing & HUD Notes

## 1. Subtitle Box Clipping Fix (`lua/aurora_subs.lua`)
- With `emu.selectDrawSurface(emu.drawSurface.scriptHud, 2)` on PC Engine, `emu.getDrawSurfaceSize(emu.drawSurface.scriptHud)` returns full framebuffer dimensions including offscreen overscan (`width = 584, height = 484`), while the visible area is `visibleWidth = 512, visibleHeight = 478` starting at `overscan.left = 36, overscan.top = 6`.
- Mesen 2's `DrawCommand::IsOutOfBounds` clips pixels outside `[overscan.left, overscan.left + visibleWidth)`.
- `tools/build_subs_lua.py` now:
  - Uses `visibleWidth`, `visibleHeight`, and `overscan.left/top` (`getVisibleViewport()`) instead of raw `sz.width`/`sz.height`.
  - Wraps and centers text using `emu.measureString(str).width` (`wrapLinesPx`) instead of assuming a fixed 6px/char font, preventing long lines from overflowing the left/right edges.

## 2. Subtitle Timing Calibration & CD Sync
- **CD Seek & Sector Sync:** `onCdPlay` (`$E012`) now holds `curElapsed = -1.0` while `cdrom.audioPlayer.seekDelay > 0`, then locks onto `(currentSector - trk.first + currentSample / 588.0) / 75.0`, re-syncing every 60 frames (~1s) and stepping by `1 / 59.826098` s on intermediate frames. Mid-track script loads are also detected automatically on startup frames 2–10.
- **Audio-Guided Calibration (`tools/build_subs_lua.py`):** `translation/cutscene_subtitles.json` is kept unmodified as raw source; at build time, `build_subs_lua.py`:
  1. Compresses linear overrun on tracks whose JSON end timestamps exceed the track's actual active audio end (notably Track 15: `279.50s` JSON vs `245.8s` active audio).
  2. Shifts cue start/end times ~1.0s earlier (`LEAD_OFFSET_SEC = 1.0`, or `0.4s` for cues starting `< 1.2s`) and clamps overlaps.
  3. Exposes `SUB_TIMING_OFFSET` at the top of `lua/aurora_subs.lua` for instant fine-tuning (`+` = earlier, `-` = later).
