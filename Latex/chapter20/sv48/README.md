# Terrace48 translation lab

This branch changes the precise hart and the multi-port translation test.
The [implementation and commands](https://github.com/Ypologist/KryptoNyte/blob/4b09bada6cf538881bf0b1fa961046e4278fff65/tests/sim/summit/SV48.md)
come from KryptoNyte #128. The [supervisor specification](https://docs.riscv.org/reference/isa/v20260120/priv/supervisor.html)
defines the page scheme and trap state. The frequency, effective physical
address range and walk costs of a commercial implementation cannot be
inferred from these probes.

Run the CPU lab twice with the same standalone and cached paths. Capture
the lines beginning with PASS from check-walk.sh into sv39.txt and sv48.txt
for the corresponding top. Use the guest and faults subdirectories from
the lab. Pass the enclosing directory and a fresh output directory to
collect.py. Compare walks.csv, trials.csv and faults.csv before accepting
any new data. The wide executable also runs the old Sv39 walker cases.
The narrow-only reject row has no Spike count. Its unsupported mode is legal
on the reference implementation.

Run the table and mutation checks from here.

~~~sh
python3 -B report.py
python3 -B -m unittest discover -s . -v
python3 -B ../../lineage/generate.py --check
~~~

All guest totals include setup and exit. Trap cycles in the worked example
refer to the second guest and the zero wait bound. Trap causes in faults.csv
are hexadecimal. The printed table uses decimal causes.
