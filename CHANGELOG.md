# Changelog

All notable changes to the Structured Computer Architecture project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## Chapter 19 experiment revision 1.2.0 - 2026-12-23

### Added
- [Chapter 19](Latex/CHAPTER19.md) compares global issue selection,
  execute-time branch recovery and both changes together on the same
  two-wide RV32I processor. A cycle diagram and a worked problem show
  why the choice of retirement endpoints matters.
- Per-image cycles, bank pressure, recovery intervals and two comparable
  cell mappings explain why the highest measured IPC and highest
  estimated throughput occur on different builds. The proposed code
  commits and run digests are recorded separately from the teaching pin.

---

## Chapter 19 experiment revision 1.1.0 - 2026-12-23

### Added
- [Chapter 19](Latex/CHAPTER19.md) follows the first out-of-order core
  through speculative execution, wider scheduling and a deeper pipeline.
  A worked register-map example and a delayed store/load trace connect
  recovery to architectural state.
- The physical-register and window experiments compare two and four
  lanes at 32 ROB entries, then change capacity and pipeline depth.
  They distinguish measured retirement and recovery from cell mapping
  and clock estimates. Proposed implementations are identified by exact
  commits. The pinned scalar release remains unchanged.

---

## Chapter 19 experiment revision 1.0.0 - 2026-12-22

### Changed
- [Chapter 19](Latex/CHAPTER19.md) now compares one through four in-order
  issue slots and the single-lane ReorderNyte design on 22 RV32I images.
  Worked schedules, a measured trace and exercises connect dependencies,
  retirement and clock period to throughput.
- Reproduced the original CoreMark and Dhrystone profiles. Replaced the
  unverified Embench cache figures with a new 19-program Embench-IoT 1.0
  build. Corrected the archived four-stream metric to cycles per event.
- Separated direct RTL measurements from cache replay and pre-layout
  estimates. The scalar snapshot remains at `textbook-rv32i-v1.0.0`.
  The experiment record identifies pending extensions by exact commit.

---

## [Unreleased] - 2026-09-27

### Changed
- **Control Hazard Elimination via Static BTFN and Dynamic Gshare Branch Prediction in Chapter 19**:
  - **Microarchitectural Analysis of Branch Bubbles (`BranchPredictor.scala`, Section 19.9)**: Addressed the fundamental architectural question regarding whether branches complete without bubbles. Demonstrated that in the baseline 4-stage pipeline, taken branches resolve in EX and incur an unavoidable 2-cycle branch penalty (2 bubbles) due to `if_id` and `id_ex` pipeline flushes, while not-taken branches incur 0 bubbles. In loop-intensive code where backward branches are taken $>95\%$ of the time, this imposes an artificial CPI floor of $\sim 1.25\text{--}1.35$.
  - **Static BTFN Predictor with Branch Target Buffer (`BranchPredictor.scala`)**: Designed a 32-entry Branch Target Buffer (BTB) in the IF stage. Combinationally predicts backward branches ($\text{Target} < \text{PC}$) and unconditional jumps (`JAL`) taken in the IF stage, redirecting the fetch PC immediately on cycle $t+1$. Eliminates pipeline bubbles on taken loop branches (0 bubbles).
  - **Dynamic Gshare Predictor (Scott McFarling, 1993)**: Implemented a two-level adaptive branch predictor hashing an 8-bit Global History Register (GHR) with branch $\text{PC}[9:2]$ ($\text{index} = \text{PC} \oplus \text{GHR}$) to index a Pattern History Table (PHT) of 256 2-bit saturating counters paired with the 32-entry BTB. Dynamically tracks correlated branches and avoids repeating mispredictions on loop termination.
  - **ASAP7 7nm FinFET Physical Logic Synthesis**:
    - Standalone BTFN synthesized to 11,269 cells, 1,888 DFFs, and $1,182.80\,\mu\text{m}^2$ ($661.7\,\text{ps}$, $1.51\,\text{GHz}$).
    - Standalone Gshare synthesized to 15,573 cells, 2,408 DFFs, and $1,593.19\,\mu\text{m}^2$ ($523.1\,\text{ps}$, $1.91\,\text{GHz}$).
    - Full-core synthesis in ASAP7 FinFET showed that branch prediction operates well within the IF stage timing budget, preserving clock frequencies ($576\text{--}579\,\text{MHz}$ for pure RV32I and $406\text{--}410\,\text{MHz}$ for RV32I_Zmmul).
  - **Benchmark Verification and Speedup (Table 19.14)**: Verified 100% signature matching across all official conformance tests.
    - **EEMBC CoreMark 1.0**: Cycles dropped from 1,160,199 (bypassing) to **981,463 cycles (BTFN, 1.12 CPI)** and **957,453 cycles (Gshare, 1.09 CPI)**. CoreMark score reached **766.3 CoreMarks** ($2.05\times$ speedup over single-cycle). Combined bypassing and Gshare eliminated **89.3% of all pipeline stalls** (saving 685,607 stalls).
    - **Dhrystone 2.1**: Cycles dropped from 19,958 to **15,806 cycles (1.14 CPI)**, pushing DMIPS to **528.2 DMIPS** ($1.96\times$ over single-cycle, $+26.2\%$ over bypassing).
    - **DSP Kernel (Soft Mul)**: CPI dropped from 1.35 to **1.05**, achieving **$2.14\times$ speedup** over single-cycle ($1.29\times$ over bypassing pipeline).
    - **DSP Kernel (Hard Mul with Pipelined Multiplier)**: CPI dropped from 1.24 to **1.05**, achieving **$2.89\times$ speedup** over single-cycle ($1.18\times$ over bypassing pipeline).
- **Single-Stream FIR/MAC Acceleration via Pipelined Multiplier Datapath, Intermediate Registers, and Forwarding in Chapter 19**:
  - **2-Stage Pipelined Multiplier Architecture (`PipelinedMultiplier.scala`, Section 19.8)**: Designed and implemented a modular 2-stage pipelined multiplier:
    - Stage 1 in EX (`PipelinedMultiplierStage1`): 17-partial-product Radix-4 Booth recoding and 6-level CSA compressor tree reducing to two 64-bit redundant vectors ($Sum$ and $Carry$) in carry-free fashion with delay $\approx 0.61\,\text{ns}$, well within the EX stage timing budget.
    - Intermediate Pipeline Registers (`ex_mem`): Synchronously latches intermediate vectors (`mulSum`, `mulCarry`, `mulOp`, `isMul`) into the inter-stage register, completely decoupling tree reduction from final addition.
    - Stage 2 in MEM/WB (`PipelinedMultiplierStage2`): 64-bit vector-merging adder computing final sum and slicing $[31:0]$ for `MUL` or $[63:32]$ for `MULH*`, requiring $\approx 0.52\,\text{ns}$.
  - **Zero-Stall Multiply-Accumulate (MAC) Forwarding**: Integrated with the distance-1 forwarding network. In canonical FIR/MAC loops (`mul t0, t1, t0` followed by `add a5, t0, a5`), `add` enters EX while `mul` enters MEM/WB without hazard stalls (`isLoadUse` = 0). Stage 2 produces `mulStage2Result` onto `exMemFwdData`, which is bypassed directly to ALU operand A in EX with **0 stall cycles**, sustaining an issue rate of **1 instruction entering the pipeline per clock cycle**!
  - **ASAP7 7nm FinFET Physical Synthesis**:
    - Standalone 2-stage pipelined multiplier synthesized to 6,891 cells, 127 DFFs, and $554.07\,\mu\text{m}^2$ with a maximum stage delay of $0.65\,\text{ns}$ ($3.3\times$ peak operation throughput over combinational Booth).
    - Full core `RiscvPipelined` with pipelined multiplier synthesized to 19,079 cells, 1,563 DFFs, and **1,729.57 $\mu$m$^2$ silicon area**—a **22.6% area reduction** ($-505.98\,\mu\text{m}^2$, saving 3,630 standard cells) over the unpipelined core ($2,235.55\,\mu\text{m}^2$) due to standard cell drive-strength optimization.
    - The operating clock period was restored from $2.462\,\text{ns}$ ($406.2\,\text{MHz}$) to **1.363 ns (733.7 MHz)**, delivering an immediate **+80.6% frequency boost**.
  - **Benchmark Verification and Speedup**:
    - Verified 100% pass across all 38 RV32I and 4 Zmmul official conformance tests.
    - On the DSP hardware multiply benchmark (804 instructions, 999 cycles), execution time dropped from $3,338.21\,\text{ns}$ (single-cycle) and $2,459.54\,\text{ns}$ (unpipelined core with bypassing) down to **1,361.64 ns (1.36 $\mu$s)**, achieving a **2.45x speedup** over single-cycle, **2.36x** over unforwarded pipeline, and **1.81x** over the unpipelined forwarded core.
