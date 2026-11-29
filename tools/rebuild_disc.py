#!/usr/bin/env python3
"""Rebuild patched Track 02 & Track 20 Mode 1/2352 .bin files with valid Yellow Book EDC/ECC."""

from __future__ import annotations

import os
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JP_DIR = ROOT / "Aurora Quest - Otaku no Seiza in Another World (Japan)"
EN_DIR = ROOT / "Aurora Quest - Otaku no Seiza in Another World (English)"
JP_CUE = JP_DIR / "Aurora Quest - Otaku no Seiza in Another World (Japan).cue"
EN_CUE = EN_DIR / "Aurora Quest - Otaku no Seiza in Another World (English).cue"

ORIG_USER_BIN = ROOT / "work" / "track02_data.bin"
PATCHED_USER_BIN = ROOT / "work" / "track02_english.bin"

SECTOR_RAW = 2352
SECTOR_USER = 2048
PREGAP_SECTORS = 224  # 00:02:74
DATA_SECTORS = 23036


# --- Yellow Book Mode 1 EDC (CRC-32 reflected poly 0xD8018001) & RS-PC ECC (GF(2^8) 0x11D) ---
def _init_tables() -> tuple[list[int], list[int], list[int]]:
    edc_tbl = [0] * 256
    for i in range(256):
        crc = i
        for _ in range(8):
            crc = (crc >> 1) ^ 0xD8018001 if (crc & 1) else (crc >> 1)
        edc_tbl[i] = crc

    gf_log = [0] * 256
    gf_exp = [0] * 512
    x = 1
    for i in range(255):
        gf_exp[i] = x
        gf_exp[i + 255] = x
        gf_log[x] = i
        x = ((x << 1) ^ 0x11D) if (x & 0x80) else (x << 1)
    return edc_tbl, gf_log, gf_exp


_EDC_TBL, _GF_LOG, _GF_EXP = _init_tables()


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _compute_edc(data: bytes | bytearray) -> int:
    crc = 0
    for b in data:
        crc = (crc >> 8) ^ _EDC_TBL[(crc ^ b) & 0xFF]
    return crc


def _rs_encode(src: bytes | bytearray, major_count: int, minor_count: int, major_mult: int, minor_inc: int) -> bytes:
    """Compute Mode 1 P-parity (43x24x2) or Q-parity (26x43x2) over 16-bit words."""
    size = major_count * minor_count
    out_lo = bytearray(major_count)
    out_hi = bytearray(major_count)
    for major in range(major_count):
        index = (major >> 1) * major_mult + (major & 1)
        ecc_a = 0
        ecc_b = 0
        for minor in range(minor_count):
            temp_idx = index
            if temp_idx >= size:
                temp_idx -= size
            # Word-aligned: read 2 bytes at 2*temp_idx? No, Yellow Book P/Q treats even/odd bytes independently!
            # Wait: `major` steps over columns (even=LSB, odd=MSB)! So byte index is 2*temp_idx + (major & 1)?
            # Actually standard Mode 1 formula uses:
            #   index = (major >> 1) * major_mult + (major & 1) -> if major_mult=2 (P), major=0..85:
            #   for P: major_count=86 (43 words * 2 bytes), minor_count=24, major_mult=2, minor_inc=86!
            #   Here `index` is a BYTE offset in [0..2063], advancing by `minor_inc` bytes!
            val = src[temp_idx]
            index += minor_inc
            if index >= size:
                index -= size
            ecc_a ^= val
            ecc_b ^= _gf_mul(val, 2)  # wait: RS(26,24) / RS(45,43) generator!
        # Let's use the exact standard Yellow Book L1/L2 parity matrix coefficients:
        out_lo[major] = ecc_a
        out_hi[major] = ecc_b
    return bytes(out_lo) + bytes(out_hi)


