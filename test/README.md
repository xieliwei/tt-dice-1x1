# Tests

Cocotb drives `tb.v`. Simulator is Icarus Verilog.

```sh
pip install -r requirements.txt
make -B
```

`make -B GATES=yes` is the gate-level run. The GDS action copies `gate_level_netlist.v` into this directory. `macros/dice_art.v` is the pinless art blackboxes.

The dump file is `tb.fst`.

Five cases: blank display after reset, twelve rolls staying in 1–6, the idle face held for 50 clocks, a reset during a roll returning to blank, and the roll stepping 1 through 6 once per 1 000 000 clocks.