- **Hardware Data Bypassing, ASAP7 7nm FinFET Synthesis, and CoreMark/Dhrystone Rerun in Chapter 19**:
  - **Hardware Implementation of Bypassing (`RiscvPipelined.scala`, Section 19.7)**: Implemented comprehensive data bypassing and forwarding across the 4-stage RV32I pipeline:
    - Distance-1 Forwarding (MEM/WB to EX): Forwarding from `ex_mem` to ALU operands (`opA`, `opB`), branch condition comparator, `jalr` target computation, and store data (`rs2Data`) whenever `ex_mem.regWrite` matches `id_ex.rs1/rs2`, supporting arithmetic results, `JAL/JALR` return addresses (`pc + 4`), `LUI` immediates, and `AUIPC` addresses.
    - Distance-2 Write-Through Bypass (WB to ID): Internal register file bypass forwarding committing writeback data (`wbData`) directly to ID stage operands (`rs1Val`, `rs2Val`) when `wbWen` matches `d.rs1/rs2`.
    - Revised Hazard Detection Unit: Eliminated all RAW hazard stalls for ALU-to-ALU dependencies (0 stall cycles). Retained only the single irreducible Load-Use Hazard (where an instruction in ID reads the destination of a memory load currently in EX), inserting exactly 1 stall cycle before forwarding the loaded data from MEM/WB into EX.
  - **Architectural Conformance Verification**: Achieved 100% pass rate across all 38 official RISC-V RV32I architectural test suites and all 4 Zmmul suites with exact Spike golden signature matching. The forwarded core completed the RV32I conformance suite in 103,268 cycles (a 38.8% cycle reduction over the unforwarded pipeline) and the Zmmul suite in 14,714 cycles (a 55.3% reduction).
  - **ASAP7 7nm FinFET Physical ASIC Synthesis**: Synthesized both unforwarded and forwarded cores using Yosys and ABC targeting predictive ASAP7 7nm FinFET standard cells (`asap7sc7p5t_28`, RVT, 0.70V, 25°C, $C_{\text{load}} = 2.0\,\text{fF}$):
    - Adding complete distance-1 and distance-2 bypassing networks requires only +390 standard cells (11,974 vs. 11,584 cells, +3.4%) and expands total core silicon area by **merely +2.7%** ($1,128.16\,\mu\text{m}^2 \to 1,158.95\,\mu\text{m}^2$, +30.79\,$\mu\text{m}^2$) with zero additional flip-flops (1,434 DFFs).
    - The standalone core critical path is $1.589\,\text{ns}$ ($629.2\,\text{MHz}$) vs. $1.362\,\text{ns}$ ($734.0\,\text{MHz}$) due to bypass multiplexer insertion on ALU operands.
  - **Benchmark Rerun and Empirical Speedup (Table 19.12)**: Re-executed CoreMark 1.0, Dhrystone 2.1, and DSP workloads on the forwarded core:
    - EEMBC CoreMark 1.0: Cycles dropped from 1,643,060 to **1,160,199 cycles** (slashing CPI from $1.88 \to 1.33$), eliminating **482,861 stall cycles** ($-62.9\%$). CoreMark execution time dropped from $2.24\,\text{ms}$ to **$1.58\,\text{ms}$** ($1.42\times$ over unforwarded, **$1.69\times$ over single-cycle**). Score increased from 446.1 to **632.4 CoreMarks** (0.862 CoreMark/MHz, a **+41.8% throughput surge**).
    - Dhrystone 2.1: Cycles dropped from 24,311 to **19,958 cycles** (CPI $1.76 \to 1.44$), eliminating **4,353 stall cycles** ($-41.5\%$). Execution time dropped from $33.14\,\mu\text{s}$ to **$27.20\,\mu\text{s}$** ($1.22\times$ over unforwarded, **$1.55\times$ over single-cycle**). Score increased from 343.4 to **418.5 DMIPS** (0.570 DMIPS/MHz, +21.9%).
    - DSP Kernel (Soft Mul): Cycles dropped from 12,575 to **8,774 cycles** (CPI $1.93 \to 1.35$), eliminating 3,801 stalls ($-62.7\%$), delivering a **$1.43\times$ speedup** over unforwarded ($1.66\times$ over single-cycle).
    - DSP Kernel (Hard Mul): Cycles dropped from 1,308 to **999 cycles** (CPI $1.63 \to 1.24$), eliminating 309 stalls ($-61.3\%$), delivering a **$1.31\times$ speedup** over unforwarded ($1.36\times$ over single-cycle).
    - Demonstrated that spending +2.7% silicon area eliminates $>60\%$ of all pipeline stalls and drives application throughput up by over 40%.
- **Physical Synthesis Realities: EDA Baseline Multipliers vs. Explicit Architectures in Chapter 15**:
  - **EDA Baseline Multiplier Mechanics (Section 15.3.6)**: Documented the internal EDA transformation of HDL multiplication expressions (`*` / `$mul`) in Yosys and Berkeley ABC. Proved that Yosys does not synthesize naive shift-and-add logic; the `alumacc` pass transforms operations into multiply-accumulate macro-cells (`$macc`), and `maccmap` decomposes `$macc` into a bit-slice carry-save compressor tree with a Brent-Kung parallel prefix vector-merging adder (`$lcu_brent_kung`), followed by ABC AIG cut-based delay rewriting. Revealed that supporting RISC-V `Zmmul` dynamic signedness caused Yosys to instantiate two complete 64-bit carry-save compressor trees behind an output multiplexer, explaining the 10,240 cell count and $1,083.36\,\mu\text{m}^2$ baseline area.
  - **Why Array Multipliers Synthesized to Lowest Delay ($1.968\,\text{ns}$)**: Demonstrated that single-gate 2-input AND partial product generation requires merely $\approx 15\,\text{ps}$ in ASAP7 7nm FinFET without recoding or multiplexing overhead, allowing ABC's AIG cut-based optimization to balance the flat multi-operand sum into a shallow reduction tree that reaches the vector-merging adder earlier than architectures with complex front-ends.
  - **The Radix-4 Booth Trade-Off**: Detailed the front-end recoding penalty (3-bit window decode, 5:1 multiplexing, negation logic = $\approx 150\text{--}200\,\text{ps}$) versus tree reduction savings (saving 2 carry-save levels = $\approx 80\,\text{ps}$). At 32 bits, the front-end penalty exceeds tree savings, making unpipelined Booth slightly slower ($2.160\,\text{ns}$ vs. $1.968\,\text{ns}$). However, Booth achieves a massive **57.1% area reduction** ($464.45\,\mu\text{m}^2$, lowest of all architectures) and eliminates routing congestion. Demonstrated that for 64-bit and 128-bit datapaths, logarithmic tree savings easily dominate the constant front-end penalty.
  - **Wallace Tree Limitations in Standard Cells**: Analyzed why explicit structural netlists of full adders restrict ABC Boolean optimization and how irregular, non-planar wiring creates routing congestion and parasitic wire RC delays in deep-submicron FinFET nodes ($2.089\,\text{ns}$).
  - **Redundant Binary Multipliers in Standard Cells vs. Custom DSP Silicon**: Explained why automated standard-cell synthesis penalizes RBM ($1,072.65\,\mu\text{m}^2$, $2.246\,\text{ns}$) due to dual-rail encoding and scattered standard-cell placement, contrasting this with custom DSP datapaths (e.g., the multithreaded Sandblaster DSP) where pitch-matched bit-slice tiling and modular H-tree interconnects provide deterministic wire lengths and noise immunity. Highlighted that DSP multiply-accumulate (MAC) loops accumulate directly in redundant binary format across cycles in constant $O(1)$ time, eliminating the final two's complement subtractor from the inner loop critical path.
