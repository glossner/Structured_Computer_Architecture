# Two measured paths to spare issue slots

Chapter 19 v1.33.0 keeps the [Span64 packed baseline](../packed64/README.md)
and the separate [Quay64 timing comparison](../retime64/README.md).
See [CPU PR 119](https://github.com/Ypologist/KryptoNyte/pull/119).
The [merged CPU tree](https://github.com/Ypologist/KryptoNyte/tree/04e1054d4388a6bf6a6877a6d079e3941acb293b)
matches the reviewed head. The teaching release snapshot is unchanged.

* [Braid64](https://github.com/Ypologist/KryptoNyte/commit/a8826ff3c4d700ae3a0792931c507d74e01a1768)
  reads two four-word instruction regions and admits a confirmed successor.
* [Knot64](https://github.com/Ypologist/KryptoNyte/commit/d680bb014decb39521ea4754bddedd958003ca0e)
  permits two eligible lower lanes to forward one integer result each
  into one or both inputs of spare upper lanes. No increase to issue or
  architectural retirement width. Neither trial changes the ISA.
* [The precision test](https://github.com/Ypologist/KryptoNyte/commit/a12cee3500d0aba973055fe88618a1a54c42352b)
  distinguishes a stale extra instruction error and a fault on an
  admitted continuation.

## Read the evidence

The input and reference checks are the [existing two GU100 cases](../coremark/README.md).
A re-linked observer counts only the interval between the established
markers. The first and last clocks can contain untimed instructions.
The observer checks the following equalities against four times the
number of clocks on **each input separately**.

* Admission uses dispatch, unavailable supply, credit pressure, store
  queue limits and redirect loss. Apply these in supply, credit, then
  residual order. A correction edge gets the residual ahead of the SQ.
* Issue uses grants, missing pending work, missing operands and residual
  constraints. Attribute a residual to correction first, then replay,
  then selection. Counts include work later lost on a wrong path.
* Retirement uses timed instructions, untimed boundary positions and
  the remaining slots assigned to the first blocker. Check the end of
  the live range, a cut, a pending slot, a completed binding operation
  and then an unfinished load, product or other operation. The latter
  classes use the head opcode. They do not identify its entire critical
  dependence chain.

The first two partitions measure machine events. The third measures
useful work plus losses. Do not add categories across partitions.
The observer reads Verilator internals, so use the pinned source and
tool versions in the prior packed experiment. The public repeat table
reconciles every overlapping counter against archived Span64.

## Rebuild and verify

Use the toolchain and original images in the linked experiments. Keep
all generated files and full traces outside this directory. Set K to
the measured KryptoNyte checkout, H to this book's Latex/chapter19
directory, OUT to the external trial directory, and GU to the folder
holding both input builds and the checker's reference executable.

    export SIM="$K/tests/sim" W="$OUT/cm"
    cd "$K"
    for core in span64 braid64 knot64; do
      bash tests/sim/check_window.sh "$core" || exit 1
      bash "$H/supply64/observe.sh" "$core" || exit 1
      for key in gzu gzu-validation; do
        python3 -B "$H/lsu/coremark.py" "$GU" "$W" "$core" "$key" \
          --sim "$W/bin/$core" --stream || exit 1
      done
    done

Use the existing packed filter, product, ALU and memory probes with
each new preset. The collection gate requires return codes from those
runs and a frozen generated-file manifest. Use the new scoped collector
with those receipts. The historical collector still demands all maps
by default. No path or clock is inferred here.

    cd "$H"
    python3 -B -m supply64.collect "$OUT" "$OUT/extracted"
    python3 -B summary.py --check
    python3 -B -m unittest discover -s . -v

## Correct-path sensitivity

Build this directory's replay.cpp with C++17 and optimization enabled.
Pass the full raw GU retirement file followed by the zero-based begin
and exclusive end in the references CSV. The application input must
match the original digest. Store the 30 rows for each input separately.
The replay shares the Chapter 19 instruction parser. It has exact future
PCs and addresses, tracks the last writer of each loaded byte, waits
two intervals for an overlapping issued store, and has no speculative
recovery or real cache. Products have five intervals, local loads one
to use and at least three to complete, and most other operations one
to use and two to complete. Retirement is a contiguous prefix with at
most one store.

In sensitivity.csv, blocks 0 means no taken-edge limit. Values 1 and
2 end intake at that many taken transitions. Links 0 disables the
extra path. Policy 1 permits the adjacent unary logic companion,
2 permits direct integer consumers, 3 adds conditional branches and
4 permits any ready-on-forward consumer after ordinary selection.
Policies 5 and 6 consider direct integer or general consumers during
the age scan. Policy 7 restricts the dependent to the next instruction
after the first selected producer. No dependent can feed a second
link in the same scan. The policies describe opportunities, including
some without corresponding hardware. They are separate from the DUT
measurements in observed.csv.
