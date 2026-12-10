<!---

This file is used to generate your project datasheet. Please fill in the information below and delete any unused
sections.

You can also include images in this folder and reference them in the markdown. Each image must be less than
512 kb in size, and the combined size of all images must be less than 1 MB.
-->

## How it works

`tt_um_dice` is a 1x1 Tiny Tapeout digital tile that behaves like a six-sided die on the demoboard.

- **Idle:** 7-segment shows the last roll (1–6). Right after reset it is blank.
- **Press** `ui[0]` (active low): display runs a 1→6 animation; decimal point is on.
- **Release:** animation stops on a fair face in 1–6.

Randomness is **toy entropy**, not cryptography. Sources mixed into a 16-bit xorshift register:

1. Free-running interval counter (human press/release timing).
2. Optional metastability bit: XOR of adjacent flops in the button synchroniser chain.
3. Continuous xorshift while rolling.

The face is taken from the next LFSR value’s low three bits with **rejection sampling**: values 0 and 7 are discarded and the LFSR advances until the candidate is in 1–6. That gives a uniform distribution over {1,2,3,4,5,6} if the rejected stream is unbiased.

`rst_n` is asynchronous and clears every register to a defined idle: nonzero LFSR seed (`16'hA5A5`), blank segments, synchroniser released, counters zero. There is no reliance on power-up X.

Clock is the Tiny Tapeout wrapper clock. `info.yaml` documents 10 MHz as a demoboard-friendly rate; the logic is synchronous and does not hard-code that period (simulation uses a faster animation divider via `` `ifdef SIM ``).

### GDS artwork

A five-pip die face is drawn in Metal4, in the open gap between the first ground strap and the next power strap, so the artwork does not short the rails. It is a fixed macro (`die_face` / `die_art`) with no pins. The 7-seg logic is unchanged.

![Five-pip Metal4 die face](die_face.png)

The same face on the 1x1 tile (red VPWR, green VGND, gold art):

![Die face between the power straps](die_on_tile.png)

## How to test

1. Select the project on a Tiny Tapeout demoboard (or FPGA TT harness).
2. Drive a ~10 MHz clock (or the demoboard default you configure).
3. Connect or use the onboard 7-segment on `uo[0:7]`.
4. Hold `ui[0]` low to roll; release to freeze. With DIP switches: **ON = released (1)**, **OFF = pressed (0)** for an active-low sense.
5. Confirm: blank after reset, animation + DP while pressed, 1–6 when released, same face held until the next press.

RTL tests (cocotb):

```sh
cd test
pip install -r requirements.txt
make -B SIM=icarus
```

## External hardware

- Tiny Tapeout demoboard 7-segment display (common cathode, active-high segments).
- Pushbutton or DIP on `ui[0]` (active low). No extra Pmod required.
