# Chapter 20 • Designing an Eight-Wide RV64GC Processor

## Version 1.21.0

[SummitNyte](04_20a_SummitNyte.tex) starts from an architectural
control. It then adds a speculative window, a banked hierarchy, spatial
threading, protection and scalar floating-point pipelines. Each step has
its own acceptance evidence. The [laboratory guide](chapter20/README.md)
links the proposed hardware, generated tables and reproduction commands.

The chapter follows Chapter 19. The following chapter moves forward by
one in the typeset book. The Chapter 19 source, snapshots and teaching
release pin remain unchanged. All code links in this chapter identify
proposed revisions. They do not designate a new release.

## Reading sequence

1. Follow a failed store from detection to retirement and compare the
   control, a failed direct access and a page-table walk.
2. Change the number of rows without changing the scheduling queues.
   Contrast occupancy, corrections and whole-program completion time.
3. Measure throughput and recurrence separately. Recheck setup paths
   after changing the FP assist and retirement feedback.
4. Count bank conflicts and wait for actual store visibility. Compare
   equal total work on one and two contexts. Check allowed memory outcomes.
5. Boot a real kernel and ask which parts of the processor the shell
   exercised. Finish with matched elapsed-time estimates for one thread.

Short questions include their answers at the point of use. The
[per-program rows](chapter20/times.csv) retain exact counts and time
units. The [timing inventory](chapter20/mapping.csv) includes endpoint
names, logic area and netlist digests. No binaries, benchmark sources
or generated hardware accompany the chapter.

The [system table](chapter20/systems.csv) distinguishes basic and extended
two-hart Linux boots. The [signature table](chapter20/signatures.csv)
identifies the two wait bounds and the omitted PMP-dependent cases.
For the arithmetic and memory experiments see the
[operation measurements](chapter20/rates-flight.csv) and
[port comparison](chapter20/ports.csv).
