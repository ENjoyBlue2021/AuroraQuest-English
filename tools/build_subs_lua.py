#!/usr/bin/env python3
"""
Generate a Mesen 2 Lua live cutscene subtitle overlay (lua/aurora_subs.lua)
from translation/cutscene_subtitles.json and the game's .cue track LBA layout.
"""
import array
import json
import math
import os
import re

GAME_DIR = "Aurora Quest - Otaku no Seiza in Another World (Japan)"
CUE_PATH = os.path.join(GAME_DIR, "Aurora Quest - Otaku no Seiza in Another World (Japan).cue")
JSON_PATH = "translation/cutscene_subtitles.json"
TL_RUNTIME_PATH = "translation/tl_notes_runtime.json"
OUT_LUA = "lua/aurora_subs.lua"

SECTOR_RAW = 2352
SAMPLE_RATE = 44100
LEAD_OFFSET_SEC = 1.0


def msf_to_lba(msf_str):
    m, s, f = map(int, msf_str.split(":"))
    return (m * 60 + s) * 75 + f


def parse_cue_tracks(cue_path):
    """Replicate Mesen2 CdReader.cpp LBA calculation for multi-bin CUE sheets."""
    tracks = []
    cur_file = None
    cur_file_sectors = 0
    lba_cursor = 0
    cur_track = None

    with open(cue_path, "r", encoding="utf-8", errors="replace") as f:
        for raw_line in f:
            line = raw_line.strip()
            m_file = re.match(r'^FILE\s+"([^"]+)"', line)
            if m_file:
                if cur_track is not None:
                    cur_track["last"] = lba_cursor - 1
                    tracks.append(cur_track)
                    cur_track = None
                cur_file = os.path.join(os.path.dirname(cue_path), m_file.group(1))
                cur_file_sectors = os.path.getsize(cur_file) // SECTOR_RAW
                file_start_lba = lba_cursor
                lba_cursor += cur_file_sectors
                continue

            m_trk = re.match(r"^TRACK\s+(\d+)\s+(\S+)", line)
            if m_trk:
                cur_track = {
                    "num": int(m_trk.group(1)),
                    "mode": m_trk.group(2),
                    "file_start": file_start_lba,
                    "first": file_start_lba,
                    "last": lba_cursor - 1,
                }
                continue

            m_idx = re.match(r"^INDEX\s+(\d+)\s+(\d+:\d+:\d+)", line)
            if m_idx and cur_track is not None:
                idx_num = int(m_idx.group(1))
                if idx_num == 1:
                    cur_track["first"] = cur_track["file_start"] + msf_to_lba(m_idx.group(2))

    if cur_track is not None:
        cur_track["last"] = lba_cursor - 1
        tracks.append(cur_track)

    return tracks


def ts_to_sec(ts):
    # "MM:SS.cc" -> float seconds
    m, rest = ts.split(":")
    return int(m) * 60 + float(rest)


