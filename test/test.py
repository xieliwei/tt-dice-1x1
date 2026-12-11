# SPDX-FileCopyrightText: © 2026 xieliwei
# SPDX-License-Identifier: Apache-2.0

"""cocotb tests for tt_um_dice."""

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles

# Active-high segment patterns {dp, g, f, e, d, c, b, a} with dp forced 0 for idle faces.
SEG = {
    0: 0b00000000,  # blank
    1: 0b00000110,
    2: 0b01011011,
    3: 0b01001111,
    4: 0b01100110,
    5: 0b01101101,
    6: 0b01111101,
}


def face_from_uo(uo: int) -> int:
    """Map 7-seg bits (ignoring DP) to face 0..6, or -1 if unknown."""
    segs = uo & 0x7F
    for face, pattern in SEG.items():
        if segs == (pattern & 0x7F):
            return face
    return -1


async def reset_dut(dut, hold_cycles: int = 10):
    dut.ena.value = 1
    dut.ui_in.value = 0x01  # button released (active-low)
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, hold_cycles)
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 2)


async def set_button(dut, pressed: bool):
    """Drive ui[0]: pressed => 0, released => 1."""
    val = int(dut.ui_in.value)
    if pressed:
        dut.ui_in.value = val & ~0x01
    else:
        dut.ui_in.value = val | 0x01


@cocotb.test()
async def test_reset_defined(dut):
    """After async reset, outputs and idle state are defined (blank, no X)."""
    clock = Clock(dut.clk, 100, unit="ns")  # 10 MHz
    cocotb.start_soon(clock.start())

    await reset_dut(dut)

    uo = int(dut.uo_out.value)
    assert dut.uo_out.value.is_resolvable, "uo_out has X/Z after reset"
    assert dut.uio_out.value.is_resolvable, "uio_out has X/Z after reset"
    assert dut.uio_oe.value.is_resolvable, "uio_oe has X/Z after reset"
    assert int(dut.uio_oe.value) == 0
    assert int(dut.uio_out.value) == 0
    assert face_from_uo(uo) == 0, f"expected blank after reset, got uo={uo:08b}"
    assert (uo & 0x80) == 0, "DP should be off after reset"


@cocotb.test()
async def test_roll_range(dut):
    """Press/release yields a frozen face in 1..6; DP off when idle."""
    clock = Clock(dut.clk, 100, unit="ns")
    cocotb.start_soon(clock.start())

    await reset_dut(dut)

    faces = []
    for i in range(12):
        # Hold pressed for a varying number of cycles (entropy + animation).
        await set_button(dut, pressed=True)
        await ClockCycles(dut.clk, 8 + (i * 3) % 17)
        # While pressed, DP should be on and face in 1..6.
        uo_roll = int(dut.uo_out.value)
        assert (uo_roll & 0x80) != 0, "DP should be on while rolling"
        face_roll = face_from_uo(uo_roll)
        assert 1 <= face_roll <= 6, f"bad animation face {face_roll}"

        await set_button(dut, pressed=False)
        # Allow sync + optional settle rejection cycles.
        await ClockCycles(dut.clk, 20)

        uo = int(dut.uo_out.value)
        assert dut.uo_out.value.is_resolvable
        assert (uo & 0x80) == 0, "DP should be off after release"
        face = face_from_uo(uo)
        assert 1 <= face <= 6, f"roll out of range: face={face} uo={uo:08b}"
        faces.append(face)
        dut._log.info(f"roll {i}: {face}")

    assert len(set(faces)) >= 2, f"expected some variety across rolls, got {faces}"


@cocotb.test()
async def test_idle_holds_last_roll(dut):
    """Idle shows the last roll until the next press."""
    clock = Clock(dut.clk, 100, unit="ns")
    cocotb.start_soon(clock.start())

    await reset_dut(dut)

    await set_button(dut, pressed=True)
    await ClockCycles(dut.clk, 15)
    await set_button(dut, pressed=False)
    await ClockCycles(dut.clk, 20)

    face = face_from_uo(int(dut.uo_out.value))
    assert 1 <= face <= 6

    await ClockCycles(dut.clk, 50)
    assert face_from_uo(int(dut.uo_out.value)) == face


@cocotb.test()
async def test_reset_during_roll(dut):
    """Reset mid-roll returns to blank idle with defined outputs."""
    clock = Clock(dut.clk, 100, unit="ns")
    cocotb.start_soon(clock.start())

    await reset_dut(dut)
    await set_button(dut, pressed=True)
    await ClockCycles(dut.clk, 10)

    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 5)
    dut.rst_n.value = 1
    await set_button(dut, pressed=False)
    await ClockCycles(dut.clk, 5)

    uo = int(dut.uo_out.value)
    assert dut.uo_out.value.is_resolvable
    assert face_from_uo(uo) == 0
    assert (uo & 0x80) == 0


# Clocks one face is shown. src/project.v ANIM_DIV is this minus 1 (compare is >=).
ANIM_CLOCKS = 1_000_000


@cocotb.test()
async def test_animation_is_readable(dut):
    """While held, the face steps 1..6 once per 1_000_000 clocks and DP stays on.

    At 10 MHz that is 10 Hz. A 65536-clock step is 152 Hz and reads as an 8.
    """
    clock = Clock(dut.clk, 100, unit="ns")
    cocotb.start_soon(clock.start())

    await reset_dut(dut)
    await set_button(dut, pressed=True)
    # Button sync is two flops, then the press edge. Stop on the first rolling 1.
    started = False
    for _ in range(8):
        await ClockCycles(dut.clk, 1)
        uo = int(dut.uo_out.value)
        if (uo & 0x80) and face_from_uo(uo) == 1:
            started = True
            break
    assert started, "roll did not start"

    sequence = (1, 2, 3, 4, 5, 6, 1)
    for face, nxt in zip(sequence, sequence[1:]):
        uo = int(dut.uo_out.value)
        assert (uo & 0x80) != 0, "DP should be on while rolling"
        assert face_from_uo(uo) == face, f"expected {face}, got {face_from_uo(uo)}"

        await ClockCycles(dut.clk, ANIM_CLOCKS - 1)
        held = face_from_uo(int(dut.uo_out.value))
        assert held == face, f"face {face} changed early, now {held}"
        assert (int(dut.uo_out.value) & 0x80) != 0

        await ClockCycles(dut.clk, 1)
        stepped = face_from_uo(int(dut.uo_out.value))
        assert stepped == nxt, f"expected {face} then {nxt}, got {stepped}"

    await set_button(dut, pressed=False)
    await ClockCycles(dut.clk, 20)
    uo = int(dut.uo_out.value)
    assert (uo & 0x80) == 0, "DP should be off after release"
    frozen = face_from_uo(uo)
    assert 1 <= frozen <= 6, f"frozen face {frozen}"
    await ClockCycles(dut.clk, 50)
    assert face_from_uo(int(dut.uo_out.value)) == frozen
    assert (int(dut.uo_out.value) & 0x80) == 0
