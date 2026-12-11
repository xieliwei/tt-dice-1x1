## How it works

`tt_um_dice` is a 1×1 Tiny Tapeout tile, 346.64 × 160.72 µm, that drives a demoboard 7-segment display like a six-sided die.

- **Idle:** the display shows the last roll (1–6). Right after reset it is blank.
- **Press** `ui[0]` (active low): the display cycles 1 through 6 and the decimal point is on.
- **Release:** the display stops on a face in 1–6.

Randomness is toy entropy, not cryptography. A 16-bit xorshift (seed `16'hA5A5`) is mixed with:

1. A free-running interval counter (how long the button has been down, plus the time since reset).
2. One metastability bit: XOR of the first two flops in the button synchroniser.
3. The xorshift itself, which steps every clock while rolling.

The face is the low three bits of that word. Values 0 and 7 are rejected and the register steps until the candidate is in 1–6.

`rst_n` is asynchronous. It clears every register: nonzero LFSR seed, blank segments, synchroniser released, counters zero.

`info.yaml` `clock_hz` is 10 MHz. `src/config.json` `CLOCK_PERIOD` is 100 ns, the same clock. Each rolling face is held for 1 000 000 clocks, which is 10 Hz at that clock. The demoboard and the FPGA harness clock the project at `clock_hz`.

### GDS artwork

The two dice are Metal4 (GDS layer 46). The FSM is too small to form that picture out of standard cells, so the drawing is a set of pinless COVER macros, one in each gap between the power straps. `macros/gen_dice_art.py` builds them from `docs/dice_two_on_tile.png`. The straps are not part of the artwork and are not shorted to it.

Metal4 from the hardened GDS (red VPWR, green VGND, gold artwork and signal metal):

![Two dice on the hardened tile](dice_hardened.png)

The drawing the macros were traced from:

![Approved two-die drawing on the tile](dice_two_on_tile.png)

Pinout, slack and the segment map are in the [datasheet](datasheet/datasheet.html).

## How to test

1. Select the project on a Tiny Tapeout demoboard (or an FPGA TT harness).
2. Drive a 10 MHz clock.
3. Use the onboard 7-segment display on `uo[0:7]`.
4. Hold `ui[0]` low to roll; release to stop the display. With DIP switches, ON is released (1) and OFF is pressed (0).
5. After reset the display is blank. While the button is held the digit cycles and the decimal point is on. After release the face stays in 1–6 until the next press.

RTL tests (cocotb):

```sh
cd test
pip install -r requirements.txt
make -B SIM=icarus
```

## External hardware

- Tiny Tapeout demoboard 7-segment display (common cathode, active-high segments).
- Pushbutton or DIP on `ui[0]` (active low). No extra Pmod is required.
