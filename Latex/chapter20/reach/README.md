# Instruction supply and width

Reach8 changes instruction supply on the Grove8 tagged predictor control.
Reach10 changes the shared decode, rename, allocation, issue and retirement
widths together. Both use the same cache service and memory ordering.
The [CPU lab manual](https://github.com/Ypologist/KryptoNyte/blob/5f1a61d249e71f6b5e7119b1e5dd4f93dacd131c/tests/sim/summit/REACH.md)
gives the source, normal build and run commands. The raw pilot was
[e68f515](https://github.com/Ypologist/KryptoNyte/tree/e68f51523f851ed6d105e523658b90f072d161ca).
Clean integration builds reproduced the generated sources, simulator files
and 24 directed trace and counter logs. The longer jobs used the extended
host wait from the Fold lab. Simulated deadlines and binaries stayed fixed.

- Each of six directed programs runs on both widths with direct and cached
  service. In directed.csv the histograms start with the number of clocks at
  zero and end at the applicable limit. In each group the two harts share
  the budget. A paired reference digest covers both architectural streams.
- cold.csv records whole programs. groups.csv combines the shared counters,
  the first and last timer clocks, the instruction interval and the digests
  of both the original and harness images. These are separate scopes.
  Each row follows a complete reference, return and CRC check. The timed
  conditional counts are in timed.csv. Demand service covers the whole job.
- The window fullness indicator tests free entries against one allocation
  group. The decoder histogram counts offers including retries. The queue
  occupancy histogram counts stored records, excluding arrivals bypassing
  storage. Neither histogram counts distinct retired instructions.
- litmus8.csv and litmus10.csv preserve the observed outcomes. The validator
  checks 36 cases against Spike and against the same saved allowed sets as
  the earlier control. Use the herd option for independent model membership.
  The limited wait and program set does not demonstrate RVWMO compliance.

From this directory the following commands reproduce the checks with no
workload distribution. To rebuild raw tables from your own runs, supply
the results, original image, cold program, cold run and output directories
in that order to collect.py. Use the directory and file names in that
collector. Keep a fresh destination and compare before replacing anything.

~~~sh
python3 -B report.py
python3 -B -m unittest discover -s . -v
python3 -B ../validate.py --herd "$MODEL_LOG"
python3 -B ../../lineage/generate.py --check
~~~
