# Basin10 capacity experiments

The [processor lab and runner](https://github.com/Ypologist/KryptoNyte/blob/6ce9e156e4943718706c76b0195c9a7a8c18f296/tests/sim/summit/BASIN.md)
describe the two physical builds and the 28 whole-program tests. Use
the stated images and compare the resulting capacity.csv byte for
byte. The lab also drives each admission class to its limit separately.
No binaries or third-party benchmark sources are included.

Run from this directory.

~~~sh
python3 -B report.py
python3 -B -m unittest discover -v
~~~

The CSV gives each cap followed by occupancy data for all five
resources. A sum counts occupied entries across pre-edge samples.
Full counts edges at the configured cap, peak gives the maximum
occupancy. The two earlier Estuary rows have no meters. Their budget
columns identify the matching bounds for comparison. Blank fields
are deliberately left unmeasured. The programs have distinct input
digests and retire different amounts of work.
