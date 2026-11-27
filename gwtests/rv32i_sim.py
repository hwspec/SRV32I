# Minimal RV32I *functional* (non-pipelined, bug-free-by-construction)
# instruction-set simulator. Used purely as an independent oracle: run a
# compiled program through this and compare against real hardware/RTL to
# tell "my C/transform logic is wrong" apart from "the RTL mishandled this".
# Not a cycle-accurate model -- just correct ISA semantics.

def _s32(x):
    x &= 0xFFFFFFFF
    return x - (1 << 32) if x & 0x80000000 else x


def _u32(x):
    return x & 0xFFFFFFFF


def run(words, mem_size=1024, max_steps=2_000_000, trace=False):
    """words: flat list of 32-bit instruction words, word[i] at byte addr i*4.
    Returns (regs, mem) where mem is a bytearray of size mem_size, after the
    program executes an `ecall`. Raises on illegal/unknown instructions or
    exceeding max_steps (infinite loop).

    mem_size defaults to 1024 to match this core's real dmem (dmem_256x32 ==
    256 words == 1024 bytes); addresses wrap modulo mem_size, same as real
    hardware -- crt0 never initializes sp, so s0-relative locals land at
    small negative addresses that wrap to the top of this window."""
    imem = words
    mem = bytearray(mem_size)
    regs = [0] * 32
    pc = 0
    steps = 0

    def ld(addr, nbytes, signed):
        addr %= mem_size
        v = int.from_bytes((mem * 2)[addr:addr + nbytes], "little", signed=signed)
        return v & 0xFFFFFFFF

    def st(addr, nbytes, val):
        addr %= mem_size
        data = (val & ((1 << (8 * nbytes)) - 1)).to_bytes(nbytes, "little")
        for i, b in enumerate(data):
            mem[(addr + i) % mem_size] = b

    while True:
        steps += 1
        if steps > max_steps:
            raise RuntimeError(f"max_steps exceeded, pc={pc:#x}")
        idx = pc // 4
        w = imem[idx]
        if trace:
            print(f"{steps:6d} pc={pc:#06x} w={w:#010x} regs={[hex(x) for x in regs]}")
        opcode = w & 0x7F
        rd = (w >> 7) & 0x1F
        funct3 = (w >> 12) & 0x7
        rs1 = (w >> 15) & 0x1F
        rs2 = (w >> 20) & 0x1F
        funct7 = (w >> 25) & 0x7F
        imm_i = _s32(w) >> 20
        imm_s = _s32((w & 0xFE000000) | ((w >> 7 & 0x1F) << 20)) >> 20
        imm_b = _s32(
            ((w >> 31 & 0x1) << 12) | ((w >> 7 & 0x1) << 11) |
            ((w >> 25 & 0x3F) << 5) | ((w >> 8 & 0xF) << 1)
        ) if False else None
        # simpler/clear B-imm decode:
        imm_b = (((w >> 31) & 0x1) << 12) | (((w >> 7) & 0x1) << 11) | \
                (((w >> 25) & 0x3F) << 5) | (((w >> 8) & 0xF) << 1)
        if imm_b & 0x1000:
            imm_b -= 1 << 13
        imm_u = w & 0xFFFFF000
        imm_j = (((w >> 31) & 0x1) << 20) | (((w >> 12) & 0xFF) << 12) | \
                (((w >> 20) & 0x1) << 11) | (((w >> 21) & 0x3FF) << 1)
        if imm_j & 0x100000:
            imm_j -= 1 << 21

        next_pc = pc + 4
        r1 = regs[rs1]
        r2 = regs[rs2]

        if opcode == 0x37:  # LUI
            regs[rd] = _u32(imm_u)
        elif opcode == 0x17:  # AUIPC
            regs[rd] = _u32(pc + imm_u)
        elif opcode == 0x6F:  # JAL
            regs[rd] = _u32(pc + 4)
            next_pc = _u32(pc + imm_j)
        elif opcode == 0x67:  # JALR
            t = _u32(pc + 4)
            next_pc = _u32((r1 + imm_i) & ~1)
            regs[rd] = t
        elif opcode == 0x63:  # BRANCH
            taken = {
                0: lambda: _s32(r1) == _s32(r2),
                1: lambda: _s32(r1) != _s32(r2),
                4: lambda: _s32(r1) < _s32(r2),
                5: lambda: _s32(r1) >= _s32(r2),
                6: lambda: r1 < r2,
                7: lambda: r1 >= r2,
            }[funct3]()
            if taken:
                next_pc = _u32(pc + imm_b)
        elif opcode == 0x03:  # LOAD
            addr = _u32(r1 + imm_i)
            if funct3 == 0:
                v = ld(addr, 1, True)
            elif funct3 == 1:
                v = ld(addr, 2, True)
            elif funct3 == 2:
                v = ld(addr, 4, False)
            elif funct3 == 4:
                v = ld(addr, 1, False)
            elif funct3 == 5:
                v = ld(addr, 2, False)
            else:
                raise ValueError(f"bad load funct3={funct3} pc={pc:#x}")
            regs[rd] = _u32(v)
        elif opcode == 0x23:  # STORE
            addr = _u32(r1 + imm_s)
            if funct3 == 0:
                st(addr, 1, r2)
            elif funct3 == 1:
                st(addr, 2, r2)
            elif funct3 == 2:
                st(addr, 4, r2)
            else:
                raise ValueError(f"bad store funct3={funct3} pc={pc:#x}")
        elif opcode == 0x13:  # OP-IMM
            shamt = imm_i & 0x1F
            if funct3 == 0:
                regs[rd] = _u32(r1 + imm_i)
            elif funct3 == 2:
                regs[rd] = 1 if _s32(r1) < imm_i else 0
            elif funct3 == 3:
                regs[rd] = 1 if r1 < _u32(imm_i) else 0
            elif funct3 == 4:
                regs[rd] = _u32(r1 ^ _u32(imm_i))
            elif funct3 == 6:
                regs[rd] = _u32(r1 | _u32(imm_i))
            elif funct3 == 7:
                regs[rd] = _u32(r1 & _u32(imm_i))
            elif funct3 == 1:
                regs[rd] = _u32(r1 << shamt)
            elif funct3 == 5:
                if (w >> 30) & 1:
                    regs[rd] = _u32(_s32(r1) >> shamt)
                else:
                    regs[rd] = _u32(r1 >> shamt)
            else:
                raise ValueError(f"bad op-imm funct3={funct3} pc={pc:#x}")
        elif opcode == 0x33:  # OP
            if funct3 == 0:
                regs[rd] = _u32(r1 - r2) if funct7 == 0x20 else _u32(r1 + r2)
            elif funct3 == 1:
                regs[rd] = _u32(r1 << (r2 & 0x1F))
            elif funct3 == 2:
                regs[rd] = 1 if _s32(r1) < _s32(r2) else 0
            elif funct3 == 3:
                regs[rd] = 1 if r1 < r2 else 0
            elif funct3 == 4:
                regs[rd] = _u32(r1 ^ r2)
            elif funct3 == 5:
                shamt = r2 & 0x1F
                regs[rd] = _u32(_s32(r1) >> shamt) if funct7 == 0x20 else _u32(r1 >> shamt)
            elif funct3 == 6:
                regs[rd] = _u32(r1 | r2)
            elif funct3 == 7:
                regs[rd] = _u32(r1 & r2)
            else:
                raise ValueError(f"bad op funct3={funct3} pc={pc:#x}")
        elif opcode == 0x0F:  # FENCE -- no-op
            pass
        elif opcode == 0x73:  # ECALL/EBREAK
            regs[0] = 0
            return regs, mem
        else:
            raise ValueError(f"unknown opcode {opcode:#04x} at pc={pc:#x} w={w:#010x}")

        regs[0] = 0
        pc = next_pc
