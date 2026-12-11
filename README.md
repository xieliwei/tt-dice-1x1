[![gds](https://github.com/xieliwei/tt-dice-1x1/actions/workflows/gds.yaml/badge.svg)](https://github.com/xieliwei/tt-dice-1x1/actions/workflows/gds.yaml)
[![docs](https://github.com/xieliwei/tt-dice-1x1/actions/workflows/docs.yaml/badge.svg)](https://github.com/xieliwei/tt-dice-1x1/actions/workflows/docs.yaml)
[![test](https://github.com/xieliwei/tt-dice-1x1/actions/workflows/test.yaml/badge.svg)](https://github.com/xieliwei/tt-dice-1x1/actions/workflows/test.yaml)

# Electronic Die

Tiny Tapeout GF180MCU (`gf180mcuD`) 1×1 tile, 346.64 × 160.72 µm. Top module `tt_um_dice`.

Hold `ui[0]` low to roll. Release it and the 7-segment display stops on a face in 1–6. `uo[7]` is the decimal point and is high while rolling. After `rst_n` the display is blank. While idle the last face stays.

The clock in `info.yaml` and in `src/config.json` is 10 MHz (`CLOCK_PERIOD` 100 ns). A 20 ns constraint missed the slow corner on an earlier placement, so this revision is timed at 100 ns. Each rolling face stays for 1 000 000 clocks, 100 ms at that clock. The demoboard and the FPGA harness use `clock_hz`.

The face comes from a 16-bit xorshift, seed `16'hA5A5`, mixed with the button interval and one bit from the button synchroniser, then rejection-sampled onto 1–6. That is toy entropy, not a cryptographic source.

The two dice on the tile are Metal4 artwork (`macros/gen_dice_art.py`, from `docs/dice_two_on_tile.png`). The FSM is too small to form that picture out of standard cells. The macros sit in the gaps between the power straps and have no pins.

- [Project page](docs/info.md)
- [Datasheet](docs/datasheet/datasheet.html) (source `docs/datasheet/datasheet_src.html`)

Build the HTML, and a PDF if Chrome or Edge is on the machine:

```sh
python docs/datasheet/build.py
python docs/datasheet/build.py --pdf
```

## Pins

| Pin | Function |
|-----|----------|
| `clk` | clock, 10 MHz |
| `rst_n` | reset, active low, asynchronous |
| `ui[0]` | `BTN_n`, 0 = pressed |
| `uo[0]`–`uo[6]` | segments A–G, active high |
| `uo[7]` | decimal point, active high, on while rolling |
| `uio[7:0]` | unused (`uio_oe` = 0) |

Segment order matches the Tiny Tapeout demoboard (common cathode). On a DIP switch, ON is released (1) and OFF is pressed (0).

## Simulation

Icarus Verilog and cocotb:

```sh
cd test
pip install -r requirements.txt
make -B SIM=icarus
```

The bench checks a blank display after reset, twelve rolls staying in 1–6, the idle face holding for 50 clocks, a reset during a roll returning to blank, and the roll stepping 1 through 6 once per 1 000 000 clocks.

## License

Apache-2.0. See `LICENSE`.
