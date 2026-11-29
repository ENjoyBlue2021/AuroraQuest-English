"""Symbolic HuC6280 mini-assembler and text-engine hook builder for Aurora Quest.

Architecture:
- Kernel free area ($7353..$7471, 287 bytes, present in all 5 kernel copies):
  Tiny trampolines, `read_ptr_byte` (MPR6 bank switcher), and 14 bytes of state ($7464..$7471).
- Resident Bank +$10 ($DB00..$DFFD, 1,278 bytes, mirrored across Boot/Restore/Battle/Kotobuki):
  DTE table (98 non-recursive ASCII pairs) + `render_8x12` + `step_stream` + `d1_body` + `d2_body` + `d3_body`,
  followed by Battle +$10 overflow pool starting at `pool_start_va`.
- Compact 8x12 RPG font split across permanently-resident Banks +$02 ($BE54) and +$08 ($BE77).
"""

from __future__ import annotations

from font_8x12 import FONT_8X12

FREE_START = 0x7353
STATE_BASE = 0x7464  # [d1_mode, d1_orig_lo, d1_orig_hi, d2_mode, d2_orig_lo, d2_orig_hi]
ST_MODE = STATE_BASE
ST_ORIG_LO = STATE_BASE + 1
ST_ORIG_HI = STATE_BASE + 2
D1_DTE2 = 0x746A
D2_DTE2 = 0x746B
SAVED_MPR6 = 0x746C
D1_WRAPPED = 0x746D
D1_FAST_TOG = 0x746E
RENDER_CH = 0x746F
# $7470 spare
TL_NOTE_ID = 0x7471

ENGINE_BANK_OFF = 0x10
ENGINE_START = 0xDAF0
ENGINE_END = 0xDFFD
BANK0C_START = ENGINE_START
BANK0C_END = ENGINE_END

# Modes:
#   0/1   = caller's SAVED_MPR6 (+$18 dialogue hi-half or map bank +$15/+$16)
#   2     = +$10 (Engine + Battle/Kotobuki local pools)
#   3     = +$17 (Dialogue lo-half +0x0000..+0x1FFF mapped at $C000..$DFFF)
#   4..14 = 100% permanently resident banks (+$02..+$0A, +$00, +$01)
#   15    = active map bank ($2848 + $31D8)
BANK_OFFSETS = bytes([0x00, 0x00, 0x10, 0x17, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0A, 0x00, 0x01])

FONT_SPLIT_CH = 0x48  # 'H'
FONT_LO_REL = 0x1E54  # Bank +$02 ($BE54 in MPR5): ASCII 0x20..0x47 rows 1..8 (320B, ends at $7F93 < $7FA0 BSS!)
FONT_HI_REL = 0x0000  # Bank +$0A ($A000 in MPR5): ASCII 0x48..0x7E rows 1..8 (440B) + 14B descenders (454B, pure data cave!)
DESCENDER_CHARS = b",_gjpqy"


def _build_compact_font_blobs() -> tuple[bytes, bytes]:
    lo = bytearray()
    hi = bytearray()
    for ch in range(0x20, 0x7F):
        g = FONT_8X12[(ch - 0x20) * 12 : (ch - 0x1F) * 12]
        assert g[0] == 0 and g[11] == 0, f"Unexpected top/bottom row in {chr(ch)!r}"
        if ch not in DESCENDER_CHARS:
            assert g[9] == 0 and g[10] == 0, f"Unexpected descender in {chr(ch)!r}"
        if ch < FONT_SPLIT_CH:
            lo.extend(g[1:9])
        else:
            hi.extend(g[1:9])
    for ch in DESCENDER_CHARS:
        g = FONT_8X12[(ch - 0x20) * 12 : (ch - 0x1F) * 12]
        hi.extend((g[9], g[10]))
    return bytes(lo), bytes(hi)


FONT_LO_BLOB, FONT_HI_BLOB = _build_compact_font_blobs()
FONT_HI_COUNT = 0x7F - FONT_SPLIT_CH  # 55 glyphs
FONT_DESC_VA = 0xA000 + FONT_HI_REL + FONT_HI_COUNT * 8  # $A1B8 in MPR5


def _verify_compact_font() -> None:
    rebuilt = bytearray()
    desc_off = FONT_HI_COUNT * 8
    for ch in range(0x20, 0x7F):
        rows = bytearray(12)
        if ch < FONT_SPLIT_CH:
            off = (ch - 0x20) * 8
            rows[1:9] = FONT_LO_BLOB[off : off + 8]
        else:
            off = (ch - FONT_SPLIT_CH) * 8
            rows[1:9] = FONT_HI_BLOB[off : off + 8]
        idx = DESCENDER_CHARS.find(bytes([ch]))
        if idx != -1:
            rows[9] = FONT_HI_BLOB[desc_off + 2 * idx]
            rows[10] = FONT_HI_BLOB[desc_off + 2 * idx + 1]
        rebuilt.extend(rows)
    assert bytes(rebuilt) == FONT_8X12, "Compact font reconstruction mismatch!"


