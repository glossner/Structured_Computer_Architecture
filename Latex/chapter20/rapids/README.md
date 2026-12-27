# Rapids10 and Rapids10x4

Use the [source, commands and machine settings](https://github.com/Ypologist/KryptoNyte/blob/fe121c469f5f79b9e9895a9e3330b24cac7c1486/tests/sim/summit/RAPIDS.md).
Compare the rates.csv files against two.csv and four.csv. The
historical rates from Shoal10 are in ../estuary/rates.csv. Each
probe's binary and amount of work agree across the three columns.

The group rate is the number of operations in 63 groups divided
by the elapsed clocks between the first retirement of group one
and the first retirement of group 64. A chain records the 63
individual gaps. A group can span more than one edge.

In short.csv each row is a complete cold guest. Grants include
discarded operations. Compare ports within a fixed program and
Grove/Fold/Weave combination. Preserve the six extra clocks as
well as the savings. No estimated frequency is used.

~~~sh
python3 -B report.py
python3 -B -m unittest discover -v
~~~