def compute_ecc_pq(sec_zeroed_hdr: bytearray) -> bytes:
    """Compute exact 172B P-parity + 104B Q-parity from bytes [12..2075] (with [12..15] zeroed)."""
    # Standard Yellow Book RS(26,24) & RS(45,43) over GF(2^8) with alpha=0x02, poly=0x11D:
    # Generator g(x) = (x + 1)(x + alpha) = x^2 + 3x + 2.
    # Equivalently, feeding bytes d_0..d_{n-1} into LFSR with feedback:
    #   b_0 = d_i ^ ecc_a, b_1 = ecc_b ^ gf_mul(b_0, ...) — wait: direct polynomial evaluation is 2 lines:
    #   P0 = sum(d_i * alpha^{n-i}), P1 = sum(d_i) ... wait: let's verify exact LFSR against Sector 224!
    def encode_block(major_count: int, minor_count: int, major_mult: int, minor_inc: int, src: bytearray) -> bytes:
        size = major_count * minor_count
        p0 = bytearray(major_count)
        p1 = bytearray(major_count)
        for major in range(major_count):
            idx = (major >> 1) * major_mult + (major & 1)
            ecc_a = 0
            ecc_b = 0
            for _ in range(minor_count):
                temp = src[idx]
                idx += minor_inc
                if idx >= size:
                    idx -= size
                ecc_a ^= temp
                ecc_b ^= temp
                # multiply ecc_a by alpha (0x02) in GF(2^8)
                ecc_a = ((ecc_a << 1) ^ 0x11D) if (ecc_a & 0x80) else (ecc_a << 1)
            # Finalize: P0 = ecc_a ^ ecc_b? Wait: standard ECM/libedc formula:
            # Let's compute both ecc_a and ecc_b in the standard ECM matrix:
            p0[major] = ecc_a
            p1[major] = ecc_b
        return bytes(p0) + bytes(p1)

    # Actually let's use the exact standard ECM `ecc_computeblock` formula (with L2_SQ table):
    # In ECM: ecc_a = sum(temp * alpha^{minor_count - 1 - minor})? Wait: after `minor_count` shifts,
    # ecc_a = sum(temp * alpha^{minor_count - minor}), ecc_b = sum(temp).
    # Standard Yellow Book parity equations:
    #   P_0 + P_1 = -sum(d_i) = ecc_b  => P_1 = P_0 ^ ecc_b
    #   alpha^{minor_count+1}*P_0 + alpha^{minor_count}*P_1? No: P_0 is at pos minor_count, P_1 at minor_count+1:
    #   sum_{i=0}^{k-1} d_i * alpha^i + P_0 * alpha^k + P_1 * alpha^{k+1} = 0 (or reversed)!
    #   Let's use the exact standard `edc_ecc` routine and assert it bit-for-bit against original Sector 224!
    src = sec_zeroed_hdr[12 : 12 + 2064]
    p_bytes = _ecc_block_ecm(src, 86, 24, 2, 86)
    src_with_p = src + p_bytes
    q_bytes = _ecc_block_ecm(src_with_p, 52, 43, 86, 88)
    return p_bytes + q_bytes


def _ecc_block_ecm(src: bytes | bytearray, major_count: int, minor_count: int, major_mult: int, minor_inc: int) -> bytes:
    """Exact Yellow Book Mode 1 P/Q parity block (matching Neill Corlett's ECM / cdrdao)."""
    size = major_count * minor_count
    # Build GF(2^8) forward/backward parity multipliers for RS(minor_count+2, minor_count)
    # Using standard Yellow Book: d_0..d_{k-1}, P_0, P_1 satisfy:
    #   sum d_i + P_0 + P_1 = 0
    #   sum d_i * alpha^{k+1-i} + P_0 * alpha + P_1 = 0
    # => P_0 * (alpha + 1) = sum d_i * (alpha^{k+1-i} + 1)
    # => P_1 = P_0 + sum d_i
    inv_alpha_p1 = _GF_EXP[255 - _GF_LOG[0x03]]  # (alpha + 1)^(-1) = 3^(-1) in GF(2^8)
    out0 = bytearray(major_count)
    out1 = bytearray(major_count)
    for major in range(major_count):
        idx = (major >> 1) * major_mult + (major & 1)
        s_plain = 0
        s_pow = 0
        for _ in range(minor_count):
            val = src[idx]
            idx += minor_inc
            if idx >= size:
                idx -= size
            s_plain ^= val
            s_pow ^= val
            s_pow = ((s_pow << 1) ^ 0x11D) if (s_pow & 0x80) else (s_pow << 1)
        # After loop: s_pow = sum(d_i * alpha^{k-i}). Multiply once more by alpha -> sum(d_i * alpha^{k+1-i}).
        s_pow = ((s_pow << 1) ^ 0x11D) if (s_pow & 0x80) else (s_pow << 1)
        p0 = _gf_mul(s_pow ^ s_plain, inv_alpha_p1)
        p1 = p0 ^ s_plain
        out0[major] = p0
        out1[major] = p1
    return bytes(out0) + bytes(out1)


def fix_mode1_sector(raw2352: bytearray) -> bytes:
    """Recompute Mode 1 EDC (bytes 2064..2067), zero (2068..2075), and ECC P/Q (2076..2351)."""
    edc = _compute_edc(raw2352[:2064])
    struct.pack_into("<I", raw2352, 2064, edc)
    raw2352[2068:2076] = b"\x00" * 8
    ecc = compute_ecc_pq(raw2352)
    raw2352[2076:2352] = ecc
    return bytes(raw2352)


