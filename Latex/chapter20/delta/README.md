# Count elements and instruction positions separately

[Delta10 test driver](https://github.com/Ypologist/KryptoNyte/blob/555ab384c251162dd46f2bb402e93ef70b4539c4/tests/sim/summit/delta.py)
use the half arithmetic introduced by
[8927850](https://github.com/Ypologist/KryptoNyte/commit/89278504318f406f1fcd461c7e76b0cff0ce7975).
Read the [scalar](https://docs.riscv.org/reference/isa/v20260120/unpriv/zfh.html)
and [vector](https://docs.riscv.org/reference/isa/v20260120/unpriv/v-st-ext.html)
rules separately. NVIDIA's
[optimization guide, section 3.9](https://docs.nvidia.com/olympus-cpu-core-software-optimization-guide-dp12531-001v0-7.pdf#page=19)
supplies operation-class budgets. RISC-V determines the numerical results.

Use the KryptoNyte checkout at the linked revision, HardFloat and the
published SummitNyte build prerequisites. Set BOOK to this textbook root.
The generated simulator sees four identical images at two memory settings
and two admission policies. Each guest uses its own Spike reference.
Direct specifies zero added waits and Terrace specifies five. Neither is a
physical time estimate.

```sh
bash tests/sim/summit/build-terrace.sh delta10 terrace-metered
sim=$PWD/rtl/SummitNyte/rv64gc/build/delta10/terrace-metered/VConfluence
out=$(mktemp -d)
for mode in 0 1
do
    SUMMIT_LATE=$mode python3 -B tests/sim/summit/delta.py "$sim" "$out/half-$mode" || exit 1
done
lab="$BOOK/Latex/chapter20/delta"
python3 -B "$lab/reduce_delta.py" "$PWD/tests/sim/summit" "$out" "$out/results"
for table in half spacing exceptions
do
    cmp "$lab/$table.csv" "$out/results/$table.csv" || exit 1
done
python3 -B "$lab/report.py"
python3 -B -m unittest discover -s "$lab"
```

`half.csv` compares the input ELF and the complete untimed architectural
streams (retirements and vector values separately). `spacing.csv` counts
the clocks between adjacent retirements of the labelled instructions
on direct RAM, including zero for two on the same edge. Register
destinations in `delta-rates.S` rotate from 8 through 31 or repeatedly
use 8. The packed operations set vl to 8. `exceptions.csv` counts each
read of the five sticky flags as one mask, even if multiple bits are set.
The restart guest handles causes 5 and 7, observes vstart and checks
completed prefixes. No binary or generated RTL is part of this lab.
