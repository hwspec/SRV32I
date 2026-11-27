import cocotb

from srv32i_bridge import SRV32I_Bridge
from rv32i_compile import compile_prog

EXPECTED = 125

RESULT_ADDR = 800


@cocotb.test()
async def tb_sieve_c(cocotb_dut):
    dut = SRV32I_Bridge(cocotb_dut)
    await dut.setup()
    await dut.softReset()

    program = compile_prog("sieve.c")

    await dut.run(program, entry=0, timeout=20_000_000)

    result = await dut.readData(RESULT_ADDR * 4)
    assert result == EXPECTED, f"expected {EXPECTED}, got {result}"

    cycles = await dut.readCycles()
    dut.log.info(f"cycles = {cycles}")

    dut.log.info("Verified!")