_verify_compact_font()


class Asm:
    """Minimal 2-pass HuC6280 assembler."""

    def __init__(self, org: int) -> None:
        self.org = org
        self.pc = org
        self.buf = bytearray()
        self.labels: dict[str, int] = {}
        self.fixups: list[tuple[int, str, str, int]] = []

    def label(self, name: str) -> int:
        self.labels[name] = self.pc
        return self.pc

    def db(self, data: bytes | list[int]) -> None:
        self.buf.extend(data)
        self.pc += len(data)

    def _emit(self, op: int, arg: int | str | None = None, mode: str = "imp") -> None:
        self.buf.append(op)
        self.pc += 1
        if mode == "imp":
            return
        if mode in ("imm", "zp", "rel"):
            if isinstance(arg, str):
                self.fixups.append((len(self.buf), mode, arg, self.pc + 1))
                self.buf.append(0)
            else:
                self.buf.append(arg & 0xFF)
            self.pc += 1
        elif mode == "abs":
            if isinstance(arg, str):
                self.fixups.append((len(self.buf), "abs", arg, self.pc + 2))
                self.buf.extend(b"\x00\x00")
            else:
                self.buf.extend((arg & 0xFF, (arg >> 8) & 0xFF))
            self.pc += 2

    def lda_imm(self, v: int) -> None: self._emit(0xA9, v, "imm")
    def lda_zp(self, a: int) -> None: self._emit(0xA5, a, "zp")
    def lda_abs(self, a: int | str) -> None: self._emit(0xAD, a, "abs")
    def lda_absx(self, a: int | str) -> None: self._emit(0xBD, a, "abs")
    def lda_absy(self, a: int | str) -> None: self._emit(0xB9, a, "abs")
    def lda_ind_y(self, zp: int) -> None: self._emit(0xB1, zp, "zp")
    def ldx_imm(self, v: int) -> None: self._emit(0xA2, v, "imm")
    def ldx_zp(self, a: int) -> None: self._emit(0xA6, a, "zp")
    def ldy_imm(self, v: int) -> None: self._emit(0xA0, v, "imm")
    def ldy_zp(self, a: int) -> None: self._emit(0xA4, a, "zp")
    def ldy_abs(self, a: int | str) -> None: self._emit(0xAC, a, "abs")
    def sta_zp(self, a: int) -> None: self._emit(0x85, a, "zp")
    def sta_abs(self, a: int | str) -> None: self._emit(0x8D, a, "abs")
    def sta_absx(self, a: int | str) -> None: self._emit(0x9D, a, "abs")
    def stz_zp(self, a: int) -> None: self._emit(0x64, a, "zp")
    def stz_abs(self, a: int | str) -> None: self._emit(0x9C, a, "abs")
    def stz_absx(self, a: int | str) -> None: self._emit(0x9E, a, "abs")
    def cmp_imm(self, v: int) -> None: self._emit(0xC9, v, "imm")
    def cmp_zp(self, a: int) -> None: self._emit(0xC5, a, "zp")
    def cmp_absy(self, a: int | str) -> None: self._emit(0xD9, a, "abs")
    def cpx_imm(self, v: int) -> None: self._emit(0xE0, v, "imm")
    def cpy_imm(self, v: int) -> None: self._emit(0xC0, v, "imm")
    def and_imm(self, v: int) -> None: self._emit(0x29, v, "imm")
    def eor_imm(self, v: int) -> None: self._emit(0x49, v, "imm")
    def adc_imm(self, v: int) -> None: self._emit(0x69, v, "imm")
    def adc_zp(self, a: int) -> None: self._emit(0x65, a, "zp")
    def adc_abs(self, a: int | str) -> None: self._emit(0x6D, a, "abs")
    def adc_absx(self, a: int | str) -> None: self._emit(0x7D, a, "abs")
    def sbc_imm(self, v: int) -> None: self._emit(0xE9, v, "imm")
    def inc_zp(self, a: int) -> None: self._emit(0xE6, a, "zp")
    def dec_zp(self, a: int) -> None: self._emit(0xC6, a, "zp")
    def dec_a(self) -> None: self._emit(0x3A)
    def asl_a(self) -> None: self._emit(0x0A)
    def rol_zp(self, a: int) -> None: self._emit(0x26, a, "zp")
    def clc(self) -> None: self._emit(0x18)
    def sec(self) -> None: self._emit(0x38)
    def sei(self) -> None: self._emit(0x78)
    def cli(self) -> None: self._emit(0x58)
    def tax(self) -> None: self._emit(0xAA)
    def tay(self) -> None: self._emit(0xA8)
    def txa(self) -> None: self._emit(0x8A)
    def tya(self) -> None: self._emit(0x98)
    def clx(self) -> None: self._emit(0x82)
    def cly(self) -> None: self._emit(0xC2)
    def inx(self) -> None: self._emit(0xE8)
    def iny(self) -> None: self._emit(0xC8)
    def dey(self) -> None: self._emit(0x88)
    def pha(self) -> None: self._emit(0x48)
    def pla(self) -> None: self._emit(0x68)
    def phx(self) -> None: self._emit(0xDA)
    def plx(self) -> None: self._emit(0xFA)
    def tma(self, mask: int) -> None: self._emit(0x43, mask, "imm")
    def tam(self, mask: int) -> None: self._emit(0x53, mask, "imm")
    def st0(self, v: int) -> None: self._emit(0x03, v, "imm")
    def jsr(self, a: int | str) -> None: self._emit(0x20, a, "abs")
    def jmp(self, a: int | str) -> None: self._emit(0x4C, a, "abs")
    def jmp_ind_x(self, a: int | str) -> None: self._emit(0x7C, a, "abs")
    def rts(self) -> None: self._emit(0x60)
    def bra(self, lbl: str) -> None: self._emit(0x80, lbl, "rel")
    def beq(self, lbl: str) -> None: self._emit(0xF0, lbl, "rel")
    def bne(self, lbl: str) -> None: self._emit(0xD0, lbl, "rel")
    def bcc(self, lbl: str) -> None: self._emit(0x90, lbl, "rel")
    def bcs(self, lbl: str) -> None: self._emit(0xB0, lbl, "rel")
    def bpl(self, lbl: str) -> None: self._emit(0x10, lbl, "rel")

    def blk(self, op: int, src: int, dst: int, length: int) -> None:
        self._emit(op)
        self.buf.extend([
            src & 0xFF, (src >> 8) & 0xFF,
            dst & 0xFF, (dst >> 8) & 0xFF,
            length & 0xFF, (length >> 8) & 0xFF,
        ])
        self.pc += 6

    def tai(self, src: int, dst: int, length: int) -> None: self.blk(0xF3, src, dst, length)
    def tia(self, src: int, dst: int, length: int) -> None: self.blk(0xE3, src, dst, length)

    def finalize(self) -> bytes:
        for off, mode, lbl, next_pc in self.fixups:
            if lbl not in self.labels:
                raise KeyError(f"Undefined label: {lbl}")
            target = self.labels[lbl]
            if mode == "abs":
                self.buf[off] = target & 0xFF
                self.buf[off + 1] = (target >> 8) & 0xFF
            elif mode == "rel":
                disp = target - next_pc
                if not (-128 <= disp <= 127):
                    raise ValueError(f"Branch {lbl} out of range: {disp}")
                self.buf[off] = disp & 0xFF
        return bytes(self.buf)


