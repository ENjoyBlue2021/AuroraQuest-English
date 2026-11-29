#!/usr/bin/env python3
"""Headless Mesen2 --testRunner verification of Aurora Quest (English) + aurora_subs.lua."""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MESEN = ROOT / "Mesen2" / "bin" / "linux-x64" / "Release" / "Mesen"
EN_CUE = ROOT / "Aurora Quest - Otaku no Seiza in Another World (English)" / "Aurora Quest - Otaku no Seiza in Another World (English).cue"
SUBS_LUA = ROOT / "lua" / "aurora_subs.lua"
RUNTIME_JSON = ROOT / "translation" / "tl_notes_runtime.json"
SCREENSHOT_OUT = ROOT / "work" / "english_boot_verify.png"


def main() -> None:
    meta = json.loads(RUNTIME_JSON.read_text(encoding="utf-8"))
    addr_tl_store = meta["addr_tl_store"]
    addr_d1_new = meta["addr_d1_new"]
    addr_tl_note_id = meta["addr_tl_note_id"]
    sample_nid = int(sorted(meta["notes"].keys(), key=int)[0])

    subs_code = SUBS_LUA.read_text(encoding="utf-8")
    SCREENSHOT_OUT.parent.mkdir(parents=True, exist_ok=True)

    test_lua = subs_code + f"""

local vf = 0
local dec2Count = 0
local dec1Count = 0
local hookVerified = false

emu.addEventCallback(function()
  if (vf >= 150 and vf <= 155) or (vf >= 320 and vf <= 325) or (vf >= 520 and vf <= 525) or (vf >= 720 and vf <= 725) or (vf >= 920 and vf <= 925) then
    emu.setInput({{run = true}}, 0)
  elseif (vf >= 620 and vf <= 625) or (vf >= 820 and vf <= 825) or (vf >= 1020 and vf <= 1025) then
    emu.setInput({{i = true}}, 0)
  else
    emu.setInput({{}}, 0)
  end
end, emu.eventType.inputPolled)

emu.addMemoryCallback(function()
  dec2Count = dec2Count + 1
  if dec2Count <= 5 then
    local p0 = emu.read(0x2000, emu.memType.pceMemory) + emu.read(0x2001, emu.memType.pceMemory) * 256
    print(string.format("VERIFY_DEC2 #%d f=%d ptr=$%04X", dec2Count, vf, p0))
  end
end, emu.callbackType.exec, 0x6B9E, 0x6B9E)

emu.addMemoryCallback(function()
  dec1Count = dec1Count + 1
end, emu.callbackType.exec, 0x68F6, 0x68F6)

emu.addEventCallback(function()
  vf = vf + 1
  if vf == 1100 then
    local b2843 = emu.read(0x2843, emu.memType.pceMemory)
    local h68f6 = emu.read(0x68F6, emu.memType.pceMemory)
    local h6ba9 = emu.read(0x6BA9, emu.memType.pceMemory)
    local h735b = emu.read(0x735B, emu.memType.pceMemory)
    local d1new = emu.read(0x{addr_d1_new:04X}, emu.memType.pceMemory)
    hookVerified = (b2843 == 0x68 and h68f6 == 0x4C and h6ba9 == 0x4C and h735b == 0xE0 and d1new == 0x9C)
    print(string.format("VERIFY_HOOK f=%d $2843=$%02X $68F6=$%02X $6BA9=$%02X $735B=$%02X d1new=$%02X ok=%s",
      vf, b2843, h68f6, h6ba9, h735b, d1new, tostring(hookVerified)))

    -- Trigger gameplay TL Note banner directly for HUD verification
    activeGameplayTl = GAMEPLAY_TL[{sample_nid}]
    gameplayTlTimer = 240
  end

  if vf == 1150 then
    local png = emu.takeScreenshot()
    local hex = {{}}
    for i = 1, #png do
      hex[i] = string.format("%02x", png:byte(i))
    end
    print("PNG_HEX:" .. table.concat(hex))
    local st = emu.getState()
    print(string.format("VERIFY_END f=%d pc=$%04X dec1=%d dec2=%d hook=%s tl_active=%s",
      vf, st["cpu.pc"] or 0, dec1Count, dec2Count, tostring(hookVerified), tostring(activeGameplayTl ~= nil)))
    if not hookVerified or dec2Count == 0 then
      emu.stop(1)
    else
      emu.stop(0)
    end
  end
end, emu.eventType.endFrame)
"""
    with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as tf:
        tf.write(test_lua)
        lua_path = tf.name

    res = subprocess.run([str(MESEN), "--testRunner", str(EN_CUE), lua_path], capture_output=True, text=True, timeout=30)
    print("Mesen exit:", res.returncode)
    for ln in res.stdout.splitlines():
        if ln.startswith("PNG_HEX:"):
            png_bytes = bytes.fromhex(ln[len("PNG_HEX:") :])
            SCREENSHOT_OUT.write_bytes(png_bytes)
            print(f"  Saved screenshot -> {SCREENSHOT_OUT} ({len(png_bytes):,} bytes)")
        elif not ln.startswith("[SCSI]"):
            print(" ", ln)
    if res.stderr.strip():
        print("stderr:", res.stderr[-400:])
    assert res.returncode == 0, "Mesen verification failed!"


if __name__ == "__main__":
    main()
