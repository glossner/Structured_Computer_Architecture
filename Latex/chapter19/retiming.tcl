# Run in an empty directory, with design set to a mapped report directory.
# Report subsets of the same timing graph. Leave the original SDC intact.
set design $::env(design)
set core [file tail $design]
read_liberty $::env(ASAP7_LIB)
read_verilog $design/netlist.v
link_design [string trim [exec cat $design/top]]
read_sdc $::env(pd)/core.sdc
set regs [all_registers]
report_checks -from $regs -to $regs -path_delay max -fields {fanout capacitance slew net} -digits 4 -no_line_splits > r2r.rpt
switch -- $core {
    issue1 - staged {
        set groups {decode {d} execute {x xv forwardA forwardB} memory {m mv} nextpc fetchPc fault trap}
    }
    deep - retimed {
        set groups {queue {queue queues} grants {read reading} map {free speculative}
                    scoreboard busy file prf results {results atWb wbValid} nextpc pc}
    }
    default {error "Unknown core $core"}
}
foreach {group targets} $groups {
    set names [exec python3 -c {
import json, re, sys
with open(sys.argv[1]) as f:
    names = json.load(f)
print(*(cell for cell, q in names.items() if re.split(r"[_\[]", q)[0] in sys.argv[2:]))
    } $design/registers.json {*}$targets]
    if {![llength $names]} {error "Missing register group $group"}
    set capture [get_cells $names]
    if {[llength $capture] != [llength $names]} {error "Unresolved register in $group"}
    report_checks -from $regs -to $capture -path_delay max -digits 4 -no_line_splits > $group.rpt
}
puts "Stage budgets complete"
