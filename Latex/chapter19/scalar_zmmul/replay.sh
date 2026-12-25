#!/usr/bin/env bash
# Reproduce one design at a time, without overwriting the original simulator.
set -euo pipefail
: "${K:?set the KryptoNyte checkout}" "${RUN:?set an external results directory}"
here=$(cd "$(dirname "$0")" && pwd)
pd="$K/physical_design/asap7"
sim="$K/tests/sim"
cd "$K"
action=$1
shift
[[ $# -gt 0 ]]
unset ZMMUL
export ASAP7_OUT="$RUN/mapped"

for key in "$@"; do
  case $key in
    issue1) family=DuoIssueNyte; model=1; gen='Issue 1'; top=RiscvSingleIssue ;;
    issue[234]) family=DuoIssueNyte; model=${key:5}; gen="Issue $model"; top="RiscvSuperscalar${model}Way" ;;
    issuestaged) family=DuoIssueNyte; model=staged; gen=Staged; top=RiscvStagedIssue ;;
    issuecycle) family=DuoIssueNyte; model=cycle; gen=Cycle; top=RiscvCycle ;;
    reorder) family=ReorderNyte; model=ooo; gen=Reorder; top=RiscvOutOfOrder ;;
    specu) family=SpecuNyte; model=$key; gen=Specu; top=RiscvSpeculative ;;
    unified|early|combined|balanced) family=SpecuNyte; model=$key; gen="Control $key"; top=RiscvSpeculative ;;
    pair32|quad32|quad64) family=QuadReorderNyte; model=$key; gen="Quad $key"; top=RiscvSpeculative ;;
    deep|retimed|tag|scout)
      family=DeepNyte; model=$key; top=RiscvSpeculative; gen=Deep
      if [[ $key != deep ]]; then gen+=" $key"; fi ;;
    simul[124]|solo[124]) family=SimulNyte; model=$key; top=RiscvSimul ;;
    zero|cache|tetra|octo)
      [[ $action == map ]]
      top="${key^}NyteRV32IZmmulCore"
      if [[ $key == cache ]]; then top=ZeroNyteRV32IZmmulCoreWithCache; fi
      src="$RUN/legacy-input/$key"
      mkdir -p "$src"
      cp "rtl/generators/generated_sim/verilog_hierarchical/$top.v" "$src/$top.sv"
      "$pd/map.sh" "${key}legacyz" "$top" "$src"
      "$pd/sta.sh" "$ASAP7_OUT/${key}legacyz"
      continue ;;
    *) echo "Unknown setting $key" >&2; exit 2 ;;
  esac
  project="rtl/$family/rv32i"
  case $action in
    control)
      if [[ $family == SimulNyte ]]; then
        bash "$sim/build_simul.sh" "${key: -1}" "${key%?}"
      else
        (cd "$project" && sbt "runMain scabook.riscv.Generate$gen")
        ISSUE_WIDTH=$model bash "$sim/build_issue_sim.sh"
      fi ;;
    product) bash "$sim/check_scalar_zmmul.sh" --reuse "$model" ;;
    map)
      "$pd/map.sh" "${key}z" "$top" "$PWD/$project/generated/zmmul/$key"
      "$pd/sta.sh" "$ASAP7_OUT/${key}z" ;;
    o1|o3)
      if [[ $action == o3 && ! $key =~ ^(issue1|issuecycle|issue4|tag)$ ]]; then
        echo "No published O3 pair for $key" >&2; exit 2
      fi
      cmd=(python3 -B "$sim/scalar_coremark.py" "$here/../ilp/coremark.csv" "${IMAGES:?set IMAGES}")
      "${cmd[@]}" "$RUN/controls" --control --build "$action" "$key"
      "${cmd[@]}" "$RUN/results" --build "$action" "$key" ;;
    *) echo 'Use control, product, o1, o3 or map' >&2; exit 2 ;;
  esac
done
