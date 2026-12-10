# tt-dice-1x1

Tiny Tapeout GF180 **1x1** electronic die: demoboard button + 7-segment display.

Top module: `tt_um_dice`

## What it does

Press `ui[0]` (active low) to roll; release to freeze a face **1–6** on the 7-seg. Idle shows the last roll (blank right after reset). Decimal point is on while rolling.

Entropy is **toy-grade** (button timing + sync-chain metastability bit + xorshift, fair 1–6 via rejection sampling). Not for crypto.

## Repo layout

| Path | Role |
|------|------|
| `src/project.v` | RTL (`tt_um_dice`) plus the empty `die_face` art blackbox |
| `src/config.json` | LibreLane config, including the art macro placement |
| `macros/` | Metal4 die-face GDS/LEF and `gen_die_face.py` |
| `info.yaml` | TT project metadata / pinout |
| `docs/info.md` | Datasheet stub |
| `test/` | cocotb RTL tests |

Based on [TinyTapeout/ttgf-verilog-template](https://github.com/TinyTapeout/ttgf-verilog-template).

## Pin map (demoboard)

| Pin | Function |
|-----|----------|
| `clk` / `rst_n` | TT wrapper |
| `ui[0]` | `BTN_n` roll (0 = pressed) |
| `uo[0]` | SEG_A |
| `uo[1]` | SEG_B |
| `uo[2]` | SEG_C |
| `uo[3]` | SEG_D |
| `uo[4]` | SEG_E |
| `uo[5]` | SEG_F |
| `uo[6]` | SEG_G |
| `uo[7]` | SEG_DP |
| `uio[*]` | unused (oe=0) |

Segment mapping matches the Tiny Tapeout demoboard (active-high, common cathode).

`clock_hz` in `info.yaml` is **10_000_000** (demoboard-friendly documentation). Hardening timing still follows `src/config.json` (`CLOCK_PERIOD` 20 ns).

## Run tests

Needs Icarus Verilog + cocotb (WSL/Linux is fine):

```sh
cd test
pip install -r requirements.txt
make -B SIM=icarus
```

Coverage: defined outputs after reset, roll range 1–6, idle holds last face, reset during roll returns to blank.

## Status

**Implemented:** RTL, pinout, reset behaviour, roll FSM, cocotb tests, README/datasheet stub, Metal4 five-pip die-face macro.

**TODO:**

- Optional: debounce length tweak after demoboard bring-up.

## License

Apache-2.0 (see `LICENSE`).
