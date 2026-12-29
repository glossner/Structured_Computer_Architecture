# Fold8 laboratory

Start with the [Relay8 control](../relay/README.md). Keep the eight-slot shared machine, both contexts, the first hart active, the cold Terrace hierarchy and the two original 100-iteration images. Only the copy and constant controls change in the first comparison. The last comparison enables both while retaining the earlier source-name policy.

The [reviewed CPU change](https://github.com/Ypologist/KryptoNyte/pull/125)
merged at [3c16912](https://github.com/Ypologist/KryptoNyte/tree/3c1691292d67ab68cd27c98729f59f93ead38a37).
Use the [pinned build and simulation entry points](https://github.com/Ypologist/KryptoNyte/blob/3c1691292d67ab68cd27c98729f59f93ead38a37/tests/sim/summit/FOLD.md).
The published CPU build also checks the trained load denial from Relay8.

## Evidence

- The original CPU implementation at [6ae040f](https://github.com/Ypologist/KryptoNyte/commit/6ae040f) adds the copy and literal tests to allocation. [3eee2e1](https://github.com/Ypologist/KryptoNyte/commit/3eee2e1) exposes the switches and counters. The main measurement revision is [dbf8ad3](https://github.com/Ypologist/KryptoNyte/tree/dbf8ad375c4e68081a8491b7a772bb39def6ce2c).
- [9a3ac79](https://github.com/Ypologist/KryptoNyte/commit/9a3ac79df5006cdc9220c0b5f3bb597a6acdf294) adds the killed ready-copy test. A clean build of the five-test revision produced the same simulator executable. The aggregate test checks all 80 retirement stream fingerprints.
- `directed.csv` contains the zero- and five-wait runs. Hash the trace with only its first field, the logical clock, removed. Preserve the order, privilege, PC, instruction, result and flags. The short recovery test uses a wrong-path store and a dependent check after the target rewrites its destination.
- `fir.csv` counts the complete FIR application. Its ELF must equal the existing Chapter 20 control. It is a separate execution from the two CoreMark inputs.
- `groups.csv`, `threads.csv` and `demand.csv` contain nine full single-hart GU100 launches. `makespan` and `timed` describe the inclusive timer span. `cycles`, the histograms, request counts and shortcut counts cover the whole launch. The one-hart timers in each row must agree with the matched source and harness images, Spike retirement count and timer boundaries. Confluence supplies the off validation result. The two store-name controls come from Relay8. The off performance launch also checks counter reproduction.
- `comparison.csv` compares each configuration against its own control. A positive saved count means fewer clocks for that input. Period, physical area and energy have yet to be measured for this stage.
- `panels.tex` contains the generated table. Run the checks below from this folder.

~~~sh
python3 -B report.py
python3 -B -m unittest test_fold.py
~~~

## Repeat the recovery check

Use the [matched tools](../replay/README.md) with CPU revision
`9a3ac79`. The only file changed since `dbf8ad3` is
`tests/sim/summit/fold.py`. From that CPU tree run the following with
`OUT` set to a new absolute output directory.

~~~sh
S=tests/sim/summit
bash "$S/build-terrace.sh" fold terrace
SIM="$PWD/rtl/SummitNyte/rv64gc/build/fold/terrace/VConfluence"
python3 -B "$S/fold.py" "$SIM" "$OUT/direct" --direct
python3 -B "$S/fold.py" "$SIM" "$OUT/cached"
~~~

From the textbook's `chapter20/fold` folder, keep both paths in
the same comparison. The checked table includes every counter and
the retirement fingerprints for each wait and switch setting.

~~~sh
python3 -B - "$OUT" <<'PY'
from pathlib import Path
import sys
from collect import directed
out = Path(sys.argv[1])
directed(out / "direct", out / "cached", out)
PY
cmp "$OUT/directed.csv" directed.csv
~~~

The repeat also compared the original and new raw trace and counter
files byte for byte, including retirement clocks. These clocks are
excluded from the stream hash to permit comparisons across memory
paths. A matching hash alone would miss a timing change.

## Rebuild the tables from local receipts

Run the CPU build, directed tests and GU100 launches in the CPU instructions. Preserve the original `duet.py` output layout and create a `pass.rc` containing 0 in each launch directory only after the command exits successfully. Use subdirectories `r0-f0/1-gzu`, `r0-f1/1-gzu` and so on, with one subdirectory per measured switch setting and image. Include `r2-f3` for both inputs. The application directory contains the two prior image subdirectories with their unchanged `code.elf` files.

For FIR use the verified LP64 RV64GC image and its matching Spike reference. Run the same simulator with `--elf`, `--spike` and `--cycles 5000000`, omitting `--direct`, at the default zero wait. Save combined output under `FIR` as `R-M-0.log`, with R equal to SUMMIT_RELAY and M equal to SUMMIT_FOLD. Use settings 0-0 through 0-3 plus 3-3. Do not commit the binaries or run directories.

~~~sh
python3 -B collect.py "$DIRECT" "$CACHED" "$FIR" "$FIR_ELF" "$TIMED" "$IMAGES" "$OUT"
for name in directed fir groups threads demand; do cmp "$OUT/$name.csv" "$name.csv"; done
python3 -B report.py --write
~~~

## Interleavings

Run the pinned BASIC_2_THREAD program set through the CPU's `litmus.py`
with `SUMMIT_RELAY=3 SUMMIT_FOLD=3`. The resulting `outcomes.csv` is
`litmus.csv`. The reference Spike execution and each RTL wait bound
must independently produce an outcome allowed by the pinned herd
catalog. The four wait bounds are 0, 1, 5 and 11. From the repository
root, `python3 -B Latex/chapter20/validate.py --herd "$HERD"` checks
membership, where `HERD` names the catalog in `model-results/herd.logs`.
Eight RTL observations differ from the Confluence ledger. The experiment
does not isolate which of the four enabled shortcuts changed each
interleaving.