- **High-Performance Multipliers in Chapter 15 and ASAP7 7nm FinFET Synthesis for Zmmul Acceleration in Chapter 19**:
  - **High-Performance Multiplier Architectures (Chapter 15, Section 15.3)**: Added a comprehensive section covering the fundamentals of 3-phase hardware multiplication (partial product generation, reduction, and final carry-propagate addition) across five distinct architectures:
    - Array Multiplier: 2D planar systolic array of carry-save cells with $O(N)$ propagation delay and $O(N^2)$ area.
    - Radix-4 Modified Booth Multiplier: Overlapping 3-bit window recoding with digit set $\{-2, -1, 0, +1, +2\}$, cutting the number of partial product rows in half from $N$ to $\lceil (N+1)/2 \rceil$ (32 bits to 17 rows) and slashing reduction hardware.
    - Wallace and Dadda Carry-Save Trees: Fast 3:2 and 2:2 compression trees reducing partial products in $O(\log N)$ logic depth, contrasting eager Wallace reduction with deferred Dadda compression, and analyzing deep-submicron interconnect routing congestion trade-offs.
    - Redundant Binary Multiplier (RBM): Formulated the Redundant Binary Signed-Digit (RBSD) representation with digit set $\{-1, 0, 1\}$ encoded as $(x^+, x^-)$, constant-time $O(1)$ carry-free Redundant Binary Adder (RBA) cells using adjacent lower digit condition testing ($p_{i-1} = (x_{i-1} + y_{i-1} > 0)$), and a balanced binary reduction tree ($2 \to 1$ at every node) of depth $\lceil \log_2 N \rceil = 5$. Highlighted its historical and practical prominence in high-performance digital signal processor (DSP) design (such as the Sandblaster DSP architecture), where strict layout modularity, predictable interconnect lengths, and uniform bit-slice pitch matching avoid the wiring chaos of Wallace trees.
  - **Chisel Implementation and Verification**: Implemented all multiplier topologies in Chisel 7.15.0 (`scabook.multipliers`), verified 100% functional correctness against comprehensive signed and unsigned arithmetic vectors (`MultiplierSuiteSpec.scala`), and generated clean SystemVerilog netlists (`generators.GenerateMultipliers`).
  - **ASAP7 7nm FinFET Physical ASIC Synthesis of Multipliers (Chapter 19, Section 19.5)**: Synthesized all five 32-bit multiplier architectures to gate-level netlists using Yosys and ABC targeting the predictive ASAP7 7nm FinFET standard cell library (`asap7sc7p5t_28`, RVT, $0.70\,\text{V}$, $25^\circ\text{C}$, Typical TT corner, $C_{\text{load}} = 2.0\,\text{fF}$):
    - Behavioral Multiplier (Baseline): 10,240 cells, $1,083.36\,\mu\text{m}^2$, $2,148.00\,\text{ps}$ ($2.148\,\text{ns}$), $0.466\,\text{GHz}$ (baseline).
    - Array Multiplier: 5,405 cells, $527.04\,\mu\text{m}^2$, **1,967.86 ps (1.968 ns)**, **0.508 GHz** ($-51.4\%$ area, **1.09x speedup**).
    - Radix-4 Modified Booth Multiplier: 5,590 cells, **464.45 $\mu$m$^2$ (Lowest Area!)**, $2,159.88\,\text{ps}$ ($2.160\,\text{ns}$), $0.463\,\text{GHz}$ (**-57.1% area**, $0.99\times$).
    - Wallace Tree Multiplier: 7,293 cells, $627.77\,\mu\text{m}^2$, $2,088.55\,\text{ps}$ ($2.089\,\text{ns}$), $0.479\,\text{GHz}$ ($-42.0\%$ area, $1.03\times$).
    - Redundant Binary Multiplier (RBM): 14,920 cells, $1,072.65\,\mu\text{m}^2$, $2,245.91\,\text{ps}$ ($2.246\,\text{ns}$), $0.445\,\text{GHz}$ ($-1.0\%$ area, $0.96\times$).
  - **Multiplier Selection, Chisel Integration, and Pipeline Balancing (Section 19.5)**: Selected the Radix-4 Booth Multiplier as the primary area-optimized multiplier for standard-cell cores (while noting RBM for regular DSP datapaths). Provided concise Chisel code showing only the multiplier invocation. Demonstrated how internally pipelining the multiplier into 4 balanced stages of $\approx 0.50\text{--}0.54\,\text{ns}$ resolves the Zmmul frequency collapse, enabling the processor to operate at the full **1.67 GHz** clock frequency ($2.27\times$ over the unoptimized baseline) while delivering single-cycle multiplier throughput.
- **Balancing the RV32I Pipeline: ASAP7 7nm FinFET Synthesis of High-Performance Adders and Selection (Chapters 15 & 19)**:
  - **Ripple-Carry Bottleneck Diagnosis**: Identified that the unoptimized 32-bit ripple-carry adder (RCA, $1.045\,\text{ns}$) in the baseline ALU has approximately $2\times$ the delay of any other pipeline stage ($T_{\text{fetch}} = 0.550\,\text{ns}$, $T_{\text{decode}} = 0.540\,\text{ns}$, $T_{\text{sram\_wb}} = 0.600\,\text{ns}$), acting as the primary constraint on processor clock frequency ($733.7\,\text{MHz}$).
  - **ASAP7 7nm FinFET Synthesis of Chapter 15 Adders**: Implemented in Chisel, verified with unit test suites, and synthesized 5 adder architectures from Chapter 15 to gate-level netlists mapped to ASAP7 7nm FinFET (`asap7sc7p5t_28`, RVT, $0.70\,\text{V}$, $25^\circ\text{C}$):
    - Ripple-Carry Adder (RCA): 106 cells, $13.91\,\mu\text{m}^2$, $1,045.43\,\text{ps}$ ($1.045\,\text{ns}$), $0.96\,\text{GHz}$ (baseline).
    - Carry Lookahead Adder (CLA): 122 cells, $12.98\,\mu\text{m}^2$, $987.99\,\text{ps}$ ($0.988\,\text{ns}$), $1.01\,\text{GHz}$ ($1.06\times$ speedup).
    - Brent-Kung Parallel Prefix Adder (BKA): 144 cells, $14.83\,\mu\text{m}^2$, $836.25\,\text{ps}$ ($0.836\,\text{ns}$), $1.20\,\text{GHz}$ ($1.25\times$ speedup).
    - Kogge-Stone Parallel Prefix Adder (KSA): 190 cells, $17.48\,\mu\text{m}^2$, $712.57\,\text{ps}$ ($0.713\,\text{ns}$), $1.40\,\text{GHz}$ ($1.47\times$ speedup).
    - Carry Select Adder (CSA): 190 cells, $18.01\,\mu\text{m}^2$, **519.83 ps (0.520 ns)**, **1.92 GHz** (**2.01x speedup**).
  - **Adder Selection and Pipeline Balancing (Section 19.4)**: Selected the Carry Select Adder as the optimal design for 32-bit standard cells, reducing adder delay by $50.3\%$ ($0.520\,\text{ns}$). Provided concise Chisel code illustrating only the adder invocation. Restored pipeline balance ($T_{\text{fetch}} = 0.550\,\text{ns}$, $T_{\text{decode}} = 0.540\,\text{ns}$, $T_{\text{execute}} \approx 0.600\,\text{ns}$, $T_{\text{sram\_wb}} = 0.600\,\text{ns}$), dropping the worst-case clock period to $0.600\,\text{ns}$ and unlocking an operating frequency of **1.67 GHz** ($+127.2\%$ frequency boost, $2.27\times$ over the unoptimized pipeline).