def measure_track_audio_bounds(tnum, rms_threshold=300):
    """Return (bin_duration_sec, last_active_audio_sec) from the raw 44.1kHz stereo .bin."""
    bin_path = os.path.join(
        GAME_DIR, f"Aurora Quest - Otaku no Seiza in Another World (Japan) (Track {tnum:02d}).bin"
    )
    if not os.path.exists(bin_path):
        return None, None
    fsize = os.path.getsize(bin_path)
    bin_dur = fsize / (SAMPLE_RATE * 4)
    chunk_frames = SAMPLE_RATE // 5  # 0.2s = 8820 stereo frames = 35280 bytes
    chunk_bytes = chunk_frames * 4
    last_active = None
    idx = 0
    with open(bin_path, "rb") as f:
        while True:
            buf = f.read(chunk_bytes)
            if len(buf) < 400:
                break
            samples = array.array("h")
            samples.frombytes(buf[: (len(buf) // 2) * 2])
            sq = sum(s * s for s in samples)
            rms = math.sqrt(sq / len(samples))
            if rms > rms_threshold:
                last_active = (idx + 1) * 0.2
            idx += 1
    if last_active is None:
        last_active = max(0.5, bin_dur - 0.5)
    return bin_dur, min(bin_dur, last_active)


def calibrate_track_lines(lines, bin_dur, audio_end, lead_sec=LEAD_OFFSET_SEC):
    """
    Compensate for two raw JSON timestamp artifacts without modifying the source JSON:
    1. Linear time-stretch overrun where JSON timestamps run past the physical track end.
    2. Systematic ~1.0s late offset relative to spoken/sung audio onset.
    """
    parsed = [(ts_to_sec(ln["start"]), ts_to_sec(ln["end"]), ln) for ln in lines]
    orig_s0 = parsed[0][0]
    orig_e_last = parsed[-1][1]

    scale = 1.0
    if audio_end is not None and orig_e_last > audio_end + 0.5 and orig_e_last > orig_s0:
        scale = (audio_end - orig_s0) / (orig_e_last - orig_s0)

    cal = []
    max_end = (audio_end + 0.3) if audio_end is not None else 9999.0
    for s, e, ln in parsed:
        if scale != 1.0:
            s = orig_s0 + (s - orig_s0) * scale
            e = orig_s0 + (e - orig_s0) * scale
        s_new = (s - lead_sec) if s >= 1.2 else max(0.05, s - 0.4)
        delta = s - s_new
        e_new = max(s_new + 0.8, min(max_end, e - delta))
        cal.append({
            "s": s_new,
            "e": e_new,
            "speaker": ln.get("speaker") or "",
            "en": ln.get("en") or "",
            "tl_note": ln.get("tl_note") or "",
        })

    for i in range(len(cal) - 1):
        if cal[i]["e"] > cal[i + 1]["s"] - 0.04:
            cal[i]["e"] = max(cal[i]["s"] + 0.5, cal[i + 1]["s"] - 0.04)

    stats = {
        "bin_dur": bin_dur,
        "audio_end": audio_end,
        "orig_s0": orig_s0,
        "orig_e_last": orig_e_last,
        "scale": scale,
        "new_s0": cal[0]["s"],
        "new_e_last": cal[-1]["e"],
    }
    return cal, stats


def lua_escape(s):
    if s is None:
        return ""
    return (
        s.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "")
        # Replace smart quotes/dashes with clean ASCII for Mesen bitmap font
        .replace("\u2014", " - ")
        .replace("\u2013", "-")
        .replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2026", "...")
    )


def main():
    tracks = parse_cue_tracks(CUE_PATH)
    with open(JSON_PATH, "r", encoding="utf-8") as f:
        sub_data = json.load(f)
    tl_runtime = None
    if os.path.exists(TL_RUNTIME_PATH):
        with open(TL_RUNTIME_PATH, "r", encoding="utf-8") as f:
            tl_runtime = json.load(f)

    # Map track number -> calibrated lines
    subs_by_track = {}
    cal_reports = []
    for t in sub_data["tracks"]:
        m = re.search(r"track_(\d+)\.mp3", t["filename"])
        if not m:
            continue
        tnum = int(m.group(1))
        if not t["lines"]:
            continue
        bin_dur, audio_end = measure_track_audio_bounds(tnum)
        cal_lines, stats = calibrate_track_lines(t["lines"], bin_dur, audio_end)
        subs_by_track[tnum] = {
            "type": t["type"],
            "notes": t["notes"],
            "lines": cal_lines,
        }
        cal_reports.append((tnum, stats))

    os.makedirs(os.path.dirname(OUT_LUA), exist_ok=True)
    with open(OUT_LUA, "w", encoding="utf-8") as out:
        out.write("-- Aurora Quest: Otaku no Seiza in Another World\n")
        out.write("-- Live CD-DA Cutscene Subtitle Overlay for Mesen 2\n\n")

        out.write("local SHOW_HUD = false -- set true to show top-left track/time debug line\n")
        out.write("local SUB_TIMING_OFFSET = 0.0 -- positive shifts subtitles earlier (s), negative shifts later\n\n")

        out.write("-- Exact disc track LBA ranges (matching Mesen 2 CdReader)\n")
        out.write("local TRACKS = {\n")
        for trk in tracks:
            out.write(
                f"  {{ num = {trk['num']}, first = {trk['first']}, last = {trk['last']}, mode = \"{trk['mode']}\" }},\n"
            )
        out.write("}\n\n")

        out.write("-- Subtitles keyed by CD track number\n")
        out.write("local SUBS = {\n")
        for tnum in sorted(subs_by_track.keys()):
            entry = subs_by_track[tnum]
            out.write(f"  [{tnum}] = {{ -- {lua_escape(entry['type'])}: {lua_escape(entry['notes'])}\n")
            for ln in entry["lines"]:
                st = ln["s"]
                en = ln["e"]
                spk = lua_escape(ln["speaker"])
                en_txt = lua_escape(ln["en"])
                tl = lua_escape(ln["tl_note"])
                out.write(
                    f'    {{ s = {st:.2f}, e = {en:.2f}, spk = "{spk}", text = "{en_txt}", tl = "{tl}" }},\n'
                )
            out.write("  },\n")
        out.write("}\n\n")

        if tl_runtime:
            out.write("-- Gameplay TL Notes from translation/tl_notes_runtime.json\n")
            out.write(f"local ADDR_TL_STORE = 0x{tl_runtime['addr_tl_store']:04X}\n")
            out.write(f"local ADDR_D1_NEW = 0x{tl_runtime['addr_d1_new']:04X}\n")
            out.write(f"local ADDR_TL_NOTE_ID = 0x{tl_runtime['addr_tl_note_id']:04X}\n")
            out.write("local GAMEPLAY_TL = {\n")
            for nid_str in sorted(tl_runtime["notes"].keys(), key=lambda x: int(x)):
                rec = tl_runtime["notes"][nid_str]
                note_esc = lua_escape(rec["tl_note"])
                out.write(f'  [{int(nid_str)}] = "{note_esc}", -- {rec["id"]}\n')
            out.write("}\n\n")
        else:
            out.write("local ADDR_TL_STORE = nil\n")
            out.write("local ADDR_D1_NEW = nil\n")
            out.write("local ADDR_TL_NOTE_ID = nil\n")
            out.write("local GAMEPLAY_TL = {}\n\n")

        out.write(r'''
local function findTrack(sector)
  for i = 1, #TRACKS do
    local t = TRACKS[i]
    if sector >= t.first and sector <= t.last then
      return t
    end
  end
  return nil
end

local function formatTime(sec)
  if sec < 0 then sec = 0 end
  local m = math.floor(sec / 60)
  local s = sec - m * 60
  return string.format("%02d:%05.2f", m, s)
end

local function measureTextPx(str)
  if not str or #str == 0 then return 0 end
  local m = emu.measureString(str)
  return (m and m.width) or (#str * 6)
end

-- Word wrapper using Mesen 2's actual variable-width bitmap font metrics
local function wrapLinesPx(str, maxWidthPx)
  local lines = {}
  local cur = ""

  local function pushLongWord(word)
    local chunk = ""
    for i = 1, #word do
      local ch = word:sub(i, i)
      local cand = chunk .. ch
      if #chunk > 0 and measureTextPx(cand) > maxWidthPx then
        table.insert(lines, chunk)
        chunk = ch
      else
        chunk = cand
      end
    end
    return chunk
  end

  for word in str:gmatch("%S+") do
    if #cur == 0 then
      if measureTextPx(word) > maxWidthPx then
        cur = pushLongWord(word)
      else
        cur = word
      end
    else
      local cand = cur .. " " .. word
      if measureTextPx(cand) <= maxWidthPx then
        cur = cand
      else
        table.insert(lines, cur)
        if measureTextPx(word) > maxWidthPx then
          cur = pushLongWord(word)
        else
          cur = word
        end
      end
    end
  end
  if #cur > 0 then
    table.insert(lines, cur)
  end
  return lines
end

local function getVisibleViewport()
  local sz = emu.getDrawSurfaceSize(emu.drawSurface.scriptHud)
  local ox = (sz.overscan and sz.overscan.left) or 0
  local oy = (sz.overscan and sz.overscan.top) or 0
  local oright = (sz.overscan and sz.overscan.right) or 0
  local obottom = (sz.overscan and sz.overscan.bottom) or 0
  local visW = (sz.visibleWidth and sz.visibleWidth > 0) and sz.visibleWidth or (sz.width - ox - oright)
  local visH = (sz.visibleHeight and sz.visibleHeight > 0) and sz.visibleHeight or (sz.height - oy - obottom)
  if visW <= 0 or visH <= 0 then
    local scr = emu.getScreenSize()
    ox = 0
    oy = 0
    visW = ((scr and scr.width) or 256) * 2
    visH = ((scr and scr.height) or 240) * 2
  end
  return ox, oy, visW, visH
end

local function drawCenteredBox(lines, yStart, textColor, bgColor, borderColor, ox, visW)
  local lineH = 10
  local padX = 8
  local padY = 4
  local marginX = 14
  local maxLineW = 0
  local lineWidths = {}
  for i = 1, #lines do
    local lw = measureTextPx(lines[i])
    lineWidths[i] = lw
    if lw > maxLineW then maxLineW = lw end
  end
  local maxBoxW = math.max(40, visW - marginX * 2)
  local boxW = math.min(maxBoxW, maxLineW + padX * 2)
  local boxH = #lines * lineH + padY * 2
  local boxX = ox + math.floor((visW - boxW) / 2)

  emu.drawRectangle(boxX, yStart, boxW, boxH, bgColor, true, 1)
  if borderColor then
    emu.drawRectangle(boxX, yStart, boxW, boxH, borderColor, false, 1)
  end
  for i = 1, #lines do
    local lw = lineWidths[i]
    local tx = math.max(boxX + 4, ox + math.floor((visW - lw) / 2))
    local ty = yStart + padY + (i - 1) * lineH
    emu.drawString(tx, ty, lines[i], textColor, 0xFF000000, 0, 1)
  end
end

local PCE_FRAME_SEC = 1.0 / 59.826098
local curTrk = nil
local curElapsed = -1.0
local isPlaying = false
local syncCooldown = 0
local hudSurfaceInit = false
local startupFrames = 0
local probeSec1 = nil
local activeGameplayTl = nil
local gameplayTlTimer = 0

-- ============================================================================
-- Integrated QoL / Cheat Menu (Toggle with F7/Insert or top-right [F7:QoL] pill)
-- ============================================================================
local qolOpen = false
local qolEncPct = 100
local qolExpMult = 1
local qolEnemy1Hp = false
local qolInfEp = false
local EXP_CHOICES = { 1, 2, 3, 4, 5, 10, 20 }
local ENC_PRESETS = { 0, 30, 50, 100 }
local prevToggleKey = false
local prevMouseLeft = false
local draggingSlider = false
local qolToast = nil
local qolToastTimer = 0

local function readMoneyCT()
  local b0 = emu.read(0x0F77, emu.memType.pceWorkRam) or 0
  local b1 = emu.read(0x0F78, emu.memType.pceWorkRam) or 0
  local b2 = emu.read(0x0F79, emu.memType.pceWorkRam) or 0
  return b0 + b1 * 256 + b2 * 65536
end

local function writeMoneyCT(val)
  if val < 0 then val = 0 end
  if val > 9999999 then val = 9999999 end
  emu.write(0x0F77, val & 0xFF, emu.memType.pceWorkRam)
  emu.write(0x0F78, (val >> 8) & 0xFF, emu.memType.pceWorkRam)
  emu.write(0x0F79, (val >> 16) & 0xFF, emu.memType.pceWorkRam)
  qolToast = string.format("Money set to %d CT", val)
  qolToastTimer = 120
end

local function healParty(includeMp)
  local healed = 0
  for i = 0, 2 do
    local base = 0x1028 + i * 0x40
    local active = emu.read(base + 0x02, emu.memType.pceWorkRam) or 0
    if active ~= 0 then
      local maxEpLo = emu.read(base + 0x21, emu.memType.pceWorkRam) or 0
      local maxEpHi = emu.read(base + 0x22, emu.memType.pceWorkRam) or 0
      local maxEp = maxEpLo + maxEpHi * 256
      if maxEp > 0 and maxEp < 10000 then
        emu.write(base + 0x03, maxEpLo, emu.memType.pceWorkRam)
        emu.write(base + 0x04, maxEpHi, emu.memType.pceWorkRam)
        healed = healed + 1
      end
      if includeMp then
        local maxMpLo = emu.read(base + 0x23, emu.memType.pceWorkRam) or 0
        local maxMpHi = emu.read(base + 0x24, emu.memType.pceWorkRam) or 0
        local maxMp = maxMpLo + maxMpHi * 256
        if maxMp > 0 and maxMp < 10000 then
          emu.write(base + 0x05, maxMpLo, emu.memType.pceWorkRam)
          emu.write(base + 0x06, maxMpHi, emu.memType.pceWorkRam)
        end
      end
    end
  end
  if healed > 0 then
    qolToast = includeMp and string.format("Healed EP & MP (%d members)", healed)
      or string.format("Healed EP (%d members)", healed)
  else
    qolToast = "No active party members found"
  end
  qolToastTimer = 120
end

local function refillPartyEpSilent()
  for i = 0, 2 do
    local base = 0x1028 + i * 0x40
    local active = emu.read(base + 0x02, emu.memType.pceWorkRam) or 0
    if active ~= 0 then
      local maxEpLo = emu.read(base + 0x21, emu.memType.pceWorkRam) or 0
      local maxEpHi = emu.read(base + 0x22, emu.memType.pceWorkRam) or 0
      local maxEp = maxEpLo + maxEpHi * 256
      if maxEp > 0 and maxEp < 10000 then
        emu.write(base + 0x03, maxEpLo, emu.memType.pceWorkRam)
        emu.write(base + 0x04, maxEpHi, emu.memType.pceWorkRam)
      end
    end
  end
end

-- Encounter Rate Hook at $610E: CMP $30ED; BEQ $6126 (CD ED 30 F0 13)
local function onEncounterCheck()
  if qolEncPct >= 100 then return end
  if emu.read(0x610E, emu.memType.pceMemory) ~= 0xCD
     or emu.read(0x610F, emu.memType.pceMemory) ~= 0xED
     or emu.read(0x6110, emu.memType.pceMemory) ~= 0x30
     or emu.read(0x6111, emu.memType.pceMemory) ~= 0xF0
     or emu.read(0x6112, emu.memType.pceMemory) ~= 0x13 then
    return
  end
  local st = emu.getState()
  local curA = (st and st["cpu.a"]) or 0
  local newA = (qolEncPct <= 0) and 0 or math.floor(curA * qolEncPct / 100)
  st["cpu.a"] = newA
  emu.setState(st)
end

-- Battle EXP Multiplier Hook at $87D4 (after STA $9F6A, before LDA $31DA)
local function onBattleExp()
  if qolExpMult <= 1 then return end
  if emu.read(0x87D1, emu.memType.pceMemory) ~= 0x8D
     or emu.read(0x87D2, emu.memType.pceMemory) ~= 0x6A
     or emu.read(0x87D3, emu.memType.pceMemory) ~= 0x9F
     or emu.read(0x87D4, emu.memType.pceMemory) ~= 0xAD
     or emu.read(0x87D5, emu.memType.pceMemory) ~= 0xDA
     or emu.read(0x87D6, emu.memType.pceMemory) ~= 0x31 then
    return
  end
  local e0 = emu.read(0x9F68, emu.memType.pceMemory) or 0
  local e1 = emu.read(0x9F69, emu.memType.pceMemory) or 0
  local e2 = emu.read(0x9F6A, emu.memType.pceMemory) or 0
  local expVal = e0 + e1 * 256 + e2 * 65536
  local scaled = expVal * qolExpMult
  if scaled > 9999999 then scaled = 9999999 end
  emu.write(0x9F68, scaled & 0xFF, emu.memType.pceMemory)
  emu.write(0x9F69, (scaled >> 8) & 0xFF, emu.memType.pceMemory)
  emu.write(0x9F6A, (scaled >> 16) & 0xFF, emu.memType.pceMemory)
end

-- Battle Init Hook at $65DE (Bank 0x0F000 mapped at $6000-$7FFF, right after enemy HP init loop)
local function onBattleInit()
  if not qolEnemy1Hp and not qolInfEp then return end
  if emu.read(0x65DE, emu.memType.pceMemory) ~= 0xA9
     or emu.read(0x65DF, emu.memType.pceMemory) ~= 0xFF
     or emu.read(0x65E0, emu.memType.pceMemory) ~= 0x85
     or emu.read(0x65E1, emu.memType.pceMemory) ~= 0x33
     or emu.read(0x65E2, emu.memType.pceMemory) ~= 0xC2
     or emu.read(0x65E3, emu.memType.pceMemory) ~= 0xB9
     or emu.read(0x65E4, emu.memType.pceMemory) ~= 0xDA
     or emu.read(0x65E5, emu.memType.pceMemory) ~= 0x31 then
    return
  end
  if qolEnemy1Hp then
    for i = 0, 7 do
      local slot = emu.read(0x11DA + i, emu.memType.pceWorkRam) or 0xFF
      if (slot & 0x80) ~= 0 then break end
      if (slot & 0x10) == 0 then
        local off = 0x0864 + i * 0x10
        local hp = (emu.read(off, emu.memType.pceWorkRam) or 0)
                 + (emu.read(off + 1, emu.memType.pceWorkRam) or 0) * 256
        if hp > 1 then
          emu.write(off, 1, emu.memType.pceWorkRam)
          emu.write(off + 1, 0, emu.memType.pceWorkRam)
        end
      end
    end
  end
  if qolInfEp then
    refillPartyEpSilent()
  end
end

-- Battle Load Enemy Hook at $94DF (Bank 0x09000 mapped at $8000-$9FFF, loading $2864,Y/$2865,Y -> $2911,X/$2912,X)
local function onBattleLoadEnemy()
  if not qolEnemy1Hp then return end
  if emu.read(0x94DF, emu.memType.pceMemory) ~= 0xB9
     or emu.read(0x94E0, emu.memType.pceMemory) ~= 0x64
     or emu.read(0x94E1, emu.memType.pceMemory) ~= 0x28
     or emu.read(0x94E2, emu.memType.pceMemory) ~= 0x9D
     or emu.read(0x94E3, emu.memType.pceMemory) ~= 0x11
     or emu.read(0x94E4, emu.memType.pceMemory) ~= 0x29
     or emu.read(0x94E5, emu.memType.pceMemory) ~= 0xB9
     or emu.read(0x94E6, emu.memType.pceMemory) ~= 0x65
     or emu.read(0x94E7, emu.memType.pceMemory) ~= 0x28
     or emu.read(0x94E8, emu.memType.pceMemory) ~= 0x9D
     or emu.read(0x94E9, emu.memType.pceMemory) ~= 0x12
     or emu.read(0x94EA, emu.memType.pceMemory) ~= 0x29 then
    return
  end
  local st = emu.getState()
  local yOff = (st and st["cpu.y"]) or 0xFF
  if yOff <= 0x70 and (yOff & 0x0F) == 0 then
    local off = 0x0864 + yOff
    local hp = (emu.read(off, emu.memType.pceWorkRam) or 0)
             + (emu.read(off + 1, emu.memType.pceWorkRam) or 0) * 256
    if hp > 1 then
      emu.write(off, 1, emu.memType.pceWorkRam)
      emu.write(off + 1, 0, emu.memType.pceWorkRam)
    end
  end
end

-- Battle Party Writeback Hook at $964E (Bank 0x09000 mapped at $8000-$9FFF, before KO check at $9659)
local function onBattlePartyWriteback()
  if not qolInfEp then return end
  if emu.read(0x964E, emu.memType.pceMemory) ~= 0xBD
     or emu.read(0x964F, emu.memType.pceMemory) ~= 0x11
     or emu.read(0x9650, emu.memType.pceMemory) ~= 0x29
     or emu.read(0x9651, emu.memType.pceMemory) ~= 0x91
     or emu.read(0x9652, emu.memType.pceMemory) ~= 0x36
     or emu.read(0x9653, emu.memType.pceMemory) ~= 0xC8
     or emu.read(0x9654, emu.memType.pceMemory) ~= 0xBD
     or emu.read(0x9655, emu.memType.pceMemory) ~= 0x12
     or emu.read(0x9656, emu.memType.pceMemory) ~= 0x29
     or emu.read(0x9657, emu.memType.pceMemory) ~= 0x91
     or emu.read(0x9658, emu.memType.pceMemory) ~= 0x36 then
    return
  end
  local st = emu.getState()
  local xOff = (st and st["cpu.x"]) or 0xFF
  if xOff > 0x40 then return end
  local ptr = (emu.read(0x0036, emu.memType.pceWorkRam) or 0)
            + (emu.read(0x0037, emu.memType.pceWorkRam) or 0) * 256
  if ptr ~= 0x3029 and ptr ~= 0x3069 and ptr ~= 0x30A9 then
    return
  end
  local wramBase = ptr - 0x2000
  local maxEpLo = emu.read(wramBase + 0x20, emu.memType.pceWorkRam) or 0
  local maxEpHi = emu.read(wramBase + 0x21, emu.memType.pceWorkRam) or 0
  local maxEp = maxEpLo + maxEpHi * 256
  if maxEp > 0 and maxEp < 10000 then
    emu.write(0x0911 + xOff, maxEpLo, emu.memType.pceWorkRam)
    emu.write(0x0912 + xOff, maxEpHi, emu.memType.pceWorkRam)
  end
end

local function pointInRect(px, py, rx, ry, rw, rh)
  return px >= rx and px <= (rx + rw) and py >= ry and py <= (ry + rh)
end

local function drawButton(x, y, w, h, label, active, hover)
  local bg = active and 0x202A66CC or (hover and 0x20384466 or 0x20182034)
  local bd = active and 0x0088CCFF or (hover and 0x007799CC or 0x60556688)
  local tc = active and 0x00FFFFFF or 0x00DDDDFF
  emu.drawRectangle(x, y, w, h, bg, true, 1)
  emu.drawRectangle(x, y, w, h, bd, false, 1)
  local tw = measureTextPx(label)
  local tx = x + math.floor((w - tw) / 2)
  local ty = y + math.floor((h - 9) / 2)
  emu.drawString(tx, ty, label, tc, 0xFF000000, 0, 1)
end

local function drawCheckbox(x, y, w, h, label, checked, hover)
  local bg = checked and 0x20183A2A or (hover and 0x20384466 or 0x20182034)
  local bd = checked and 0x0044CC77 or (hover and 0x007799CC or 0x60556688)
  local tc = checked and 0x00FFFFFF or 0x00DDDDFF
  emu.drawRectangle(x, y, w, h, bg, true, 1)
  emu.drawRectangle(x, y, w, h, bd, false, 1)
  local bx, by = x + 3, y + 2
  emu.drawRectangle(bx, by, 10, 10, checked and 0x0044CC77 or 0x20101828, true, 1)
  emu.drawRectangle(bx, by, 10, 10, checked and 0x0088FFAA or 0x808899BB, false, 1)
  if checked then
    emu.drawRectangle(bx + 2, by + 2, 6, 6, 0x00CCFFDD, true, 1)
  end
  local ty = y + math.floor((h - 9) / 2)
  emu.drawString(x + 17, ty, label, tc, 0xFF000000, 0, 1)
end

local function updateAndDrawQol()
  if not hudSurfaceInit then
    emu.selectDrawSurface(emu.drawSurface.scriptHud, 2)
    hudSurfaceInit = true
  end

  local toggleKey = emu.isKeyPressed("F7") or emu.isKeyPressed("Insert")
  if toggleKey and not prevToggleKey then
    qolOpen = not qolOpen
    draggingSlider = false
  end
  prevToggleKey = toggleKey

  if qolToastTimer > 0 then
    qolToastTimer = qolToastTimer - 1
    if qolToastTimer == 0 then qolToast = nil end
  end

  local ox, oy, visW, visH = getVisibleViewport()
  local scr = emu.getScreenSize()
  local scrW = (scr and scr.width and scr.width > 0) and scr.width or 256
  local scrH = (scr and scr.height and scr.height > 0) and scr.height or 240
  local ms = emu.getMouseState() or {}
  local mx = ox + ((ms.x or -999) * visW / scrW)
  local my = oy + ((ms.y or -999) * visH / scrH)
  local mLeft = ms.left == true
  local mClick = mLeft and not prevMouseLeft

  -- Top-right toggle pill
  local pillTags = {}
  if qolEncPct ~= 100 or qolExpMult ~= 1 then
    table.insert(pillTags, string.format("%d%%/%dx", qolEncPct, qolExpMult))
  end
  if qolEnemy1Hp then
    table.insert(pillTags, "1HP")
  end
  if qolInfEp then
    table.insert(pillTags, "InfEP")
  end
  local pillText = "F7:QoL"
  if #pillTags > 0 then
    pillText = "F7:QoL " .. table.concat(pillTags, " ")
  end
  local pillW = measureTextPx(pillText) + 10
  local pillH = 14
  local pillX = ox + visW - pillW - 6
  local pillY = oy + 6
  local pillHover = pointInRect(mx, my, pillX, pillY, pillW, pillH)
  drawButton(pillX, pillY, pillW, pillH, pillText, qolOpen, pillHover)
  if mClick and pillHover then
    qolOpen = not qolOpen
    draggingSlider = false
    mClick = false
  end

  if not qolOpen then
    draggingSlider = false
    prevMouseLeft = mLeft
    return
  end

  -- Modal QoL Panel
  local panW = math.min(340, visW - 24)
  local panH = 208
  local panX = ox + math.floor((visW - panW) / 2)
  local panY = oy + math.floor((visH - panH) / 2)
  emu.drawRectangle(panX, panY, panW, panH, 0x180E1426, true, 1)
  emu.drawRectangle(panX, panY, panW, panH, 0x0066AAFF, false, 1)

  -- Title bar + Close [X]
  emu.drawRectangle(panX, panY, panW, 18, 0x20182A55, true, 1)
  emu.drawString(panX + 8, panY + 4, "Aurora Quest QoL Menu  (F7)", 0x00FFEE88, 0xFF000000, 0, 1)
  local clsX, clsY, clsW, clsH = panX + panW - 20, panY + 2, 16, 14
  local clsHover = pointInRect(mx, my, clsX, clsY, clsW, clsH)
  drawButton(clsX, clsY, clsW, clsH, "X", false, clsHover)
  if mClick and clsHover then
    qolOpen = false
    draggingSlider = false
    prevMouseLeft = mLeft
    return
  end

  local innerX = panX + 10
  local y = panY + 22

  -- Section 1: Encounter Rate Slider (0%..100%)
  emu.drawString(innerX, y, string.format("Encounter Rate: %d%%", qolEncPct), 0x00FFFFFF, 0xFF000000, 0, 1)
  y = y + 12
  local slX, slY, slW, slH = innerX, y, panW - 68, 12
  if mClick and pointInRect(mx, my, slX - 4, slY - 3, slW + 8, slH + 6) then
    draggingSlider = true
  end
  if not mLeft then
    draggingSlider = false
  end
  if draggingSlider then
    local t = (mx - slX) / slW
    if t < 0 then t = 0 elseif t > 1 then t = 1 end
    qolEncPct = math.floor((t * 20) + 0.5) * 5
  end
  emu.drawRectangle(slX, slY + 3, slW, 6, 0x20222A40, true, 1)
  emu.drawRectangle(slX, slY + 3, slW, 6, 0x606688AA, false, 1)
  local fillW = math.floor(slW * qolEncPct / 100)
  if fillW > 0 then
    emu.drawRectangle(slX, slY + 3, fillW, 6, 0x0044AAFF, true, 1)
  end
  local knobX = slX + fillW - 3
  emu.drawRectangle(knobX, slY, 7, slH, 0x00FFEE88, true, 1)

  -- [-] and [+] 5% step buttons next to slider
  local mBtnX = slX + slW + 6
  local pBtnX = mBtnX + 24
  local mHov = pointInRect(mx, my, mBtnX, slY - 1, 20, 14)
  local pHov = pointInRect(mx, my, pBtnX, slY - 1, 20, 14)
  drawButton(mBtnX, slY - 1, 20, 14, "-", false, mHov)
  drawButton(pBtnX, slY - 1, 20, 14, "+", false, pHov)
  if mClick and mHov then qolEncPct = math.max(0, qolEncPct - 5) end
  if mClick and pHov then qolEncPct = math.min(100, qolEncPct + 5) end

  y = y + 16
  local bx = innerX
  for i = 1, #ENC_PRESETS do
    local p = ENC_PRESETS[i]
    local lbl = p .. "%"
    local bw = 42
    local hov = pointInRect(mx, my, bx, y, bw, 14)
    drawButton(bx, y, bw, 14, lbl, qolEncPct == p, hov)
    if mClick and hov then qolEncPct = p end
    bx = bx + bw + 6
  end

  -- Section 2: EXP Multiplier
  y = y + 19
  emu.drawString(innerX, y, string.format("EXP Multiplier: %dx", qolExpMult), 0x00FFFFFF, 0xFF000000, 0, 1)
  y = y + 12
  bx = innerX
  for i = 1, #EXP_CHOICES do
    local mult = EXP_CHOICES[i]
    local lbl = mult .. "x"
    local bw = (mult >= 10) and 38 or 34
    local hov = pointInRect(mx, my, bx, y, bw, 14)
    drawButton(bx, y, bw, 14, lbl, qolExpMult == mult, hov)
    if mClick and hov then qolExpMult = mult end
    bx = bx + bw + 5
  end

  -- Section 3: Money (CT)
  y = y + 19
  local curCT = readMoneyCT()
  emu.drawString(innerX, y, string.format("Money (CT): %d CT", curCT), 0x00FFFFFF, 0xFF000000, 0, 1)
  y = y + 12
  local ctBtns = {
    { lbl = "+1k",   fn = function(c) return c + 1000 end },
    { lbl = "+10k",  fn = function(c) return c + 10000 end },
    { lbl = "+100k", fn = function(c) return c + 100000 end },
    { lbl = "999k",  fn = function(_) return 999999 end },
    { lbl = "Zero",  fn = function(_) return 0 end },
  }
  bx = innerX
  for i = 1, #ctBtns do
    local b = ctBtns[i]
    local bw = 54
    local hov = pointInRect(mx, my, bx, y, bw, 14)
    drawButton(bx, y, bw, 14, b.lbl, false, hov)
    if mClick and hov then
      writeMoneyCT(b.fn(curCT))
    end
    bx = bx + bw + 6
  end

  -- Section 4: Party Heal (EP / MP)
  y = y + 19
  emu.drawString(innerX, y, "Party:", 0x00FFFFFF, 0xFF000000, 0, 1)
  y = y + 12
  local healEpHov = pointInRect(mx, my, innerX, y, 88, 14)
  drawButton(innerX, y, 88, 14, "Heal EP", false, healEpHov)
  if mClick and healEpHov then
    healParty(false)
  end
  local healAllX = innerX + 94
  local healAllHov = pointInRect(mx, my, healAllX, y, 110, 14)
  drawButton(healAllX, y, 110, 14, "Heal EP + MP", false, healAllHov)
  if mClick and healAllHov then
    healParty(true)
  end

  -- Section 5: Battle Cheats
  y = y + 19
  emu.drawString(innerX, y, "Battle Cheats:", 0x00FFFFFF, 0xFF000000, 0, 1)
  y = y + 12
  local e1HpHov = pointInRect(mx, my, innerX, y, 152, 14)
  drawCheckbox(innerX, y, 152, 14, "Enemies 1 HP", qolEnemy1Hp, e1HpHov)
  if mClick and e1HpHov then
    qolEnemy1Hp = not qolEnemy1Hp
    qolToast = "Enemies 1 HP: " .. (qolEnemy1Hp and "ON" or "OFF")
    qolToastTimer = 120
  end
  local infEpX = innerX + 160
  local infEpHov = pointInRect(mx, my, infEpX, y, 152, 14)
  drawCheckbox(infEpX, y, 152, 14, "Permanent EP", qolInfEp, infEpHov)
  if mClick and infEpHov then
    qolInfEp = not qolInfEp
    if qolInfEp then
      refillPartyEpSilent()
    end
    qolToast = "Permanent EP (Battle): " .. (qolInfEp and "ON" or "OFF")
    qolToastTimer = 120
  end

  if qolToast then
    emu.drawString(innerX, panY + panH - 13, qolToast, 0x0088FF88, 0xFF000000, 0, 1)
  end

  prevMouseLeft = mLeft
end

local function onGameplayTlStore()
  -- Verify Bank +$0C (STA $7471) is currently mapped at ADDR_TL_STORE
  if emu.read(ADDR_TL_STORE, emu.memType.pceMemory) ~= 0x8D
     or emu.read(ADDR_TL_STORE + 1, emu.memType.pceMemory) ~= 0x71
     or emu.read(ADDR_TL_STORE + 2, emu.memType.pceMemory) ~= 0x74 then
    return
  end
  local st = emu.getState()
  local nid = st and st["cpu.a"] or 0
  local txt = GAMEPLAY_TL[nid]
  if txt and #txt > 0 then
    activeGameplayTl = txt
    gameplayTlTimer = 480
  end
end

local function onGameplayD1New()
  activeGameplayTl = nil
  gameplayTlTimer = 0
end

local function bcdToInt(b)
  return math.floor(b / 16) * 10 + (b % 16)
end

local function findTrackByNum(num)
  for i = 1, #TRACKS do
    if TRACKS[i].num == num then
      return TRACKS[i]
    end
  end
  return nil
end

-- Hook System Card 3.0 BIOS CD_PLAY ($E012)
local function onCdPlay()
  local bh = emu.read(0x20FB, emu.memType.pceMemory)
  local al = emu.read(0x20F8, emu.memType.pceMemory)
  local ah = emu.read(0x20F9, emu.memType.pceMemory)
  local bl = emu.read(0x20FA, emu.memType.pceMemory)
  local trk = nil

  local mode = bh & 0xC0
  if mode == 0x80 then
    -- Track number mode (BCD in _al)
    trk = findTrackByNum(bcdToInt(al))
  elseif mode == 0x00 then
    -- LBA mode (_al = hi, _ah = mid, _bl = lo)
    local lba = al * 65536 + ah * 256 + bl
    trk = findTrack(lba)
  end

  if trk then
    curTrk = trk
    curElapsed = -1.0 -- wait for CD drive seek delay to finish before displaying
    isPlaying = true
    syncCooldown = 10
    emu.log(string.format("Aurora Subs: CD_PLAY Track %02d (bh=$%02X al=$%02X)", trk.num, bh, al))
  else
    emu.log(string.format("Aurora Subs: CD_PLAY unknown (bh=$%02X al=$%02X ah=$%02X bl=$%02X)", bh, al, ah, bl))
  end
end

-- Hook CD_PAUSE ($E018), CD_READ ($E009), CD_RESET ($E003)
local function onCdStop()
  if isPlaying then
    isPlaying = false
    curTrk = nil
    curElapsed = -1.0
    syncCooldown = 0
  end
end

local function syncFromCdState()
  local st = emu.getState()
  if (st["cdrom.audioPlayer.seekDelay"] or 0) > 0 then
    curElapsed = -1.0
    syncCooldown = 10
    return true
  end

  local curSec = st["cdrom.audioPlayer.currentSector"]
  local curSamp = st["cdrom.audioPlayer.currentSample"] or 0
  local endSec = st["cdrom.audioPlayer.endSector"] or 0
  local trk = curSec and findTrack(curSec) or nil

  if trk and trk.mode == "AUDIO" and (endSec == 0 or curSec <= endSec) then
    curTrk = trk
    curElapsed = (curSec - trk.first + curSamp / 588.0) / 75.0
    syncCooldown = 60
    return true
  elseif endSec > 0 and curSec and curSec > endSec then
    onCdStop()
    return false
  end

  syncCooldown = 60
  return true
end

local function onEndFrame()
  updateAndDrawQol()

  -- Draw active gameplay TL Note banner even when no CD-DA cutscene is playing
  if gameplayTlTimer > 0 then
    if emu.read(0x7FFD, emu.memType.pceMemory) ~= 0 then
      gameplayTlTimer = math.max(gameplayTlTimer, 180)
    else
      gameplayTlTimer = gameplayTlTimer - 1
      if gameplayTlTimer == 0 then
        activeGameplayTl = nil
      end
    end
  end

  if activeGameplayTl and not isPlaying then
    if not hudSurfaceInit then
      emu.selectDrawSurface(emu.drawSurface.scriptHud, 2)
      hudSurfaceInit = true
    end
    local ox, oy, visW, visH = getVisibleViewport()
    local maxTextW = math.max(120, visW - 44)
    local tlWrapped = wrapLinesPx("TL Note: " .. activeGameplayTl, maxTextW)
    local yTop = oy + (SHOW_HUD and 20 or 10)
    drawCenteredBox(tlWrapped, yTop, 0x00FFEE88, 0x35101028, 0x60FFCC44, ox, visW)
  end

  if not isPlaying or not curTrk then
    if startupFrames < 12 then
      startupFrames = startupFrames + 1
      if startupFrames == 2 then
        local st = emu.getState()
        probeSec1 = st["cdrom.audioPlayer.currentSector"]
      elseif startupFrames == 10 and probeSec1 then
        local st = emu.getState()
        local sec2 = st["cdrom.audioPlayer.currentSector"]
        if sec2 and sec2 > probeSec1 then
          local trk = findTrack(sec2)
          if trk and trk.mode == "AUDIO" then
            isPlaying = true
            curTrk = trk
            syncFromCdState()
          end
        end
      end
    end
    return
  end

  syncCooldown = syncCooldown - 1
  if syncCooldown <= 0 then
    if not syncFromCdState() then
      return
    end
  elseif curElapsed >= 0 then
    curElapsed = curElapsed + PCE_FRAME_SEC
  end

  if curElapsed < 0 then
    return
  end

  local trackSubs = SUBS[curTrk.num]
  if not trackSubs and not SHOW_HUD then
    return
  end

  if not hudSurfaceInit then
    emu.selectDrawSurface(emu.drawSurface.scriptHud, 2)
    hudSurfaceInit = true
  end

  local ox, oy, visW, visH = getVisibleViewport()

  if SHOW_HUD then
    local subTag = trackSubs and "[SUBS]" or "[BGM]"
    local hud = string.format("Track %02d %s %s", curTrk.num, subTag, formatTime(curElapsed))
    emu.drawString(ox + 8, oy + 6, hud, 0x0088FF88, 0x40000000, 0, 1)
  end

  if not trackSubs then return end

  local tQuery = curElapsed + SUB_TIMING_OFFSET
  local activeLine = nil
  for i = 1, #trackSubs do
    local ln = trackSubs[i]
    if tQuery >= ln.s and tQuery <= ln.e then
      activeLine = ln
      break
    end
  end

  if activeLine then
    local maxTextW = math.max(120, visW - 44)
    local mainText = activeLine.text
    if activeLine.spk and #activeLine.spk > 0 then
      mainText = "[" .. activeLine.spk .. "] " .. mainText
    end
    local wrapped = wrapLinesPx(mainText, maxTextW)
    local boxH = #wrapped * 10 + 8
    local yBottom = oy + visH - boxH - 10
    drawCenteredBox(wrapped, yBottom, 0x00FFFFFF, 0x35000000, 0x804488FF, ox, visW)

    if activeLine.tl and #activeLine.tl > 0 then
      local tlWrapped = wrapLinesPx("TL Note: " .. activeLine.tl, maxTextW)
      local yTop = oy + (SHOW_HUD and 20 or 10)
      drawCenteredBox(tlWrapped, yTop, 0x00FFEE88, 0x35101028, 0x60FFCC44, ox, visW)
    end
  end
end

emu.addMemoryCallback(onCdPlay, emu.callbackType.exec, 0xE012, 0xE012)
emu.addMemoryCallback(onCdStop, emu.callbackType.exec, 0xE018, 0xE018)
emu.addMemoryCallback(onCdStop, emu.callbackType.exec, 0xE009, 0xE009)
emu.addMemoryCallback(onCdStop, emu.callbackType.exec, 0xE003, 0xE003)
if ADDR_TL_STORE and ADDR_D1_NEW then
  emu.addMemoryCallback(onGameplayTlStore, emu.callbackType.exec, ADDR_TL_STORE, ADDR_TL_STORE)
  emu.addMemoryCallback(onGameplayD1New, emu.callbackType.exec, ADDR_D1_NEW, ADDR_D1_NEW)
end
emu.addMemoryCallback(onEncounterCheck, emu.callbackType.exec, 0x610E, 0x610E)
emu.addMemoryCallback(onBattleExp, emu.callbackType.exec, 0x87D4, 0x87D4)
emu.addMemoryCallback(onBattleInit, emu.callbackType.exec, 0x65DE, 0x65DE)
emu.addMemoryCallback(onBattleLoadEnemy, emu.callbackType.exec, 0x94DF, 0x94DF)
emu.addMemoryCallback(onBattlePartyWriteback, emu.callbackType.exec, 0x964E, 0x964E)
emu.addEventCallback(onEndFrame, emu.eventType.endFrame)
emu.displayMessage("Aurora Subs", "Loaded Subtitles + QoL Menu (F7)!")
''')

    print(f"Generated {OUT_LUA} ({os.path.getsize(OUT_LUA):,} bytes)")
    print("Audio timestamp calibration:")
    for tnum, st in cal_reports:
        print(
            f"  Track {tnum:02d}: audio_end={st['audio_end']:.2f}s (bin={st['bin_dur']:.2f}s) | "
            f"orig={st['orig_s0']:.2f}..{st['orig_e_last']:.2f}s | scale={st['scale']:.3f} -> "
            f"cal={st['new_s0']:.2f}..{st['new_e_last']:.2f}s"
        )
    print("Track LBA map:")
    for trk in tracks:
        tag = f"  <-- {len(subs_by_track[trk['num']]['lines'])} sub lines" if trk["num"] in subs_by_track else ""
        print(f"  Track {trk['num']:02d} ({trk['mode']:10s}): LBA {trk['first']:6d} .. {trk['last']:6d}{tag}")


if __name__ == "__main__":
    main()
