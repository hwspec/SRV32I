# Copyright (c) 2026, UChicago Argonne, LLC.
# License: See LICENSE in the project top-level directory.
#
# hazard_fix.py -- workaround for a confirmed SRV32I pipeline bug: when the
# instruction immediately after a `lw` reads (or would clobber) the loaded
# register, the core's load-use stall fails to squash the instruction that
# was already speculatively fetched one cycle ahead. That instruction
# executes early (one cycle before it should, using data not computed on
# time), and -- because the pipeline's PC bookkeeping doesn't walk back
# either -- gets *re-executed* a second time right after. Net effect: the
# instruction right after a stalling load-use pair runs twice (once bogus,
# once for real), silently corrupting any register it touches or any store
# it performs. Root-caused via read-only inspection of SRV32I.scala; see
# pcExReg/bubbleReg in the "Pipeline advance" block, which has a squash path
# (bubbleReg) for a taken branch/jump but no equivalent for a load-use
# stall.
#
# Workaround: insert a NOP after every `lw`. The stall only ever fires when
# the very next dynamic instruction depends on the load (loadPendReg is only
# live for one cycle), so an interposed NOP -- which touches no register --
# guarantees the hazard the RTL mishandles can never be triggered. Since
# this shifts instruction addresses, every branch/jump immediate has to be
# recomputed to still hit its original target.

import struct

LOAD_OPCODE = 0b0000011
BRANCH_OPCODE = 0b1100011
JAL_OPCODE = 0b1101111
NOP = 0x00000013  # addi x0, x0, 0


def _sign_extend(value, bits):
    sign_bit = 1 << (bits - 1)
    return (value ^ sign_bit) - sign_bit


def _decode_b_imm(w):
    imm12 = (w >> 31) & 0x1
    imm11 = (w >> 7) & 0x1
    imm10_5 = (w >> 25) & 0x3F
    imm4_1 = (w >> 8) & 0xF
    imm = (imm12 << 12) | (imm11 << 11) | (imm10_5 << 5) | (imm4_1 << 1)
    return _sign_extend(imm, 13)


def _encode_b_imm(w, imm):
    assert imm % 2 == 0, f"branch target not 2-byte aligned: {imm}"
    assert -4096 <= imm < 4096, f"branch offset {imm} out of B-type range"
    u = imm & 0x1FFF
    imm12 = (u >> 12) & 0x1
    imm11 = (u >> 11) & 0x1
    imm10_5 = (u >> 5) & 0x3F
    imm4_1 = (u >> 1) & 0xF
    clear_mask = (1 << 31) | (1 << 7) | (0x3F << 25) | (0xF << 8)
    w = w & (~clear_mask & 0xFFFFFFFF)
    w |= (imm12 << 31) | (imm11 << 7) | (imm10_5 << 25) | (imm4_1 << 8)
    return w & 0xFFFFFFFF


def _decode_j_imm(w):
    imm20 = (w >> 31) & 0x1
    imm19_12 = (w >> 12) & 0xFF
    imm11 = (w >> 20) & 0x1
    imm10_1 = (w >> 21) & 0x3FF
    imm = (imm20 << 20) | (imm19_12 << 12) | (imm11 << 11) | (imm10_1 << 1)
    return _sign_extend(imm, 21)


def _encode_j_imm(w, imm):
    assert imm % 2 == 0, f"jal target not 2-byte aligned: {imm}"
    assert -(1 << 20) <= imm < (1 << 20), f"jal offset {imm} out of J-type range"
    u = imm & 0x1FFFFF
    imm20 = (u >> 20) & 0x1
    imm19_12 = (u >> 12) & 0xFF
    imm11 = (u >> 11) & 0x1
    imm10_1 = (u >> 1) & 0x3FF
    w = w & 0x00000FFF  # keep rd[11:7] + opcode[6:0], clear the rest
    w |= (imm20 << 31) | (imm19_12 << 12) | (imm11 << 20) | (imm10_1 << 21)
    return w & 0xFFFFFFFF


def insert_nops_after_loads(words):
    """Insert a NOP after every `lw` in a flat list of 32-bit instruction
    words (word[i] == instruction at PC = i*4), then fix up every branch
    and jal immediate so it still lands on its original logical target.
    Returns a new list of words (same semantics, different/larger size)."""
    n = len(words)

    # old word-index -> new word-index, plus one past-the-end sentinel so a
    # branch/jal that targets exactly the end of the program still resolves.
    old_to_new = [0] * (n + 1)
    new_words = []
    origin = []  # origin[new_idx] = old_idx, or None for an inserted NOP
    for i, w in enumerate(words):
        old_to_new[i] = len(new_words)
        new_words.append(w)
        origin.append(i)
        if (w & 0x7F) == LOAD_OPCODE:
            new_words.append(NOP)
            origin.append(None)
    old_to_new[n] = len(new_words)

    for new_idx, old_idx in enumerate(origin):
        if old_idx is None:
            continue
        w = words[old_idx]
        opcode = w & 0x7F
        if opcode == BRANCH_OPCODE:
            old_imm = _decode_b_imm(w)
            target_old_word = (old_idx * 4 + old_imm) // 4
            target_new_word = old_to_new[target_old_word]
            new_imm = (target_new_word - new_idx) * 4
            new_words[new_idx] = _encode_b_imm(w, new_imm)
        elif opcode == JAL_OPCODE:
            old_imm = _decode_j_imm(w)
            target_old_word = (old_idx * 4 + old_imm) // 4
            target_new_word = old_to_new[target_old_word]
            new_imm = (target_new_word - new_idx) * 4
            new_words[new_idx] = _encode_j_imm(w, new_imm)

    return new_words


if __name__ == "__main__":
    import sys

    from rv32i_compile import compile_prog

    words = compile_prog(sys.argv[1])
    fixed = insert_nops_after_loads(words)
    print(f"# {len(words)} -> {len(fixed)} words")
    for i, w in enumerate(fixed):
        print(f"    {w:#010x},   # [{i:3d}] pc={i * 4:#06x}")