- **Chapter 16 Organization Refinements: Structural Hazards, Branch Prediction, Out-of-Order Frontiers, and Table Legibility**:
  - Dynamically linked the opening introductory reference in Section 16 to Chapter 15 (`\label{chap:perf_opt_logic}`) instead of Chapter 11.
  - Removed Section 16.2 "Architectural Insight" on barrel multithreading hazard elimination to prevent redundancy with Section 16.6 (`\label{sec:barrel_multithreading}`).
  - Relocated "Superscalar Structural Hazards and Execution Unit Replication" (formerly Section 16.3.1.2) to become the first subsection under Section 16.5 (`\label{sec:superscalar_structural_hazards}`), directly motivating execution unit replication and multi-issue resource contention.
  - Renamed Section 16.3.3.3 to "Branch Prediction", and streamlined subsection headings by removing "The Genesis of" before "Dynamic Branch Prediction (Late 1970s)" and "The Evolution to" before "Modern Adaptive Predictors (1990s)".
  - Added authoritative peer-reviewed *IEEE Micro*, *MICRO*, and *ISSCC* citations for out-of-order and superscalar processors referenced in Section 16.5: IBM POWER4 / PowerPC 970 (`tendler2002power4`), Intel P6 / Pentium Pro (`papworth1996tuning`), Intel Sandy Bridge (`rotem2012power`), AMD Zen (`singh2017zen`, `suggs2020zen2`), Berkeley BOOM (`celio2018boom`), and XiangShan (`xiangshan2022micro`).
  - Redesigned Table 16.7 without `\resizebox` scaling, using `tabularx` with `\footnotesize` wrapped columns, balanced margins, and a dedicated citation row for crisp, high-legibility comparison across four generations of dynamic execution architectures.
- **Chapter Sequence Alignment: Performance Optimized Architecture (Chapter 17) & ToyRISC Design (Chapter 18)**:
  - Reordered Performance Optimized Architecture to Chapter 17 (`Latex/04_17_Performance_Optimized_Architecture.tex`), positioning the complete three-tier optimization sequence (Digital Logic in Chapter 15 $\rightarrow$ Organization in Chapter 16 $\rightarrow$ Architecture in Chapter 17) directly ahead of practical processor design implementations.
  - Renamed and reordered the ToyRISC modular processor files to Chapter 18 (`Latex/04_18_0_ToyRISC.tex`, `Latex/04_18_1_ToyRISC_organization.tex`, `Latex/04_18_2_toyRISC_implementation.tex`, `Latex/04_18_3_ToyRISC_pipelined.tex`, `Latex/04_18_4_ToyRISC_forwarding.tex`, and `Latex/04_18_5_ToyRISC_verilog.tex`).
  - Verified that dynamic cross-references across Chapters 13, 16, 17, and 18 resolve cleanly to Chapter 17 (Performance Optimized Architecture) and Chapter 18 / Section 18.1 / Listing 18.1 / Table 18.1 (ToyRISC Design).
