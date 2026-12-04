# TODO

Project goal: SRV32I is not meant to grow into a complete/competitive
RISC-V core. It's a demonstration vehicle for *agentic* RISC-V core
improvement — an agent making nontrivial microarchitectural changes and
proving them with testing — orchestrated through GarageWorks (`gws`/MCP).
Every item below should stay minimalist and testing-driven: smallest
change that demonstrates the capability, with its own test coverage
added alongside it, not a from-scratch "real" implementation of the
feature.

- Define a thorough-but-minimal testbench before touching the core further.
  Current coverage is a handful of hand-written directed cocotb tests
  (`loop_hex`, `loop_asm`, `rlwimieq`, `rlwimi`, `sum_c`, `sieve_c`); the
  two RTL bugs in [bugs.md](bugs.md) were only found by manually hand-
  crafting repro sequences. Instead of adopting a full external compliance
  suite (riscv-tests/riscof), extend the existing from-scratch pieces:
  - One randomized program generator + the existing `rv32i_sim.py` golden
    model as oracle, run per-instruction/basic-block, covering every
    opcode/funct3/funct7 combo plus the hazards that actually bit us
    (load-use stall, back-to-back dependent ALU ops, branch/jump squash).
  - A small set of directed corner-case vectors on top: immediate
    sign-extension boundaries, shift amounts 0/31, add/sub wraparound,
    sub-word load/store at all four byte offsets, misaligned branch
    targets.
  - Keep it to one generator + one oracle + one cocotb testbench — no new
    frameworks/dependencies — so it stays cheap to run and maintain.
  - This harness is the gate for every item below: extend it alongside
    each core change (new hazards, new functional units, new memory
    timing) rather than bolting testing on after the fact.

Core-improvement demonstrations (each: minimal slice + tests extending
the harness above, not a full-blown implementation):

- Deeper pipeline (split the current 2-stage IF/EX into more stages,
  e.g. separate decode/memory/writeback) — the real payoff here is
  re-deriving hazard detection/forwarding correctly and catching
  regressions against the two known hazard classes (load-use, branch
  squash) plus any new ones a deeper pipeline introduces.
- Minimal floating-point unit (a small F-extension subset, not the
  full spec) with its own golden-model oracle extension (soft-float
  reference) for cross-checking.
- Simple cache (e.g. a tiny direct-mapped I-cache or D-cache in front
  of imem/dmem) with tests targeting coherence/timing edge cases
  (miss-then-hit, write-through vs. the existing single-cycle memory
  model's semantics).
- Minimal TLB + virtual memory (Sv32-style page-table walk, small
  fully-associative or direct-mapped TLB). This needs privileged-mode
  CSR/trap infrastructure (`satp`, page-fault exceptions) the core
  doesn't have yet, so it's sequenced *after* a minimal CSR/trap
  implementation lands — not a standalone drop-in. Extend the golden
  model (`rv32i_sim.py`) with a page-table-walking oracle to cross-check
  translation/fault behavior, same pattern as the existing bug hunts.
- Linux-boot capability — the capstone demo, not a general-purpose SoC:
  enough to reach an OpenSBI + minimal Linux (e.g. buildroot) shell
  prompt once. Requires, as separate minimal-slice steps each with its
  own test-harness extension: M/S/U privileged modes, trap/exception
  handling (`mtvec`/`mcause`/`mepc`/...), the Sv32 TLB above, a timer
  (CLINT) and interrupt controller (PLIC) interrupt path, and a UART
  for console I/O. Land these one at a time; don't attempt it as one
  monolithic change.
- RV64I support — optional/stretch, lower priority than the above;
  only worth doing if the testbench above is parametrized by
  XLEN/register width so it retargets rather than being rewritten.
