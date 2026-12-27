# Horizon10 route comparison

Use the [original queue](https://github.com/Ypologist/KryptoNyte/blob/f7d123eab8e926932569571920462cf05765cd7c/tests/sim/summit/HORIZON.md)
and [live fallback](https://github.com/Ypologist/KryptoNyte/blob/51848acc7468abaf3a8bab44ac0b76766598b0c2/tests/sim/summit/BYPASS.md)
with the specified cold inputs. The newer runner generates routes.csv.
Its modes 0 and 1 match the earlier logs after dropping the new zero
fallback counter. The comparison checks counts, ELF digests and the
corresponding four-start run in ../rapids/short.csv.

Each mode is a separate simulation. Tag hits count accepted records
whose starting PC matched at lookup. Repairs compare the predicted
end to live front-end selection. Their counts overlap. Neither
measures the final direction of an executed branch. Bubbles count
empty observations, including live service under mode 2. The
sameCounters field compares every logged line except the ahead
statistics with mode 0 of that guest. A match does not establish
equivalence for other applications.

~~~sh
python3 -B report.py
python3 -B -m unittest discover -v
~~~
