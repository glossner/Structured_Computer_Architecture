# Cove10 and the number of capable positions

Run the [Cove10 laboratory](https://github.com/Ypologist/KryptoNyte/blob/53b88d78c086d3af97a92ebc49d871f79c719bb0/tests/sim/summit/COVE.md)
twice, with `cove10` and `cove10x6`. Each uses six total shared
positions and a separate limit on a selected set of 128-bit round
instructions. See the [RISC-V specification](https://docs.riscv.org/reference/isa/v20260120/unpriv/vector-crypto.html)
for the architecture. The
[Vera whitepaper](https://dam-cdn.nvd.orangelogic.com/AssetLink/lptf1ea6nbw67y10wro347r4a3biqt0w.pdf)
and [optimization guide](https://docs.nvidia.com/olympus-cpu-core-software-optimization-guide-dp12531-001v0-7.pdf#page=38)
describe another ISA. This is an experiment with shared resources.

On the two output directories that passed the simulator's Spike
comparison run the following commands from this directory.

```sh
python3 -B collect.py /tmp/cove-measured.csv "$TWO" "$SIX"
cmp /tmp/cove-measured.csv rounds.csv
python3 -B report.py
```

`image` hashes the original ELF, `stream` hashes the architectural
retirement lines with only the clock labels removed and `values` hashes
the ordered vector writes without timing. Each guest must match in all
four trials. `independent` and `dependent` are inclusive retirement
spans. `edge_count` counts arithmetic grant clocks recorded by the
shared port monitor, `mixed` requires both classes, and `at_limit`
counts clocks attaining the selected width. The state guest has no
rate region. Its rate fields are zero by convention.

Run `python3 -B report.py --write` to regenerate `panels.tex`. The rows
have no associated mapped or routed period.
