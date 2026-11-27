# RV32 cross compiler setup

Tests that aren't pre-assembled hex images — `sum_c`, `sieve_c`,
`embeddedasm`, `loop_asm` — compile C/RISC-V assembly on the fly via
`gwtests/rv32i_compile.py`, which needs an RV32I-capable cross `gcc` on
`PATH`. No target libc is required: sources are compiled with `-nostdlib
-nostartfiles -ffreestanding -fno-pie -no-pie`, and for C sources a minimal
crt0 stub supplies `_start` (call `main`, then `ecall`). This means even a
glibc/Linux-targeted cross compiler works fine, since glibc itself is never
linked in.

## Check if you already have one

`rv32i_compile.py`'s `find_riscv_gcc()` looks for these names on `PATH`, in
order, and uses the first one it finds:

```
riscv64-unknown-elf-gcc
riscv32-unknown-elf-gcc
riscv-none-elf-gcc
riscv64-elf-gcc
riscv32-linux-gnu-gcc
riscv64-linux-gnu-gcc
```

```
for c in riscv64-unknown-elf-gcc riscv32-unknown-elf-gcc riscv-none-elf-gcc \
         riscv64-elf-gcc riscv32-linux-gnu-gcc riscv64-linux-gnu-gcc; do
  command -v "$c"
done
```

If one of these prints a path, skip to [Verify](#verify).

## Option 1 (recommended): your distro's package manager

### Ubuntu/Debian

```
sudo apt install gcc-riscv64-unknown-elf
```

This is the bare-metal newlib toolchain; the binary is
`riscv64-unknown-elf-gcc`. It still produces correct RV32I code because
`rv32i_compile.py` always passes `-march=rv32i -mabi=ilp32` explicitly — the
compiler's default target triple doesn't matter.

### Fedora

Fedora doesn't package a bare-metal (`*-unknown-elf`) RISC-V toolchain; use
the glibc-hosted cross compiler instead — it's freestanding-compatible for
the reason above:

```
sudo dnf install gcc-riscv32-linux-gnu
```

(`gcc-riscv64-linux-gnu` also works.) The binary is `riscv32-linux-gnu-gcc`
— this is the compiler [README.md](../README.md) lists as tested
(15.2.1).

## Option 2 (easier, same steps on either distro): xPack prebuilt

If you'd rather not track down distro-specific package names, the
[xPack RISC-V Embedded GCC](https://xpack.github.io/dev-tools/riscv-none-elf-gcc/)
prebuilt binaries install identically on Ubuntu and Fedora and don't need
`sudo`:

```
npm install --global xpm
xpm install --global @xpack-dev-tools/riscv-none-elf-gcc@latest
```

(Needs Node.js/npm: `sudo apt install nodejs npm` on Ubuntu, `sudo dnf
install nodejs` on Fedora.) `xpm` prints the install path when done, e.g.
`~/.local/xPacks/@xpack-dev-tools/riscv-none-elf-gcc/<version>/.content/bin`
— add that directory to `PATH`. The resulting binary, `riscv-none-elf-gcc`,
is already in `rv32i_compile.py`'s candidate list above.

## Verify

```
cd gwtests
python3 rv32i_compile.py sum.c
```

should print a `program = [ ... ]` machine-code word list with no errors.
Then run the actual test:

```
make -f Makefile.gw sum_c
```

## Overriding auto-detection

If more than one cross compiler is on `PATH`, or the wrong one gets picked,
pass `--cc` explicitly:

```
python3 rv32i_compile.py sum.c --cc riscv64-unknown-elf-gcc
```
