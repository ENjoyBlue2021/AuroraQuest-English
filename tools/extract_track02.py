#!/usr/bin/env python3
"""
Extract raw 2048-byte Mode 1 user sectors from Track 02 of Aurora Quest (PCE Super CD-ROM2),
verify Track 20 matches Track 02, and inspect the Hudson IPL header.
"""
import os
import struct
import sys

GAME_DIR = "Aurora Quest - Otaku no Seiza in Another World (Japan)"
TRACK02 = os.path.join(GAME_DIR, "Aurora Quest - Otaku no Seiza in Another World (Japan) (Track 02).bin")
TRACK20 = os.path.join(GAME_DIR, "Aurora Quest - Otaku no Seiza in Another World (Japan) (Track 20).bin")
OUT_BIN = "work/track02_data.bin"

SECTOR_RAW = 2352
SECTOR_USER = 2048
USER_OFFSET = 16  # Mode 1: 12-byte sync + 4-byte header (MSF + mode)
PREGAP_SECTORS = 2 * 75 + 74  # INDEX 01 00:02:74 = 224 sectors


def inspect_track(path):
    size = os.path.getsize(path)
    total_sectors = size // SECTOR_RAW
    rem = size % SECTOR_RAW
    print(f"{os.path.basename(path)}: {size:,} bytes = {total_sectors:,} raw sectors (rem={rem})")
    return total_sectors


def extract_user_data(src_path, dst_path, skip_sectors, count_sectors):
    os.makedirs(os.path.dirname(dst_path), exist_ok=True)
    with open(src_path, "rb") as fin, open(dst_path, "wb") as fout:
        fin.seek(skip_sectors * SECTOR_RAW)
        for i in range(count_sectors):
            raw = fin.read(SECTOR_RAW)
            if len(raw) < SECTOR_RAW:
                raise RuntimeError(f"Short read at sector {i}")
            mode = raw[15]
            if mode != 1:
                print(f"  [!] Sector {i} (file sector {skip_sectors + i}) has mode={mode} (expected 1)")
                break
            fout.write(raw[USER_OFFSET : USER_OFFSET + SECTOR_USER])
        return i + 1 if mode == 1 else i


def parse_hudson_ipl(data):
    """Parse standard PC Engine CD-ROM2 IPL header at sector 1 (offset 0x800)."""
    print("\n--- Sector 0 (0x0000) preview ---")
    s0 = data[0:2048]
    nonzero_s0 = sum(1 for b in s0 if b != 0)
    print(f"Sector 0 non-zero bytes: {nonzero_s0}/2048")
    if nonzero_s0:
        print(s0[:64].hex(" "))

    print("\n--- Sector 1 (0x0800) Hudson IPL Header ---")
    ipl = data[0x800:0x1000]
    # Standard PCE CD IPL header format (offset 0x00 in sector 1):
    # 0x00..0x02: Boot program start sector (24-bit big-endian)
    # 0x03:       Number of sectors to load
    # 0x04..0x05: Load address (16-bit little-endian)
    # 0x06..0x07: Exec address (16-bit little-endian)
    # 0x08..0x0C: MPR2..MPR6 bank mapping (5 bytes)
    # 0x0D:       Open mode / flags
    # 0x0E..0x1F: Graphics/ADPCM/etc params
    # 0x20..0x35: "PC Engine CD-ROM SYSTEM"
    # 0x36..0x4B: "Copyright HUDSON SOFT / NEC Home Electronics,Ltd."
    # 0x4C..0x61: Program name
    boot_sec = (ipl[0] << 16) | (ipl[1] << 8) | ipl[2]
    boot_cnt = ipl[3]
    load_addr = struct.unpack_from("<H", ipl, 4)[0]
    exec_addr = struct.unpack_from("<H", ipl, 6)[0]
    mprs = list(ipl[8:13])
    open_mode = ipl[13]
    sig = ipl[0x20:0x38].decode("ascii", errors="replace").rstrip("\x00 ")
    copyr = ipl[0x38:0x6A].decode("ascii", errors="replace").rstrip("\x00 ")
    title = ipl[0x6A:0x80].decode("shift_jis", errors="replace").rstrip("\x00 ")

    print(f"Boot start sector : {boot_sec} (offset 0x{boot_sec * 2048:X})")
    print(f"Boot sector count : {boot_cnt} ({boot_cnt * 2048} bytes)")
    print(f"Load address      : ${load_addr:04X}")
    print(f"Exec address      : ${exec_addr:04X}")
    print(f"MPR2..MPR6        : {[f'${m:02X}' for m in mprs]}")
    print(f"Open mode         : ${open_mode:02X}")
    print(f"Raw header 00..1F : {ipl[0:0x20].hex(' ')}")
    print(f"Signature         : {sig!r}")
    print(f"Copyright/Info    : {copyr!r}")
    print(f"Title field       : {title!r}")
    # Also dump ASCII/hex of 0x20..0x90
    print("\nIPL bytes 0x20..0x90:")
    for off in range(0x20, 0x90, 16):
        chunk = ipl[off:off+16]
        asc = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        print(f"  0x{off:02X}: {chunk.hex(' '):47s}  {asc}")


def main():
    t02_total = inspect_track(TRACK02)
    t20_total = inspect_track(TRACK20)

    data_sectors = t20_total - PREGAP_SECTORS
    postgap_sectors = (t02_total - PREGAP_SECTORS) - data_sectors
    print(f"\nPregap: {PREGAP_SECTORS} sectors | Data: {data_sectors} sectors | Track 02 postgap: {postgap_sectors} sectors")

    extracted = extract_user_data(TRACK02, OUT_BIN, PREGAP_SECTORS, data_sectors)
    print(f"Extracted {extracted:,} sectors ({extracted * SECTOR_USER:,} bytes) -> {OUT_BIN}")

    with open(OUT_BIN, "rb") as f:
        header_data = f.read(0x2000)
    parse_hudson_ipl(header_data)


if __name__ == "__main__":
    main()