- **Front Matter: First Edition Preface Restoration and Second Edition Placeholder**:
  - Restored the original signed and dated First Edition preface (June 3rd, 2026) in both `Latex/00_main.tex` and `README.md`, preserving the historical toolchain note referencing Chisel 6.6.0 testing.
  - Added a placeholder for the Preface to the Second Edition in both `Latex/00_main.tex` and `README.md`, documenting the upgrade to Chisel 7.15.0 and Scala 2.13.18 (supported by CIRCT firtool 1.158.0 and `EphemeralSimulator`) along with explicit references to the BreadBoard Computer Zoo repository ([https://github.com/glossner/BBzoo](https://github.com/glossner/BBzoo)) and the KryptoNyte RISC-V processor family repository ([https://github.com/Ypologist/KryptoNyte](https://github.com/Ypologist/KryptoNyte)).
- **ToyRISC Architecture, Organization, and ISA Migration (Chapters 13 & 18)**:
  - Migrated non-redundant ToyRISC architecture, organization, loop-connected automata analysis, ISA specifications, opcode macro definitions (`A11_DEFINES.vh`), 28-instruction opcode Table 18.1, program execution trace Example 18.1, and single-cycle critical-path timing formulations from Section 13.5 into Chapter 18 (Section 18.1, `Latex/04_18_1_ToyRISC_organization.tex`).
  - Maintained Section 13.5 in `Latex/03_13_harvard_5-OS.tex` fully commented out in source, eliminating redundancy while preserving historical text.
  - Resolved all internal cross-references across Chapters 12, 13, 16, 17, and 18 (`sec:toyrisc_arch`, `tab:riscISA`, `lst:toyRISCdefines`, `exADD`, and `interrupt`) with zero undefined references.

### Fixed
- **Overleaf Git Import Compatibility**:
  - Removed git symbolic links from the repository (replacing the symlink with standard regular file `Latex/latexcad/latexcad.sty`) to ensure 100% compatibility with Overleaf's git import engine.
- **Mathematical Range Typography Standardization (Chapters 12 & 16)**:
  - Replaced 22 non-standard instances across Chapters 12 and 16 where the division symbol (`\div`) was erroneously used for numeric ranges (e.g., $1\,\text{TB} \div 30\,\text{TB}$, ROB sizes, PRF sizes, L2/L3 capacities) with proper LaTeX en-dashes (`\text{--}`), while strictly preserving genuine arithmetic division operators in Chapter 1.
- **Section 12.4 Cleanup**:
  - Removed redundant introductory paragraph (`\paragraph{Microarchitectural Optimization vs. Fundamental Architecture}`).

### Added
- **4-Stage Pipelined RV32I Baseline Implementation, Architectural Conformance, ASAP7 7nm FinFET Synthesis, and Benchmark Evaluation (Chapter 19)**:
  - Designed and implemented a 4-stage pipelined processor core (`RiscvPipelined.scala`, Section 19.2) for the base `RV32I` architecture in Chisel 7.15.0, partitioning execution into IF, ID, EX, and MEM/WB stages without cache hierarchies (direct memory access). Added configurable hardware multiplier parameterization (`enableZmmul: Boolean = false`).
  - Implemented an active Hazard Detection Unit enforcing a pure non-forwarding baseline where all RAW hazards stall until writeback commits in the MEM/WB stage (distance-1 RAW hazards stall 2 cycles, distance-2 RAW hazards stall 1 cycle; freezes `pcReg` and `if_id`, injects bubble into `id_ex`).
  - Evaluated branch and jump target resolution in the EX stage with pipeline flushing (2-cycle penalty on taken branches/jumps, 0-cycle penalty on fall-through).
  - Verified 100% pass rate across all 38 official RISC-V `RV32I` architectural test suites (168,638 simulation cycles) and all 4 official `Zmmul` test suites (32,892 cycles) with exact word-for-word golden signature matching against Spike golden references (`RiscvPipelinedConformanceSpec.scala`, Section 19.3).
  - Synthesized all processor cores and ALUs to the predictive ASAP7 7nm FinFET standard cell library (`asap7sc7p5t_28`, 7.5-track standard cells, RVT, $V_{dd} = 0.70\,\text{V}$, $25^\circ\text{C}$, Typical TT corner, $C_{\text{load}} = 2.0\,\text{fF}$) using Yosys and ABC:
    - Single-cycle `RV32I` core: 9,730 cells, 1,023 DFFs, $904.24\,\mu\text{m}^2$.
    - 4-stage pipelined `RV32I` core: 11,584 cells, 1,434 DFFs, $1,128.16\,\mu\text{m}^2$ (+24.8% area).
  - Modeled the 4 physical pipeline steps: Step 1 SRAM Fetch ($T_{\text{fetch}} = 0.550\,\text{ns}$), Step 2 Decode and Register Read ($T_{\text{decode}} = 0.540\,\text{ns}$), Step 3 Execute ($T_{\text{execute}} = 1.363\,\text{ns}$ pure RV32I, $2.462\,\text{ns}$ Zmmul), and Step 4 SRAM Data Memory and Write-Back ($T_{\text{sram\_wb}} = 0.600\,\text{ns}$).
    - Single-cycle FE clock period is the sum of all 4 steps: $T_{\text{clk, FE}} = 0.550 + 0.540 + 1.363 + 0.600 = \mathbf{3.053\,\text{ns}}$ ($327.5\,\text{MHz}$).
    - 4-stage pipelined clock period is the max of the 4 steps: $T_{\text{clk, pipe}} = \max(0.550, 0.540, 1.363, 0.600) = \mathbf{1.363\,\text{ns}}$ ($733.7\,\text{MHz}$).
    - Clock period delta $\Delta T = T_{\text{clk, FE}} - T_{\text{clk, pipe}} = \mathbf{1.690\,\text{ns}}$ ($-55.4\%$), providing a **2.240$\times$ frequency multiplier** (+124.0%).
  - Conducted microarchitectural multiplier case study (`Zmmul` extension, Section 19.4): standalone ALU synthesis showed that the unpipelined $32 \times 32$ multiplier logic array caused an **11.5$\times$ ALU area explosion** ($103.31\,\mu\text{m}^2 \to 1,186.67\,\mu\text{m}^2$) and an intrinsic delay of $2.148\,\text{ns}$ (+105.3% delay). When integrated monolithically into the EX stage, the EX stage delay expanded to $2.462\,\text{ns}$, causing a **frequency collapse** (pipelined core frequency dropped from $733.7\,\text{MHz}$ to $406.2\,\text{MHz}$, shrinking pipelining frequency gain to a modest +68.7%, $1.69\times$, compared to $2.24\times$ in pure RV32I). While hardware multiplication achieved an 8.1$\times$ dynamic instruction reduction on the DSP benchmark (804 vs. 6,511 instructions), the study demonstrated Amdahl's Law for clock periods and motivated multi-cycle or pipelined multiplier units.
  - Executed DSP kernels, Dhrystone 2.1 (20 iterations), and EEMBC CoreMark 1.0 (1 iteration, 2 KB data footprint, 874,891 dynamic instructions) bare-metal on both cores with 100% signature and CRC validation:
    - **DSP Kernel (Soft Mul)**: 6,511 insts, Single = 6,511 cyc (CPI 1.00), Pipe = 12,575 cyc (CPI 1.93, +93.1% stalls). $T_{\text{exec, FE}} = 19,878\,\text{ns}$, $T_{\text{exec, pipe}} = 17,140\,\text{ns}$. Speedup = **1.16$\times$**.
    - **DSP Kernel (Hard Mul)**: 804 insts, Single = 804 cyc (CPI 1.00), Pipe = 1,308 cyc (CPI 1.63, +62.7% stalls). $T_{\text{exec, FE}} = 3,338\,\text{ns}$, $T_{\text{exec, pipe}} = 3,220\,\text{ns}$. Speedup = **1.04$\times$**.
    - **Dhrystone 2.1**: 13,826 insts, Single = 13,826 cyc (CPI 1.00), Pipe = 24,311 cyc (CPI 1.76, +75.8% stalls). $T_{\text{exec, FE}} = 42,211\,\text{ns}$, $T_{\text{exec, pipe}} = 33,136\,\text{ns}$. Single: 0.824 DMIPS/MHz (269.9 DMIPS). Pipe: 0.468 DMIPS/MHz (343.4 DMIPS). Speedup = **1.27$\times$**.
    - **CoreMark 1.0**: 874,891 insts, Single = 874,891 cyc (CPI 1.00), Pipe = 1,643,060 cyc (CPI 1.88, +87.8% stalls). $T_{\text{exec, FE}} = 2,671,042\,\text{ns}$, $T_{\text{exec, pipe}} = 2,239,491\,\text{ns}$. Single: 1.143 CoreMark/MHz (374.3 CoreMarks). Pipe: 0.608 CoreMark/MHz (446.1 CoreMarks). Speedup = **1.19$\times$**.
  - Analyzed why the pipelined `RV32I` runs only a tiny bit faster ($1.04\times\text{--}1.27\times$) without forwarding: stage delay imbalance limits frequency scaling to $2.24\times$, sequential register overhead adds $\approx 55\,\text{ps}$ per stage boundary, and no-forwarding RAW hazard stalls expand CPI to $1.63\text{--}1.93$, devouring most of the $2.24\times$ frequency multiplier.
  - Formulated the architectural prerequisites of SPEC CPU (MMU with virtual memory paging, POSIX OS / Linux, multi-GB RAM, glibc), proving why SPEC CPU cannot run on bare-metal microcontroller cores and contrasting it with freestanding embedded suites (Dhrystone, CoreMark, Embench-IoT).
  - Formulated Problems 19.3, 19.5, and 19.6 with complete step-by-step mathematical solutions calculating no-forwarding stall penalties, ASAP7 silicon area and frequency trade-offs, CoreMark speedup decomposition under the 4-step pipeline delay model, and benchmark architectural requirements.
- **Early Stored-Program Computing Landmark Citations (Section 12.4)**:
  - Added authoritative historical citations in Section 12.4 (`Latex/03_12_von_neumann_4-OS.tex`) for early physical 4-OS implementations: Maurice V. Wilkes and William Renwick's Cambridge EDSAC (`wilkes1949edsac`, the first operational stored-program computer in regular service, utilizing mercury delay lines), the Moore School EDVAC (`vonNeumann1945`, `gluck1953edvac`), and the Princeton IAS machine designed by Arthur W. Burks, Herman H. Goldstine, and John von Neumann (`burks1946preliminary`, utilizing Williams-Kilburn cathode-ray tubes).
  - Explicitly cross-referenced downstream microarchitectural optimizations: cache memory (Section 16.7.3) and virtual memory paging/TLBs (Section 16.7.4).
- **Cache Architecture Consolidation (Chapters 13 & 16)**:
  - Removed redundant Section 13.3 ("Cache Memories") from Chapter 13 (`Latex/03_13_harvard_5-OS.tex`), consolidating comprehensive cache microarchitecture into Section 16.7.3 while citing Maurice Wilkes' 1965 slave memories (`wilkes1965slave`) and the IBM System/360 Model 85 (`liptay1968cache`).
- **ToyRISC Modular Organization (Chapters 13 & 17)**:
  - Commented out Section 13.5 ("ToyRISC Processor") in Chapter 13 to eliminate duplication with Chapter 17 (ToyRISC Design), preserving all original text and figures in source comments.
  - Added an introductory reference paragraph under "How an Instruction Set Architecture is Designed" directing readers to Chapter 17 (`\label{toyRiscDesign}`) and Chapter 16 (`\label{lect5}`).

## [Unreleased] - 2026-09-26

### Fixed
- **Terminology and Historical Attribution Alignment (Chapters 12 & 13)**:
  - Corrected "four-organ system" to "fourth-order system" (4-OS) and "Memory Organ" to "Memory" in Section 12.4 (`Latex/03_12_von_neumann_4-OS.tex`).
  - Verified and eliminated all obsolete "organ" terminology across the entire textbook codebase.
  - Harmonized the Section 12.4 stored-program writeup with co-author Stefan Gheorghe's historical attribution in Section 13.4.2 (`Latex/03_13_harvard_5-OS.tex`), explicitly recognizing the collaborative EDVAC work of the Moore School team (J. Presper Eckert, John Mauchly, Arthur Burks, Herman Goldstine, and John von Neumann) based on Alan Turing's mathematical model.
- **Bibliographic Citation Standardization (Chapters 15, 16, & 18)**:
  - Standardized citations across Chapters 15, 16, and 18 to appear as parenthetical references at the end of sentences using `\cite{...}` (leveraging the document's `\let\cite\citep` macro definition), rendering consistent `(Author, Year)` parenthetical citations throughout the text.
- **Chisel Listing Splitting & Layout (Chapters 9 & 10)**:
  - Eliminated listing splitting across page turns for all Chisel listings in Chapters 9 and 10 (`SRAM.scala`, `PipelinedSRAM.scala`, `RegFile2R1WVec.scala`, `RegFile2R1WSRAM.scala`, `RiscvRegFile.scala`, `LanguageRecognizer.scala`, `GCD.scala`, `ProgramCounter.scala`, and `RALU.scala`), ensuring unbroken, contiguous single-page presentation.
  - Corrected Listing 9.6 to properly include `PipelinedSRAM.scala` (with `RegNext`) instead of replicating `SRAM.scala`.
  - Fixed `ProgramCounter.scala` truncation in `02_10_automata_2-OS.tex`, restoring full display from line 1.
  - Fixed all-red syntax highlighting on `LanguageRecognizer.scala` caused by quote parsing in LaTeX listings.
  - Refactored `RALU.scala` ALU multiplexing from `switch` to `MuxCase`, conforming with textbook architectural guidelines.

### Added
- **Instruction Compounding (SCISM) and Modern Superscalar Dispatch Frontiers (Chapter 16)**:
  - **SCISM (Section 16.5.6)**: Documented Stamatis Vassiliadis, Bart Blaner, and Richard J. Eickemeyer's Scalable Compound Instruction Set Machine (SCISM, IBM 1994) and Compound ALU (CALU, 1993), addressing the quadratic $O(W^2)$ comparator bottleneck of wide superscalar issue by pre-grouping independent instructions into compound instructions without runtime interlocks, and folding branches out of the instruction queue.
  - **Macro-Op and Micro-Op Fusion (Section 16.5.7)**: Detailed the commercial evolution of compounding across Intel Core (Gochman et al., 2006), AMD Zen, Apple Silicon, ARM, and RISC-V (`lui`+`addi`, `auipc`+`jalr`, and indexed load/stores), merging adjacent instructions in decode to save ROB entries and issue bandwidth.
  - **Zero-Cycle Move Elimination (Section 16.5.7)**: Analyzed register renaming optimizations (Jourdan et al., 1999) that handle register-to-register moves entirely within the Register Alias Table (RAT) without allocating ALU execution cycles or reservation stations (0 issue slots, 0 ALU latency).
  - **Unified Physical Register File (PRF) Architecture vs. Data-Carrying ROB (Section 16.5.7)**: Contrasted classic P6 data-carrying ROBs (limited to 32--40 entries by data wiring and multiplexer overhead) with decoupled Unified PRF architectures (MIPS R10000, DEC Alpha 21264, Intel Sandy Bridge/Golden Cove, AMD Zen, Apple M-Series) where the ROB holds only tags and status while data lives in a 128--640+ entry centralized PRF.
  - **Speculative Memory Disambiguation & Store Sets (Section 16.5.7)**: Covered Load/Store Queues (LSQ), store-to-load forwarding, and speculative memory dependence prediction (Moshovos et al., 1997; Chrysos & Emer, 1998) with order violation replay recovery.
  - **Evolution of Dynamic Execution Comparison (Table 16.7)**: Expanded the comparative summary table to contrast Scoreboard (1964), Tomasulo (1967), Tomasulo + Circular ROB (1988), and Modern PRF + Fused OoO across 12 microarchitectural dimensions.
- **Storage Systems Restructuring and Memory Hierarchy Optimization (Chapters 12 & 16)**:
  - **Chapter 12 (`Latex/03_12_von_neumann_4-OS.tex`)**: Refactored Section 12.4 from "Memory Management" to "Storage Systems: Primary and Secondary Memory". Framed memory in the context of von Neumann's 4-OS abstract model (a single, uniform address space for instructions and data), noting that early implementations (EDVAC, Princeton IAS) had no caches, TLBs, or paging. Retained the conceptual memory hierarchy pyramid (Figure 12.6, `\label{memhier}`) and covered Primary Memory (SRAM vs DRAM, 1T-1C capacitive storage, dynamic refreshing, destructive reads and precharge) and Secondary/Auxiliary Storage (HDDs with platters/seek/rotational mechanics, SSDs with NAND flash/FTL/wear-leveling/NVMe, Optical Discs, and Magnetic Tape). Emphasized that caching and virtual memory are performance optimizations, deferring their microarchitectural analysis to Section 16.7. Streamlined Section 12.5 to focus on Input/Output (I/O) Architecture (Buses, DMA, and Peripheral/Functional I/O Devices) and retained the DMA SystemVerilog problem as the primary problem in Chapter 12.
  - **Chapter 16 (`Latex/04_16_Performance_Optimized_Organization.tex`)**: Added Section 16.7 ("Memory Hierarchy and Cache Optimization"):
    - Section 16.7.1 (*The Processor-Memory Performance Gap and the Memory Wall*): Integrated an updated, vectorized TikZ performance gap chart (Figure 16.7) spanning 1980 through 2024+, citing Hennessy & Patterson, Wm. A. Wulf and Sally A. McKee, Patterson et al., Karl Rupp, and Amir Gholami et al. on the AI Memory Wall. Traced single-thread CPU performance ($52\%$/year to 2004, slowing to $3.5\%$/year post-Dennard, $\sim 3{,}500\times$), DRAM latency improvement ($7\%$/year, flattening at $40\text{--}50\,\text{ns}$ for DDR4/DDR5, $>600\times$ gap), DRAM bandwidth, and aggregate accelerator throughput ($>100{,}000\times$).
    - Section 16.7.2 (*The Locality Principle*): Analyzed temporal and spatial locality in software execution (`\label{locprinc}`).
    - Section 16.7.3 (*Cache Memory Microarchitecture*): Detailed cache address decomposition into Tag, Index, and Block Offset fields; placement policies (direct-mapped, set-associative, fully associative); replacement policies (LRU, Pseudo-LRU, Random); write policies (write-through with write buffers vs write-back with dirty bits; write-allocate vs no-write-allocate); Mark D. Hill's 3 Cs model of cache misses (Compulsory, Capacity, Conflict, and multiprocessor Coherence misses); and multi-level Average Memory Access Time (AMAT) formulations.
    - Section 16.7.4 (*Virtual Memory and Associative CAM-Based TLBs*): Covered virtual page translation, page tables, and demand paging (`\label{lb:vmm}`, Figure 16.14). Contrasted flat RAM-based page translation ($O(n \times (\log m + \log n))$ area, $(m/n)\%$ utilization) with associative Content-Addressable Memory (CAM) Translation Lookaside Buffers ($O(m \times (\log m + \log n))$ area), proving an area reduction factor in $O(n/m)$. Provided a structural comparison table between hardware caches and virtual memory paging.
    - Section 16.8 (*Analytical Practice Problems*): Relocated the CAM-based page translator design problem from Chapter 12 to Section 16.8 (Problem 16.8) with a complete mathematical solution demonstrating a $352\times$ memory savings, and added Problem 16.9 analyzing multi-level cache AMAT, tag/index/offset bit breakdowns, and pipeline CPI degradation under memory stalls.
- **Performance Optimized Architecture: Domain-Specific Architectures and Accelerators (Chapter 18)**:
  - Authored a comprehensive new chapter (`Latex/04_18_Performance_Optimized_Architecture.tex`) exploring architectural paradigm shifts beyond the ILP wall, structured around Domain-Specific Architectures (DSAs) and modular RISC-V extensions.
  - Section 18.1 (*The Post-ILP Era and the Rise of DSAs*): Analyzed physical limits (breakdown of Dennard scaling, Power Wall, ILP Wall, and Memory Wall), dark silicon, the 80--90% von Neumann control overhead of out-of-order superscalar cores, Amdahl's Law for accelerators, and the modular RISC-V extension framework (`F`, `D`, `V`, `P`, `Zfh`, and `RV-M`).
  - Section 18.2 (*High-Performance Computing and Floating-Point Architecture*): Examined IEEE 754 arithmetic compliance, dynamic rounding modes, accrued exception flags, the RISC-V floating-point register file (`f0`--`f31`) with full writable `f0` and NaN-boxing, `fcsr` status register, FMA units, and pipelined floating-point datapaths.
  - Section 18.3 (*Vector Processing and Data-Level Parallelism*): Contrasted packed SIMD with Cray-style scalable vectors, detailed the RISC-V Vector (RVV) extension architecture (`VLEN`, `ELEN`, `SEW`, `LMUL`), dynamic configuration via `vsetvli`, vector stripmining assembly loops, multi-lane execution datapaths, and memory access modes (unit-stride, strided, indexed gather/scatter).
  - Section 18.4 (*Graphics Processing Units (GPUs) and Massively Parallel SIMT*): Analyzed Single Instruction, Multiple Threads (SIMT) vs SIMD, warp/wavefront execution, zero-overhead multithreaded warp schedulers for latency hiding, branch divergence management via active masks and divergence stacks, and open-source RISC-V SIMT GPGPU architectures (Vortex).
  - Section 18.5 (*Digital Signal Processors (DSPs) and Embedded Compute*): Explored FIR/FFT computational kernels, fixed-point $Q$-format arithmetic with saturation and guard bits, dual-memory Harvard architectures (X/Y memories), dedicated Address Generation Units (AGUs) for circular modulo and bit-reversed addressing, and the RISC-V packed-SIMD `P` extension.
  - Section 18.6 (*Tensor and Matrix Processors for Artificial Intelligence*): Analyzed GEMM computational kernels, arithmetic intensity and the roofline model, 2D systolic array architectures with weight-stationary dataflows (Google TPU), sub-word low-precision numerics (INT8, FP8, BF16), and the emerging RISC-V Matrix (`RV-M`) extension.
  - Section 18.7 (*Comparative Synthesis of DSAs*): Cross-cutting comparative synthesis (Table 18.3) contrasting CPUs, Vectors, GPUs, DSPs, and TPUs across instruction bandwidth, control overhead, memory organization, and peak energy efficiency.
- **Hardware Multithreading: Exploiting Thread-Level Parallelism (Chapter 16)**:
  - Expanded Chapter 16 (`Latex/04_16_Performance_Optimized_Organization.tex`) with Section 16.6 on hardware multithreading.
  - Contrasted single-threaded horizontal and vertical issue slot waste with multithreaded slot utilization (Figure 16.12).
  - Detailed taxonomy of fine-grained/interleaved (barrel) multithreading (citing Burton Smith on the Denelcor HEP, 1978), coarse-grained (blocked) multithreading, and Simultaneous Multithreading (SMT) (citing Dean Tullsen, Susan Eggers, and Henry Levy, ISCA 1995).
  - Analyzed microarchitectural resource sharing trade-offs between statically partitioned and dynamically shared hardware structures.
  - Examined architectural touchpoints: hardware thread IDs (`mhartid`), atomic memory operations (`LR`/`SC`, AMOs in RISC-V `A` extension), memory fences (`FENCE`, `FENCE.I`), and memory consistency models (RVWMO vs TSO).
- **Textbook Chapter Structure & Downstream Renumbering**:
  - Renamed `Latex/04_18_1_RISCV.tex` to `Latex/04_19_1_RISCV.tex` (Chapter 19: The RISC-V Processor).
  - Renamed `Latex/04_18_2_RISCV_pipelined.tex` to `Latex/04_19_2_RISCV_pipelined.tex`.
  - Updated `Latex/00_main.tex` inclusion order, aligning Chapter 20 naturally with `04_20_pRISC_heterogeneous.tex`.
- **Performance Optimized Organization: Pipelining and ILP (Chapter 16)**:
  - Renamed `Latex/04_16_ILP.tex` to `Latex/04_16_Performance_Optimized_Organization.tex` and updated master inclusion in `Latex/00_main.tex`.
  - Added introductory pedagogical bridge connecting gate-level logic optimizations (Chapter 15) to microarchitectural system organization (Chapter 16).
  - Formalized processor performance equations ($\text{Execution Time} = \text{IC} \times \text{CPI} \times T_{clock}$), pipeline CPI degradation under stalls, and speedup formulas.
  - Detailed barrel multithreading microarchitectural principles, explaining how $N = 4$ round-robin interleaved threads across the $k = 4$ stage toyRISC pipeline structurally guarantee zero hazards without stalls or forwarding multiplexers.
  - Authored Section 16.3.1 analyzing structural hazards and mandatory hardware replication (dedicated PC incrementer in IF vs ALU, Harvard memory ports, multi-ported register files, superscalar ALU/AGU replication), with clean subsubsection header formatting.
  - Allowed Figures 16.1, 16.2, and 16.3 to float with `[htbp]`, relocated Figure 16.2 outside the 4-stage description list, and repositioned Figure 16.3 adjacent to textual analysis to eliminate page gaps and excess whitespace.
  - Integrated Table 16.3 and Boolean equations for ALU operand forwarding controls, establishing the essential priority rule for back-to-back hazards.
  - Authored Subsection 16.3.3 framing the emergence of branch prediction when instruction prefetching, pipelining, and lookahead decoupled fetch from execution, documenting the first hardware implementation in the IBM 7030 (Stretch) supercomputer (Buchholz 1962), crediting Richard T. Blosk's Instruction Unit (1960) and Richard S. Ballance, John Cocke, and Harwood G. Kolsky's Look-Ahead Unit (1962) for static "predict untaken" and speculative rollback, and detailing the independent invention of dynamic 2-bit branch prediction by Tom McWilliams and Curt Widdoes on the S-1 supercomputer at LLNL (1977/1979) and James E. Smith at CDC and UW-Madison (1981, 1983).
  - Corrected 2-bit counter description to a 4-state automaton and added step-by-step trace Table 16.5 comparing 1-bit vs 2-bit dynamic branch predictors on loops, illustrating the elimination of the loop re-entry misprediction penalty ($(N-1)/N$ vs $(N-2)/N$).
  - Authored coverage of dynamic branch prediction foundations citing J. E. Smith (1981) and Lee & A. J. Smith (1984), and added Subsection 16.3.4 crediting Tse-Yu Yeh and Yale N. Patt (1991, 1992) for two-level adaptive branch prediction, Yale Patt's HPS speculative architecture (1985), GHR/BHR and PHT taxonomy, and Scott McFarling's gshare and tournament combining predictors (1993).
  - Authored Section 16.5 expansions on dynamic scheduling with full bibliographic citations: Seymour Cray and James E. Thornton's CDC 6600 Scoreboard (4 stages, stalls on WAR/WAW), Robert M. Tomasulo's IBM 360/91 algorithm (3 stages, distributed reservation stations, dynamic register renaming, CDB broadcast), and James E. Smith and Andrew R. Pleszkun's Reorder Buffer (ROB) supporting precise interrupts and in-order retirement with speculative branch recovery, along with 3-generation comparison Table 16.6.
  - Added analytical Problems 16.5 (Pipeline Speedup and Imbalance Analysis), 16.6 (Forwarding Unit Hazard Equations and Priority), and 16.7 (Branch Predictor Performance and CPI Penalty) complete with step-by-step worked mathematical solutions.
- **The RISC-V Processor: Architecture, Implementation, and Verification (Chapter 18)**:
  - Authored and integrated Chapter 18 (`04_18_1_RISCV.tex`) into Part IV ("Practical Designs") of the textbook, alongside empty placeholder `04_18_2_RISCV_pipelined.tex` in `Latex/00_main.tex`.
  - Detailed the RISC-V RV32I base integer ISA with the `Zmmul` hardware multiplication extension, the Harvard 5-OS hardware composition and 5-function Fetch-Execute microarchitecture, and pure Chisel/Scala verification methodology using `EphemeralSimulator`.
  - Documented 100% pass verification results across all 42 official RISC-V architectural test suites (`riscv-arch-test`) with bit-exact signature matches against Spike golden reference models and updated test results table formatting to fit margins cleanly.
  - Streamlined Chapter 13 (`03_13_harvard_5-OS.tex`) by replacing redundant inline Chisel core listings with a clean cross-reference to Chapter 18.
- **Modular RV32I_Zmmul Architecture & Datapath Elements (Chapters 8, 9, & 10)**:
  - Implemented `RiscvConstants.scala`: Defined standard RV32I opcodes (`RiscvOpcodes`), direct-wire 5-bit ALU control codes (`AluOp`), object-oriented instruction view (`RiscvFields`), and typed interconnect bundles (`DecodedControl`, `DecodedInstruction`).
  - Implemented `RiscvDecoder.scala`: Synthesizable RV32I_Zmmul instruction decoder with zero gate-delay direct-wire opcode routing (`aluOp = {inst[25], inst[30], inst[14:12]}`) for R-type instructions and full control signal generation. Verified with `RiscvDecoderTest.scala`.
  - Implemented `RiscvImmGen.scala`: Dedicated sign-extending immediate generator for I, S, B, U, and J instruction formats. Verified with `RiscvImmGenTest.scala`.
  - Implemented `RiscvALU.scala`: 32-bit RV32I_Zmmul ALU implementing all 10 base integer operations and 4 multiplication operations with comparison flags (`zero`, `lessThan`, `lessThanU`) via `MuxCase`. Verified with `RiscvALUTest.scala`.
  - Implemented `RiscvDataMemory.scala`: Byte-addressable synchronous data RAM utilizing `SyncReadMem` with byte write enables (`SB`, `SH`, `SW`) without `switch` statements, and load sign/zero extension (`LB`, `LH`, `LW`, `LBU`, `LHU`). Verified with `RiscvDataMemoryTest.scala`.
  - Enhanced `ProgramCounter.scala`: Added sequential link output port `pcPlus4` for JAL/JALR return address capture without datapath adder duplication.
  - Refactored `RALU.scala`: Modularly integrated `RiscvRegFile` and `RiscvALU` with direct-wire control and named bundle wiring. Verified with `RALUTest.scala`.
  - Updated LaTeX chapters `02_08_combinational_circuits_0-OS.tex`, `02_09_memory_circuits_1-OS.tex`, `02_10_automata_2-OS.tex`, and `A99_Code_Listings.tex` with single-page unbroken listings.
- **Phase 1 RISC-V Hardware Bridge & Automata (Chapters 9 & 10)**:
  - Implemented `RiscvRegFile.scala` (32-register × 32-bit RV32 register file with hardwired `x0 === 0.U`) and unit test suite `RiscvRegFileTest.scala`.
  - Implemented `LanguageRecognizer.scala` (type-safe Mealy FSM for regular language $a^+ b^+$ with `ChiselEnum`) and unit test suite `LanguageRecognizerTest.scala`.
  - Implemented `ProgramCounter.scala` (RV32 instruction sequencer supporting Plus4, Branch, JALR with LSB zeroing, and Stall) and unit test suite `ProgramCounterTest.scala`.
  - Implemented `RALU.scala` (2-OS execution engine loop coupling register file, ALU, immediate mux, and write-back) and unit test suite `RALUTest.scala`.
  - Updated `Latex/02_09_memory_circuits_1-OS.tex` and `Latex/02_10_automata_2-OS.tex` with dual-language switches (`verilogversion` and `chiselversion`), ensuring clean single-language and dual-target PDF generation.
  - Added new memory and automata code listings to `Latex/A99_Code_Listings.tex`.
- **Comprehensive Subject Index & Glossary**:
  - Expanded index into a 490-entry Subject Index and Glossary covering mathematical foundations, OS abstraction levels (0-OS through N-OS), microarchitectures, and hardware description languages.
  - Implemented hierarchical sub-entries (`!`), architectural definition glosses (`term: definition`), cross-references (`|see`), and historical biographical entries.
  - Added custom MakeIndex style file `Latex/index_style.ist` supporting alphabetical division headers and compact column alignment.
  - Added robust cross-platform font detection in `Latex/00_main.tex` falling back to Liberation Serif when Times New Roman is not installed.
- **Performance Optimized Digital Logic (Chapter 15)**:
  - Formulated analytical Generate/Propagate equations, unrolled CLA carry recurrences, 3:2 compressor logic, and associative prefix operator logic.
  - Added architectural comparison table for high-performance adders (RCA, CLA, CSA, Kogge-Stone, Brent-Kung).
  - Integrated Chisel code listings for combinational register files (`RegFile2R1WVec.scala`) and multi-banked register files (`RegFile.scala`).
  - Added detailed sequential timing closure analysis contrasting Mealy and Moore machine critical path constraints and glitch sensitivity.
  - Added index markers across all major topics in Chapter 4.15.
- **LaTeX Changelog**:
  - Added `Latex/changelog.tex` documenting changes since the First Edition PDF release by topic.
  - Included `changelog.tex` in `Latex/00_main.tex` front matter.

### Changed
- **Chapter 15 Code Formatting & Structure**:
  - Standardized code snippets to `chiselcode` environments, eliminating math-mode code blocks.
  - Unified fragmented adder sections into a cohesive `High-Performance Adders` section.
  - Fixed raw markdown artifacts and punctuation errors in register file descriptions.
- **LaTeX Chisel & Testing Modernization**:
  - Updated Chisel version reference regarding `switch` deprecation in `Latex/02_08_combinational_circuits_0-OS.tex`.
  - Added Scala 2.13.18 version specification alongside Chisel 7.15.0 in `Latex/00_main.tex`.
  - Updated testing framework documentation from legacy `ChiselTest` to `EphemeralSimulator` in `Latex/A01_1_Chisel.tex` and `Latex/A01_3_Chisel_vs_System_Verilog.tex`.
  - Corrected `RTL/Chisel/` path, `build.sbt` listing caption, and updated `sbt test` terminal transcript in `Latex/A01_1a_Install.tex`.
- **Chisel & Scala Version Upgrade**:
  - Upgraded `chiselVersion` to `7.15.0` and `scalaVersion` to `2.13.18` in `RTL/Chisel/build.sbt`.
  - Updated `chisel-plugin` compiler plugin cross-version resolution for Scala 2.13.18.
- **Documentation**:
  - Updated Chisel version references to 7.15.0 in `README.md` and `Latex/00_main.tex`.

### Fixed
- **Simulation Testbench Compatibility**:
  - Updated `RTL/Chisel/src/test/scala/scabook/waveFormGeneratorSpec.scala` with an initial reset pulse to ensure registers start in their reset state under Chisel 7's randomized simulation.
  - Updated `RTL/Chisel/src/test/scala/scabook/memory/RegFileMT2R1WSRAMTest.scala` to preload thread 1 register 1 to 0 during preload, ensuring multi-threaded SRAM register isolation verification passes reliably.
- **Build & Artifact Cleanup**:
  - Added `filelist.f` and `verification/` to `.gitignore` for CIRCT firtool 1.158.0 verification layer emissions.
  - Re-emitted `RTL/Chisel/GCD.sv` and `RTL/Chisel/generated_verilog_annotated/WaveFormGenerator.sv` with the updated firtool backend.
