# Counting Weave10 shifts

Use the [KryptoNyte instructions](https://github.com/Ypologist/KryptoNyte/blob/2f34293b40d51a598bea801f491cbc2411c1d42c/tests/sim/summit/WEAVE.md)
with the [original 100-iteration images](../confluence/README.md).
The instruction selection and timer counters are in
[PackedWindow](https://github.com/Ypologist/KryptoNyte/blob/2f34293b40d51a598bea801f491cbc2411c1d42c/rtl/SummitNyte/rv64gc/src/main/scala/scabook/riscv/PackedWindow.scala)
and the Summit simulator. Keep the per-application input and the wrapper
ELF distinct. Use the original ISA retirement count for IPC.

Run the instructions with OUT set to RUNS/integrated. The directed tests
create pairs and irq under that directory. For the two long runs use
RUNS/timed/weave-g1/1-gzu and RUNS/timed/weave-g1/1-gzu-validation as the
duet.py output directories. Keep all original logs and pass receipts.
Then run these checks from this directory.

~~~sh
python3 -B collect.py "$RUNS" "$RUNS/integrated/fields.csv" "$IMAGES" "$CHECK"
for name in probes pairs timed; do
    cmp "$CHECK/$name.csv" "$name.csv" || exit 1
done
python3 -B report.py
python3 -B -m unittest discover -v
~~~

The eligible pair scan uses adjacent instructions on the reference
path within the timer interval. Timed hardware counts a pair on its
second retirement. The issue and retire histograms cover the entire
job, including warm-up, wrapper and checking. A scheduling decision
can update two results. Allocation still consumes two instruction
positions. Use the uncombined Reach10 table for the control.
