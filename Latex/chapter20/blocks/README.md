# Cairn10 timing laboratory

Use the [isolated path measurements](https://github.com/Ypologist/KryptoNyte/blob/54c145921222b6938016a8adc598b291c247d5b2/physical_design/summitnyte/ELEMENTS.md)
at revision `54c145921222b6938016a8adc598b291c247d5b2`. That lab covers the tool versions,
Liberty preparation, pinned RTL and flow hashes, the queue test and
separate timing boundaries for each block. Use the same generated
Cairn10 directory throughout. After setting the variables in that lab,
use a fresh output directory and collect the twelve rows in order.

~~~sh
set -eo pipefail
cd "$q"
set -- product quotient half single double halfroot singleroot doubleroot \
    long short route intake
python3 -B measure.py "$pd" "$ASAP7_LIB" "$scratch/all" "$@" \
    --map "$rv/generated/cairn10" > "$scratch/modules.csv"
python3 -B measure.py "$pd" "$ASAP7_LIB" "$scratch/all" "$@" > "$scratch/recheck.csv"
cmp "$scratch/modules.csv" "$scratch/recheck.csv"
~~~

From the textbook root, compare against the public numeric evidence.
The `--write` option rebuilds only the TeX table from the checked CSV.

~~~sh
cmp "$scratch/modules.csv" Latex/chapter20/blocks/modules.csv
python3 -B Latex/chapter20/blocks/report.py
python3 -B -m unittest discover -s Latex/chapter20/blocks -v
~~~

The CSV records Liberty cell area in square micrometres and setup
budgets, launch, logic, setup and ideal hold slack in picoseconds.
A blank through-path means that OpenSTA found no combinational
input-to-output path. Register counts include local arrays implemented
as flops. Some rows enclose logic measured separately in other rows.
No area total or processor clock can be inferred. The maximal
register delay is computed from the printed slack. Summing individual
arc delays can differ by rounding.

Two preliminary whole-design attempts had a 16,200,000 KiB address
space limit. The coarse synthesis stopped during resource sharing.
A second experiment using `memory -nomap -nosat` stopped during
`opt_mem_priority`. In Yosys 0.52 the last option controls the SAT
step in `memory_share`. Neither attempt provided a timing result.
There is no requirement to repeat those resource failures to
reproduce the module measurements.