def build_kernel_patches(dte_pairs: list[tuple[int, int]]) -> dict[str, object]:
    """Assemble kernel trampolines ($7353) and Bank +$10 engine body ($DAF0)."""
    if len(dte_pairs) > 128:
        raise ValueError(f"Too many DTE pairs: {len(dte_pairs)} > 128")

    k = Asm(FREE_START)
    k.label("BANK_OFF")
    k.db(BANK_OFFSETS)

    # Fixed address: FREE_START + len(BANK_OFFSETS)
    read_ptr_addr = k.label("read_ptr_byte")
    # Reads ($00),Y using mode in X (0/1=caller's saved_mpr6, 2..14=resident/overlay bank, 15=active map bank $2848+$31D8).
    # Always restores MPR6 back to Bank +$10 ($2843 + $10) before returning! Preserves Y, clobbers X.
    k.cpx_imm(0x02)
    k.bcs("rpb_chk_map")
    k.lda_abs(SAVED_MPR6)
    k.bra("rpb_map")
    k.label("rpb_chk_map")
    k.cpx_imm(0x0F)
    k.bne("rpb_bank")
    k.lda_abs(0x2848)
    k.clc()
    k.adc_abs(0x31D8)
    k.bra("rpb_map")
    k.label("rpb_bank")
    k.lda_abs(0x2843)
    k.clc()
    k.adc_absx("BANK_OFF")
    k.label("rpb_map")
    k.tam(0x40)
    k.lda_ind_y(0x00)
    k.tax()
    k.lda_abs(0x2843)
    k.clc()
    k.adc_imm(ENGINE_BANK_OFF)
    k.tam(0x40)
    k.txa()
    k.rts()

    # Assemble Bank +$10 ($DB00)
    b = Asm(ENGINE_START)
    b.label("DTE_TABLE")
    for b0, b1 in dte_pairs:
        b.db([b0, b1])

    # render_8x12: renders ASCII (0x20..0x7E) in A at tile ($04), half ($06 & 1).
    # Clobbers A, X, Y, $10, $11, $14, $15; increments $04 if ($06 & 1) == 1.
    b.label("render_8x12")
    b.sta_abs(RENDER_CH)
    b.tma(0x10)
    b.pha()
    b.tma(0x20)
    b.pha()  # stack: [saved_MPR4, saved_MPR5]
    b.lda_abs(0x31A8)
    b.tam(0x10)

    b.lda_abs(RENDER_CH)
    b.cmp_imm(FONT_SPLIT_CH)
    b.bcs("r8_hi")

    # 0x20..0x47 -> Bank +$02 at $BE54 (8B/glyph, rows 1..8)
    b.lda_abs(0x2843)
    b.clc()
    b.adc_imm(0x02)
    b.tam(0x20)
    b.lda_abs(RENDER_CH)
    b.sec()
    b.sbc_imm(0x20)
    b.stz_zp(0x15)
    b.asl_a()
    b.rol_zp(0x15)
    b.asl_a()
    b.rol_zp(0x15)
    b.asl_a()
    b.rol_zp(0x15)
    b.clc()
    b.adc_imm((0xA000 + FONT_LO_REL) & 0xFF)
    b.sta_zp(0x14)
    b.lda_zp(0x15)
    b.adc_imm((0xA000 + FONT_LO_REL) >> 8)
    b.sta_zp(0x15)
    b.bra("r8_vram")

    # 0x48..0x7E -> Bank +$0A at $A000 (8B/glyph, rows 1..8)
    b.label("r8_hi")
    b.lda_abs(0x2843)
    b.clc()
    b.adc_imm(0x0A)
    b.tam(0x20)
    b.lda_abs(RENDER_CH)
    b.sec()
    b.sbc_imm(FONT_SPLIT_CH)
    b.stz_zp(0x15)
    b.asl_a()
    b.rol_zp(0x15)
    b.asl_a()
    b.rol_zp(0x15)
    b.asl_a()
    b.rol_zp(0x15)
    b.clc()
    b.adc_imm((0xA000 + FONT_HI_REL) & 0xFF)
    b.sta_zp(0x14)
    b.lda_zp(0x15)
    b.adc_imm((0xA000 + FONT_HI_REL) >> 8)
    b.sta_zp(0x15)

    b.label("r8_vram")
    # VRAM word addr ($11:$10) = ($04 << 4) + $7000
    b.lda_zp(0x04)
    b.stz_zp(0x11)
    b.asl_a()
    b.rol_zp(0x11)
    b.asl_a()
    b.rol_zp(0x11)
    b.asl_a()
    b.rol_zp(0x11)
    b.asl_a()
    b.rol_zp(0x11)
    b.sta_zp(0x10)
    b.lda_zp(0x11)
    b.clc()
    b.adc_imm(0x70)
    b.sta_zp(0x11)

    b.sei()
    b.lda_zp(0x06)
    b.and_imm(0x01)
    b.bne("r8_odd")

    # Even half (left 8x12): zero $8020..$803F, copy 8 rows to $802A+2*y, apply descenders
    b.stz_abs(0x8020)
    b.stz_abs(0x8021)
    b.tai(0x8020, 0x8022, 0x001E)
    b.cly()
    b.clx()
    b.label("r8_even_loop")
    b.lda_ind_y(0x14)
    b.sta_absx(0x802A)
    b.inx()
    b.inx()
    b.iny()
    b.cpy_imm(0x08)
    b.bne("r8_even_loop")
    b.clx()
    b.jsr("apply_descender")
    b.st0(0x00)
    b.lda_zp(0x10)
    b.sta_abs(0x0002)
    b.lda_zp(0x11)
    b.sta_abs(0x0003)
    b.st0(0x02)
    b.tia(0x8020, 0x0002, 0x0020)
    b.bra("r8_done")

    # Odd half (right 8x12): read existing tile $04, zero all odd bytes, copy 8 rows to $802B+2*y, apply descenders
    b.label("r8_odd")
    b.st0(0x01)
    b.lda_zp(0x10)
    b.sta_abs(0x0002)
    b.lda_zp(0x11)
    b.sta_abs(0x0003)
    b.st0(0x02)
    b.tai(0x0002, 0x8020, 0x0020)
    b.clx()
    b.label("r8_odd_zero")
    b.stz_absx(0x8021)
    b.inx()
    b.inx()
    b.cpx_imm(0x20)
    b.bne("r8_odd_zero")
    b.cly()
    b.clx()
    b.label("r8_odd_loop")
    b.lda_ind_y(0x14)
    b.sta_absx(0x802B)
    b.inx()
    b.inx()
    b.iny()
    b.cpy_imm(0x08)
    b.bne("r8_odd_loop")
    b.ldx_imm(0x01)
    b.jsr("apply_descender")
    b.st0(0x00)
    b.lda_zp(0x10)
    b.sta_abs(0x0002)
    b.lda_zp(0x11)
    b.sta_abs(0x0003)
    b.st0(0x02)
    b.tia(0x8020, 0x0002, 0x0020)
    b.inc_zp(0x04)

    b.label("r8_done")
    b.cli()
    b.pla()
    b.tam(0x20)
    b.pla()
    b.tam(0x10)
    b.rts()

    b.label("apply_descender")
    b.lda_abs(RENDER_CH)
    b.ldy_imm(len(DESCENDER_CHARS) - 1)
    b.label("ad_loop")
    b.cmp_absy("DESC_CHARS")
    b.beq("ad_hit")
    b.dey()
    b.bpl("ad_loop")
    b.rts()
    b.label("ad_hit")
    b.lda_abs(0x2843)
    b.clc()
    b.adc_imm(0x0A)
    b.tam(0x20)
    b.tya()
    b.asl_a()
    b.tay()
    b.lda_absy(FONT_DESC_VA)
    b.sta_absx(0x803A)
    b.iny()
    b.lda_absy(FONT_DESC_VA)
    b.sta_absx(0x803C)
    b.rts()
    b.label("DESC_CHARS")
    b.db(DESCENDER_CHARS)

    b.label("read_cur_x")
    b.phx()
    b.lda_absx(ST_MODE)
    b.tax()
    b.jsr(read_ptr_addr)
    b.plx()
    b.rts()

    b.label("inc1_ptr")
    b.lda_imm(0x01)
    b.label("add_a_ptr")
    b.clc()
    b.adc_zp(0x00)
    b.sta_zp(0x00)
    b.bcc("aap_done")
    b.inc_zp(0x01)
    b.label("aap_done")
    b.rts()

    b.label("step_stream")
    b.ldy_imm(0x00)
    b.jsr("read_cur_x")
    b.ldy_zp(0x01)
    b.cpy_imm(0x30)
    b.beq("ss_done")
    b.cmp_imm(0x7D)
    b.bne("ss_chk04")
    b.jsr("inc1_ptr")
    b.bra("step_stream")
    b.label("ss_chk04")
    b.cmp_imm(0x04)
    b.bne("ss_chk05")
    b.ldy_imm(0x01)
    b.jsr("read_cur_x")
    addr_tl_store = b.pc
    b.sta_abs(TL_NOTE_ID)
    b.lda_imm(0x02)
    b.jsr("add_a_ptr")
    b.bra("step_stream")
    b.label("ss_chk05")
    b.cmp_imm(0x05)
    b.bne("ss_chk0A")
    b.ldy_imm(0x01)
    b.jsr("read_cur_x")
    b.pha()
    b.iny()
    b.jsr("read_cur_x")
    b.pha()
    b.iny()
    b.jsr("read_cur_x")
    b.pha()
    b.lda_imm(0x04)
    b.jsr("add_a_ptr")
    b.lda_absx(ST_MODE)
    b.bne("ss_05_keep_orig")
    b.lda_zp(0x00)
    b.sta_absx(ST_ORIG_LO)
    b.lda_zp(0x01)
    b.sta_absx(ST_ORIG_HI)
    b.label("ss_05_keep_orig")
    b.pla()
    b.sta_zp(0x01)
    b.pla()
    b.sta_zp(0x00)
    b.pla()
    b.sta_absx(ST_MODE)
    b.bra("step_stream")
    b.label("ss_chk0A")
    b.cmp_imm(0x0A)
    b.bne("ss_chk0B")
    b.lda_absx(ST_ORIG_LO)
    b.sta_zp(0x00)
    b.lda_absx(ST_ORIG_HI)
    b.sta_zp(0x01)
    b.stz_absx(ST_MODE)
    b.bra("step_stream")
    b.label("ss_chk0B")
    b.cmp_imm(0x0B)
    b.bne("ss_done")
    b.lda_imm(0x00)
    b.label("ss_done")
    b.rts()

    # Map A to DTE index (0..127) with Carry set, or Carry clear if not a DTE code:
    #   0xA0..0xDD -> 0..61
    #   0xEB..0xFC -> 62..79
    #   0x0E..0x1F -> 80..97
    #   0x88..0x9F -> 98..121
    #   0xE0..0xE5 -> 122..127
    b.label("map_dte_idx")
    b.cmp_imm(0xA0)
    b.bcc("mdi_chk_low")
    b.cmp_imm(0xDE)
    b.bcs("mdi_chk_hi")
    b.sec()
    b.sbc_imm(0xA0)
    b.sec()
    b.rts()
    b.label("mdi_chk_hi")
    b.cmp_imm(0xE0)
    b.bcc("mdi_no")
    b.cmp_imm(0xE6)
    b.bcs("mdi_chk_eb")
    b.sec()
    b.sbc_imm(0xE0 - 122)
    b.sec()
    b.rts()
    b.label("mdi_chk_eb")
    b.cmp_imm(0xEB)
    b.bcc("mdi_no")
    b.cmp_imm(0xFD)
    b.bcs("mdi_no")
    b.sec()
    b.sbc_imm(0xEB - 62)
    b.sec()
    b.rts()
    b.label("mdi_chk_low")
    b.cmp_imm(0x88)
    b.bcc("mdi_chk_0e")
    b.clc()
    b.adc_imm(98 - 0x88)
    b.sec()
    b.rts()
    b.label("mdi_chk_0e")
    b.cmp_imm(0x0E)
    b.bcc("mdi_no")
    b.cmp_imm(0x20)
    b.bcs("mdi_no")
    b.clc()
    b.adc_imm(80 - 0x0E)
    b.sec()
    b.rts()
    b.label("mdi_no")
    b.clc()
    b.rts()

    # d1_body: returns X = jump table index:
    #   0=>$69F5 (end of string)
    #   2=>$696C (char drawn, continue)
    #   4=>$6983 (advance row)
    #   6=>$69B0 (page wait / clear)
    #   8=>$68FD (original fallback, A preserved!)
    d1_body_addr = b.label("d1_body")
    b.lda_abs(D1_DTE2)
    b.beq("d1_step")
    b.stz_abs(D1_DTE2)
    b.bra("d1_emit_ascii")

    b.label("d1_step")
    b.ldx_imm(0x00)
    b.jsr("step_stream")
    b.cmp_imm(0x00)
    b.bne("d1_chk_wrap_sp")
    b.stz_abs(ST_MODE)
    b.stz_abs(D1_WRAPPED)
    b.stz_abs(D1_FAST_TOG)
    b.ldx_imm(0x00)  # $69F5
    b.rts()

    b.label("d1_chk_wrap_sp")
    b.ldy_abs(D1_WRAPPED)
    b.beq("d1_chk_hero")
    b.stz_abs(D1_WRAPPED)
    b.ldy_zp(0x01)
    b.cpy_imm(0x30)
    b.beq("d1_not_dte")
    b.cmp_imm(0x20)
    b.bne("d1_chk_dte")
    b.jsr("inc1_ptr")
    b.bra("d1_step")

    b.label("d1_chk_hero")
    b.ldy_zp(0x01)
    b.cpy_imm(0x30)
    b.beq("d1_not_dte")

    b.label("d1_chk_dte")
    b.pha()
    b.jsr("map_dte_idx")
    b.bcc("d1_not_dte_pop")
    b.asl_a()
    b.tax()
    b.pla()
    b.lda_absx(b.labels["DTE_TABLE"] + 1)
    b.sta_abs(D1_DTE2)
    b.lda_absx(b.labels["DTE_TABLE"])
    b.pha()
    b.jsr("inc1_ptr")
    b.pla()
    b.bra("d1_emit_ascii")

    b.label("d1_not_dte_pop")
    b.pla()
    b.label("d1_not_dte")
    b.cmp_imm(0x20)
    b.bcc("d1_fallback")
    b.cmp_imm(0x7B)
    b.bcs("d1_fallback")
    b.pha()
    b.jsr("inc1_ptr")
    b.pla()

    b.label("d1_emit_ascii")
    b.jsr("render_8x12")
    b.inc_zp(0x06)
    b.lda_abs(0x7FE8)
    b.asl_a()
    b.dec_a()
    b.cmp_zp(0x06)
    b.beq("d1_line_full")
    b.bcc("d1_line_full")
    # 2x text speed: toggle D1_FAST_TOG; on 0->1 draw second char immediately
    b.lda_abs(D1_FAST_TOG)
    b.eor_imm(0x01)
    b.sta_abs(D1_FAST_TOG)
    b.beq("d1_ret_cont")
    b.jmp("d1_body")

    b.label("d1_line_full")
    b.stz_abs(D1_FAST_TOG)
    b.lda_abs(D1_DTE2)
    b.bne("d1_wrap_row")
    b.ldx_imm(0x00)
    b.jsr("step_stream")
    b.cmp_imm(0x00)
    b.beq("d1_ret_cont")  # End of string on last char -> no empty row/page!
    b.cmp_imm(0x0D)
    b.beq("d1_eat_cr")
    b.cmp_imm(0x07)
    b.beq("d1_eat_page")
    b.label("d1_wrap_row")
    b.lda_imm(0x01)
    b.sta_abs(D1_WRAPPED)
    b.ldx_imm(0x04)  # $6983
    b.rts()
    b.label("d1_eat_cr")
    b.jsr("inc1_ptr")
    b.ldx_imm(0x04)  # $6983
    b.rts()
    b.label("d1_eat_page")
    b.jsr("inc1_ptr")
    b.ldx_imm(0x06)  # $69B0
    b.rts()
    b.label("d1_ret_cont")
    b.ldx_imm(0x02)  # $696C
    b.rts()

    b.label("d1_fallback")
    b.stz_abs(D1_WRAPPED)
    b.stz_abs(D1_FAST_TOG)
    b.ldx_imm(0x08)  # $68FD
    b.rts()

    # d2_body: returns X = jump table index (10=>$6C51, 12=>$6BBC, 14=>$6BB0), A preserved for $6BBC/$6BB0!
    d2_body_addr = b.label("d2_body")
    b.lda_abs(D2_DTE2)
    b.beq("d2_step")
    b.stz_abs(D2_DTE2)
    b.pha()
    b.lda_zp(0x00)
    b.bne("d2_dec_lo")
    b.dec_zp(0x01)
    b.label("d2_dec_lo")
    b.dec_zp(0x00)
    b.pla()
    b.ldx_imm(0x0C)  # $6BBC
    b.rts()

    b.label("d2_step")
    b.ldx_imm(0x03)
    b.jsr("step_stream")
    b.cmp_imm(0x00)
    b.bne("d2_chk_dte")
    b.stz_abs(ST_MODE + 3)
    b.ldx_imm(0x0A)  # $6C51
    b.rts()
    b.label("d2_chk_dte")
    b.ldy_zp(0x01)
    b.cpy_imm(0x30)
    b.beq("d2_back")
    b.pha()
    b.jsr("map_dte_idx")
    b.bcc("d2_not_dte")
    b.asl_a()
    b.tax()
    b.pla()
    b.lda_absx(b.labels["DTE_TABLE"] + 1)
    b.sta_abs(D2_DTE2)
    b.lda_absx(b.labels["DTE_TABLE"])
    b.ldx_imm(0x0C)  # $6BBC
    b.rts()
    b.label("d2_not_dte")
    b.pla()
    b.label("d2_back")
    b.ldx_imm(0x0E)  # $6BB0
    b.rts()

    # d3_body: returns X = jump table index (16=>$705E, 18=>$6FF9), A preserved for $6FF9!
    d3_body_addr = b.label("d3_body")
    b.lda_abs(D2_DTE2)
    b.beq("d3_step")
    b.stz_abs(D2_DTE2)
    b.label("d3_emit_ascii")
    b.jsr("render_8x12")
    b.inc_zp(0x06)
    b.jmp("d3_body")

    b.label("d3_step")
    b.ldx_imm(0x03)
    b.jsr("step_stream")
    b.cmp_imm(0x00)
    b.bne("d3_chk_cr")
    b.stz_abs(ST_MODE + 3)
    b.ldx_imm(0x10)  # $705E
    b.rts()
    b.label("d3_chk_cr")
    b.cmp_imm(0x0D)
    b.beq("d3_back")
    b.pha()
    b.jsr("map_dte_idx")
    b.bcc("d3_not_dte")
    b.asl_a()
    b.tax()
    b.pla()
    b.lda_absx(b.labels["DTE_TABLE"] + 1)
    b.sta_abs(D2_DTE2)
    b.lda_absx(b.labels["DTE_TABLE"])
    b.pha()
    b.jsr("inc1_ptr")
    b.pla()
    b.bra("d3_emit_ascii")
    b.label("d3_not_dte")
    b.pla()
    b.cmp_imm(0x20)
    b.bcc("d3_back")
    b.cmp_imm(0x7B)
    b.bcs("d3_back")
    b.pha()
    b.jsr("inc1_ptr")
    b.pla()
    b.bra("d3_emit_ascii")
    b.label("d3_back")
    b.ldx_imm(0x12)  # $6FF9
    b.rts()

    bank0c_blob = b.finalize()
    pool_start_va = BANK0C_START + len(bank0c_blob)

    # --- Pass B: Finish $7353 kernel trampolines ---
    d1_new_addr = k.label("d1_new_str_hook")
    k.stz_abs(0x7FF4)
    k.stz_abs(0x7FF5)
    k.stz_abs(ST_MODE)
    k.stz_abs(D1_DTE2)
    k.stz_abs(D1_WRAPPED)
    k.stz_abs(D1_FAST_TOG)
    k.stz_abs(TL_NOTE_ID)
    k.rts()

    d2_init_addr = k.label("d2_init_hook")
    k.db([0x64, 0x08, 0x64, 0x0E])  # STZ $08 ; STZ $0E
    k.stz_abs(ST_MODE + 3)
    k.stz_abs(D2_DTE2)
    k.rts()

    d3_init_addr = k.label("d3_init_hook")
    k.lda_zp(0x1D)
    k.sta_zp(0x04)
    k.stz_abs(ST_MODE + 3)
    k.stz_abs(D2_DTE2)
    k.rts()

    d1_entry_addr = k.label("d1_entry")
    k.ldx_imm(0x00)
    k.lda_imm(d1_body_addr & 0xFF)
    k.sta_zp(0x10)
    k.lda_imm(d1_body_addr >> 8)
    k.sta_zp(0x11)
    k.bra("trampoline")

    d2_entry_addr = k.label("d2_entry")
    k.ldx_imm(0x04)
    k.lda_imm(d2_body_addr & 0xFF)
    k.sta_zp(0x10)
    k.lda_imm(d2_body_addr >> 8)
    k.sta_zp(0x11)
    k.bra("trampoline")

    d3_entry_addr = k.label("d3_entry")
    k.ldx_imm(0x08)
    k.lda_imm(d3_body_addr & 0xFF)
    k.sta_zp(0x10)
    k.lda_imm(d3_body_addr >> 8)
    k.sta_zp(0x11)

    k.label("trampoline")
    k.tma(0x40)
    k.sta_abs(SAVED_MPR6)
    k.lda_abs(0x2843)
    k.clc()
    k.adc_imm(ENGINE_BANK_OFF)
    k.tam(0x40)
    k.lda_abs(ENGINE_START)
    k.cmp_imm(bank0c_blob[0])
    k.bne("eng_fallback")
    k.lda_abs(ENGINE_START + 1)
    k.cmp_imm(bank0c_blob[1])
    k.bne("eng_fallback")
    k.jsr("call_zp10")
    k.pha()
    k.lda_abs(SAVED_MPR6)
    k.tam(0x40)
    k.pla()
    k.jmp_ind_x("ret_table")

    k.label("eng_fallback")
    k.lda_abs(SAVED_MPR6)
    k.tam(0x40)
    k.db([0xB2, 0x00])  # LDA ($00) — original instruction at $68F6 / $6BA9 / $6FF5
    k.beq("fb_zero")
    k._emit(0xE8)       # INX
    k._emit(0xE8)       # INX
    k.label("fb_zero")
    k.jmp_ind_x("fb_table")

    k.label("call_zp10")
    k._emit(0x6C, 0x2010, "abs")  # JMP ($2010)

    k.label("ret_table")
    for target in (0x69F5, 0x696C, 0x6983, 0x69B0, 0x68FD, 0x6C51, 0x6BBC, 0x6BB0, 0x705E, 0x6FF9):
        k.db([target & 0xFF, target >> 8])

    k.label("fb_table")
    for target in (0x69F5, 0x68FD, 0x6C51, 0x6BB0, 0x705E, 0x6FF9):
        k.db([target & 0xFF, target >> 8])

    kern_blob = k.finalize()
    end_pc = FREE_START + len(kern_blob) - 1
    if end_pc >= STATE_BASE:
        raise ValueError(f"Kernel trampoline overflowed: end=${end_pc:04X} >= ${STATE_BASE:04X}")

    patches = {
        FREE_START: kern_blob,
        STATE_BASE: b"\x00" * (0x7472 - STATE_BASE),
        0x68A6: bytes([0x20, d1_new_addr & 0xFF, d1_new_addr >> 8, 0xEA, 0xEA, 0xEA]),
        0x68F6: bytes([0x4C, d1_entry_addr & 0xFF, d1_entry_addr >> 8, 0xEA, 0xEA, 0xEA, 0xEA]),
        0x6BA5: bytes([0x20, d2_init_addr & 0xFF, d2_init_addr >> 8, 0xEA]),
        0x6BA9: bytes([0x4C, d2_entry_addr & 0xFF, d2_entry_addr >> 8, 0xEA, 0xEA, 0xEA, 0xEA]),
        0x6FED: bytes([0x20, d3_init_addr & 0xFF, d3_init_addr >> 8, 0xEA]),
        0x6FF5: bytes([0x4C, d3_entry_addr & 0xFF, d3_entry_addr >> 8, 0xEA]),
        0x7472: bytes([0x00, 0x00, 0x01, 0x03, 0x04]),  # 2x speed pacing table
    }
    return {
        "kernel_patches": patches,
        "bank0c_blob": bank0c_blob,
        "pool_start_va": pool_start_va,
        "kern_bytes": len(kern_blob),
        "kern_end_va": FREE_START + len(kern_blob),
        "kern_free_left": STATE_BASE - (FREE_START + len(kern_blob)),
        "bank0c_free_left": BANK0C_END - pool_start_va + 1,
        "addr_tl_store": addr_tl_store,
        "addr_d1_new": d1_new_addr,
        "addr_d1_entry": d1_entry_addr,
        "addr_d2_entry": d2_entry_addr,
        "addr_d3_entry": d3_entry_addr,
        "addr_tl_note_id": TL_NOTE_ID,
    }


if __name__ == "__main__":
    res = build_kernel_patches([(0x20, 0x20)] * 128)
    print(
        f"128-DTE + 8x12 font: kern_bytes={res['kern_bytes']}B (free_left={res['kern_free_left']}B), "
        f"bank10_code+dte={res['pool_start_va']-BANK0C_START}B (pool_free={res['bank0c_free_left']}B), "
        f"pool_start=${res['pool_start_va']:04X}, tl_store=${res['addr_tl_store']:04X}, d1_new=${res['addr_d1_new']:04X}"
    )
