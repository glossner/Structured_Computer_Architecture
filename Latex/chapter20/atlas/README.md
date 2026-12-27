# Atlas10 and access-class permissions

Use [the processor lab](https://github.com/Ypologist/KryptoNyte/blob/e7885d84dd68e06c413ec4ee7912b290d45f1c1f/tests/sim/summit/ATLAS.md)
with a clean environment. See the
[page banks](https://github.com/Ypologist/KryptoNyte/blob/e7885d84dd68e06c413ec4ee7912b290d45f1c1f/rtl/SummitNyte/rv64gc/src/main/scala/scabook/riscv/Atlas.scala)
and Hart.scala in the same directory. For the architectural page-table,
fence and permission rules see the [RISC-V supervisor specification](https://docs.riscv.org/reference/isa/v20260120/priv/supervisor.html).
The additional page records and conservative refusal of a partial page
are implementation choices.

Run atlas.py into RUNS/tests and atlas_interrupt.py into RUNS/interrupt.
Collect only after both commands pass. The six programs with four memory
settings each compare against Spike. The two additional timer tests check
precise visibility at the hardware interruption points.

~~~sh
python3 -B collect.py "$RUNS" "$CHECK"
cmp "$CHECK/access.csv" access.csv
cmp "$CHECK/prefix.csv" prefix.csv
python3 -B report.py
python3 -B -m unittest discover -v
~~~

Each events digest hashes every trace line except the first clock field.
Fault items record PC, cause and trap value in hexadecimal in that order.
The interrupted code starts at 0x800000b8 in these exact linked images.
Only the eight instructions between consecutive supervisor PCs count as
the handler. A reset stub also writes x11, so reading every write to x11
would misattribute the saved PC. The five-wait cache run changes the
architectural cut point. This lab makes no Linux speed claim.
