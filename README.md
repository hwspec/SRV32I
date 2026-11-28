# SRV32I

SRV32I is a small RISC-V RV32I core in Chisel, used as a **reference example for the
GarageWorks FPGA test framework**.

This core is not built for performance. Wrapped behind AXI, it can be used as a
lightweight **test scheduler inside an AXI dispatcher**: something that can
run a short program, signal completion, and be polled/reset over the same
AXI register map everything else in the dispatcher already speaks.

See [docs/core.md](docs/core.md) for the core's ISA coverage, pipeline design, and
known limitations. See [docs/testresults.md](docs/testresults.md) for
cocotb-vs-FPGA benchmark results, and [docs/bugs.md](docs/bugs.md) for
RTL bugs found and fixed during testing. See [docs/todo.md](docs/todo.md)
for the open-items list.

## Requirements

- A recent Linux distribution (tested with Ubuntu 24, Fedora 42, and Rocky Linux 9.7)
- Verilator (tested with 5.044)
- GCC (tested with 11.1.0 and 15.2.1)
- Java (tested with OpenJDK 17.0.7 and 21.0.11)
- sbt (tested with 1.9.2 and 2.0.8)
- Python 3 with `pip`
- [GarageWorks](https://github.com/hwspec/garageworks) (`gwscript`, cocotb/AVED
  bridges), installed from its PyPI dev release:
  ```
  pip install garageworks==0.2.0.dev1792970358
  ```
  (see [PyPI](https://pypi.org/project/garageworks/#history) for the latest
  dev version)

- [optional] Vivado 2025.1 to compile FPGA firmware and program
- [optional] RV32 cross compiler (tested with riscv32-linux-gnu-gcc 15.2.1) to run
  non-hex tests such as sum_c, loop_asm, sieve_c; see
  [docs/c-compiler.md](docs/c-compiler.md) for install options

The Chisel library (`io.github.hwspec::garageworks`, see [build.sbt](build.sbt))
is resolved from Sonatype Central's Maven snapshot repository, so no local
build of GarageWorks is needed on the Scala side either.

## Build and run tests on Verilator

The command below prepares the environment, builds the designs, and run the default test (gwtests/tb_loop_hex.py).
```
gwscript
```

To run other tests
```
cd gwtests
make -f Makefile.gw rlwimi
```
Note: to run loop_asm, sum_c, an RV32 cross compiler is needed.


## FPGA tests

- Supported FPGA platform: AMD Alveo V80 FPGA with AVED

If you want to run FPGA tests on the V80 AVED stack, set up the environment
to build the V80 AVED stack first:

```
export XILINXD_LICENSE_FILE=...
source $INSTDIR/2025.1/Vitis/settings64.sh
export PATH="$INSTDIR/2025.1/gnu/armr5/lin/gcc-arm-none-eabi/bin:$PATH"
```

Then,
```
gwscript --fpga
```
(use `gwscript --enable-fpga` to make FPGA stages run by default, without
needing `--fpga` each time)


## gwscript options

```
gwscript --status        # stage states, incl. computed "stale (reason)"
gwscript --dry-run       # what would run and why; runs nothing
gwscript --resume [STAGE]
gwscript --clean | --clean-all
```

- A successful stage becomes **stale** when an upstream stage re-runs or its
  inputs change (sources, tests, relevant `.gwconfig` keys, AVED-gw commit);
  `--resume` re-runs stale stages.
- Ctrl-C / SIGTERM / tmux kill marks a stage **interrupted**; it is re-run on resume.
- One gwscript per project at a time (`.gwlock`); `programhw`/`testhw` also take a
  per-board lock in `/tmp`, shared across users.
- Each stage result in `.gwstage-results.json` records provenance (host, tool
  versions, git commit/dirty, config).
- tmux stage logs are rotated in `.gwlogs`; keep count via `log_keep=` (default 5).

## gwscript as an MCP server

The same script runs as an MCP server, so Claude Code (or any MCP client) can
drive the workflow. Tools call the command line underneath, so state, locks and
logs are shared with local runs.

```
pip install mcp
claude mcp add gwscript -- gwscript -C /path/to/SRV32I --mcp
```

Tools: `status`, `dry_run`, `next_stage`, `results`, `log`, `run`, `job`, `jobs`,
`cancel`, `clean`, `sudoers`. `run` starts a background job and returns at once
(builds take hours); poll `job`/`status`/`log`. Jobs live in `.gwjobs/` and
survive server restarts. `cancel` marks the stage interrupted (and kills a tmux build).

Non-interactive runs (MCP, tmux) cannot prompt for a password, so `programhw`
needs passwordless sudo for `ami_tool` and the PCIe rescan:

```
gwscript --sudoers          # prints the line to add
sudo visudo -f /etc/sudoers.d/gwscript
```

## Why this is a GarageWorks example

GarageWorks testbenches never poke DUT signals directly; every command
goes over AXI. That constraint is what makes a testbench portable: the
same cocotb test, run against `AxiSRV32I.scala`'s register map, works
whether the "AXI slave" underneath is a Verilator/cocotb simulation or
an actual AXI4-Lite endpoint on the V80. `conv_cocotb_to_fpga` tool
handles the sim to FPGA rebasing, so `make <test>` and `make hw_<test>`
in `gwtests/Makefile.gw` drive the exact same `tb_*.py` sources; one
GarageWorks-style test source, two run targets.

## GarageWorks status

- `gwscript` now comes from the `garageworks` PyPI package (see Requirements
  above); this repo no longer vendors its own copy or a `garageworks` git
  submodule.

## Repo layout

```
.gwconfig                    # chiseltop, testdir, tests for gwscript
src/main/scala/srv32i/
  SRV32I.scala          # core: Decoder, ALU, BranchUnit, RegFile, CustomOp
  AxiSRV32I.scala        # AXI4-Lite wrapper (register map, imem/dmem backing)
src/test/scala/src32i/
  SRV32ISpec.scala       # Scala-level ChiselSim spec (unit-level, not GarageWorks/cocotb)
gwtests/
  tb_loop_hex.py           # loop test (default target, from a hex memory image)
  tb_loop_asm.py           # loop test, assembled from source (needs RV32 cross compiler)
  tb_rlwimi.py             # custom rlwimi extension test
  tb_rlwimieq.py           # rlwimi-equivalent sequence of plain RV32I instructions
  tb_sum_c.py              # C program test (needs RV32 cross compiler)
  tb_sieve_c.py            # Sieve of Eratosthenes C program test (needs RV32 cross compiler)
  tb_embeddedasm.py        # embedded-assembly test (needs RV32 cross compiler)
  tb_base.py               # shared base class for the tb_*.py testbenches
  srv32i_bridge.py         # SRV32I-specific COCOTB_Bridge subclass
  target_bridge.py         # sim/FPGA target selection helper
  rv32i_sim.py             # standalone, non-pipelined RV32I ISA simulator (golden-model oracle)
  rv32i_compile.py         # asm/C -> machine-code word list, used by the C/asm tb_*.py tests
  srv32i.mk                # repo-specific settings included by Makefile.gw
  Makefile.gw              # make <test> (sim), make hw_<test> (V80), make list
```