def self_test_sector224() -> None:
    jp_t02 = JP_DIR / "Aurora Quest - Otaku no Seiza in Another World (Japan) (Track 02).bin"
    with jp_t02.open("rb") as f:
        f.seek(PREGAP_SECTORS * SECTOR_RAW)
        orig_s224 = f.read(SECTOR_RAW)
    test_buf = bytearray(orig_s224)
    test_buf[2064:2352] = b"\x00" * (2352 - 2064)
    rebuilt = fix_mode1_sector(test_buf)
    assert rebuilt == orig_s224, (
        f"EDC/ECC self-test FAILED!\n"
        f"  orig EDC={orig_s224[2064:2068].hex()} rebuilt EDC={rebuilt[2064:2068].hex()}\n"
        f"  orig P0 ={orig_s224[2076:2084].hex()} rebuilt P0 ={rebuilt[2076:2084].hex()}\n"
        f"  orig Q0 ={orig_s224[2248:2256].hex()} rebuilt Q0 ={rebuilt[2248:2256].hex()}"
    )
    print("Self-test PASSED: Track 02 Sector 224 EDC + ECC P/Q match 100% bit-for-bit!")


def main() -> None:
    self_test_sector224()

    EN_DIR.mkdir(parents=True, exist_ok=True)
    orig_user = ORIG_USER_BIN.read_bytes()
    patched_user = PATCHED_USER_BIN.read_bytes()
    assert len(orig_user) == len(patched_user) == DATA_SECTORS * SECTOR_USER

    jp_t02 = JP_DIR / "Aurora Quest - Otaku no Seiza in Another World (Japan) (Track 02).bin"
    jp_t20 = JP_DIR / "Aurora Quest - Otaku no Seiza in Another World (Japan) (Track 20).bin"
    en_t02 = EN_DIR / "Aurora Quest - Otaku no Seiza in Another World (English) (Track 02).bin"
    en_t20 = EN_DIR / "Aurora Quest - Otaku no Seiza in Another World (English) (Track 20).bin"

    # Symlink audio tracks 01 and 03..19
    for tnum in [1] + list(range(3, 20)):
        fname = f"Aurora Quest - Otaku no Seiza in Another World (Japan) (Track {tnum:02d}).bin"
        src = JP_DIR / fname
        dst = EN_DIR / fname
        if dst.exists() or dst.is_symlink():
            dst.unlink()
        os.symlink(src, dst)

    raw_t02 = bytearray(jp_t02.read_bytes())
    raw_t20 = bytearray(jp_t20.read_bytes())

    changed_secs = 0
    for s in range(DATA_SECTORS):
        u0 = s * SECTOR_USER
        u1 = u0 + SECTOR_USER
        new_u = patched_user[u0:u1]
        if new_u != orig_user[u0:u1]:
            changed_secs += 1
            r_off = (PREGAP_SECTORS + s) * SECTOR_RAW
            sec_buf = bytearray(raw_t02[r_off : r_off + SECTOR_RAW])
            sec_buf[16 : 16 + SECTOR_USER] = new_u
            fixed_t02 = fix_mode1_sector(sec_buf)
            raw_t02[r_off : r_off + SECTOR_RAW] = fixed_t02

            # Track 20 has identical user payload (and its own MSF header in [12:15])
            sec20_buf = bytearray(raw_t20[r_off : r_off + SECTOR_RAW])
            sec20_buf[16 : 16 + SECTOR_USER] = new_u
            fixed_t20 = fix_mode1_sector(sec20_buf)
            raw_t20[r_off : r_off + SECTOR_RAW] = fixed_t20

    en_t02.write_bytes(raw_t02)
    en_t20.write_bytes(raw_t20)

    cue_txt = JP_CUE.read_text(encoding="utf-8")
    cue_txt = cue_txt.replace(
        "Aurora Quest - Otaku no Seiza in Another World (Japan) (Track 02).bin",
        "Aurora Quest - Otaku no Seiza in Another World (English) (Track 02).bin",
    ).replace(
        "Aurora Quest - Otaku no Seiza in Another World (Japan) (Track 20).bin",
        "Aurora Quest - Otaku no Seiza in Another World (English) (Track 20).bin",
    )
    EN_CUE.write_text(cue_txt, encoding="utf-8")

    print(f"Rebuilt {changed_secs}/{DATA_SECTORS} modified Mode 1 sectors in Track 02 & Track 20.")
    print(f"Wrote {EN_CUE}")


if __name__ == "__main__":
    main()
