# Shared scalar and vector execution

The [Shoal10](https://github.com/Ypologist/KryptoNyte/blob/50e931d182bca243512c21aa82962f5fb3ab4087/tests/sim/summit/SHOAL.md),
[Inlet10](https://github.com/Ypologist/KryptoNyte/blob/275433014abc5276b9678ff14517060252c838ce/tests/sim/summit/INLET.md)
and [Estuary10](https://github.com/Ypologist/KryptoNyte/blob/6e2e4d28728321598fc3d41c497a4312108f768c/tests/sim/summit/ESTUARY.md)
labs give build commands, Chisel paths, guest and reference requirements.
Compare the [operation classes in the Olympus guide, section 3.9](https://docs.nvidia.com/olympus-cpu-core-software-optimization-guide-dp12531-001v0-7.pdf#page=21)
with [RISC-V vector state and restart](https://docs.riscv.org/reference/isa/v20260120/unpriv/v-st-ext.html).
The 128-bit subset uses standard encodings. It does not advertise V.

Use the lab OUT directories, one per revision. Place Shoal rates in
RUNS/shoal/rates, Inlet vector output in RUNS/inlet/vector-0 and
Estuary's acc, vector-0 and vector-1 in RUNS/estuary. Run the commands
below from this directory with riscv64-unknown-elf-nm on PATH.

~~~sh
python3 -B collect.py RUNS generated
for t in rates addend vector bursts; do cmp "$t.csv" "generated/$t.csv" || exit 1; done
python3 -B report.py
python3 -B -m unittest discover -v
~~~

The rates file retains all 32 original controls. The text uses its 18
FP rows. Addend compares clocks between retired source and consumer PCs.
Bursts measures inclusive first-to-last retirement spans on direct RAM.
Vector includes actual grant counters, ELF digests and order-sensitive
hashes of retirements and 128-bit vector results without timestamps.
Mode -1 identifies the earlier Inlet implementation. Never compare the
two rate images as identical work. Spike checking precedes collection.
Neither the generated tables nor the simulator clocks establish a
physical clock rate.
