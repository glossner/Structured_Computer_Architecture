> **Question:** *Can we have a procedure that, receiving a program and the data it processes, decides if the program will stop executing in a finite time?*  

This (halting) problem was formulated in computational terms in 1936 by Alonzo Church, Stephen Kleene, Emil Post, and Alan Turing as a reaction to the incompleteness theorem published by Kurt Gödel in 1931.

> **Answer**: *No!*

And thus, the most important negative result in the history of mathematics underpins the science of computation.


---
# Preface to the Second Edition

*[Placeholder for Preface to the Second Edition]*

**Second Edition Toolchain Updates & Architectural Repositories:**
- **Chisel & Scala Versions**: Hardware designs and verification testbenches have been upgraded to **Chisel 7.15.0** and **Scala 2.13.18** (compiled with CIRCT firtool 1.158.0 and verified using `EphemeralSimulator`).
- **Computer Zoo**: Reference and integration with the BreadBoard Computer Zoo repository: [https://github.com/glossner/BBzoo](https://github.com/glossner/BBzoo)
- **KryptoNyte**: Chapter 19's RISC-V teaching cores are pinned to [textbook-rv32i-v1.0.0](https://github.com/Ypologist/KryptoNyte/releases/tag/textbook-rv32i-v1.0.0). This repository keeps byte-for-byte copies at the original listing paths so the book builds offline and in Overleaf. Change these cores upstream first; verify the local release snapshot with `python3 RTL/Chisel/scripts/check_kryptonyte_snapshot.py`. Use `--upstream /path/to/KryptoNyte` to also compare against a local clone of the tagged release.

---
# Preface to the First Edition

This textbook arose from an introductory course on Computer Architecture taught at Rivier University in the Fall of 2024. 

Unlike other Computer Architecture textbooks, this book approaches the subject from a Computer Science theoretical perspective. Using an ordered approach, we start with the most basic 0-order computing system - one with stateless operations. We then describe computing systems in terms of their feedback loop orders progressing order-by-order (Stefan, 2024). Table 1 shows the progression of computing systems feedback loops.

## Orders of Computing Systems

| **Order**               | **Definition**                            | **Components**                                     | **Example**                                    |
|--------------------------|-------------------------------------------|---------------------------------------------------|-----------------------------------------------|
| 0-Order                 | No-loop combinational circuits.           | Logic gates (AND, OR, NOT, ROM).                  | Multiplexer, adder, ALU.                      |
| 1st-Order               | One-loop memory circuits                  | Latches, FFs, registers, RAM, SRAM.              | D flip-flop, Register file                    |
| 2nd-Order               | Two-loop automata circuits.               | Mealy, Moore automaton                           | FSMs, Counters, ALUs with register files.     |
| 3rd-Order               | Three-loops processing units.             | ALU, control units, registers.                   | Simple microprocessor, e.g., CPU.             |
| 4th-Order               | Four-loop computer with one memory        | Program and Data in single memory.               | von Neumann abstract model computer.          |
| 5th-Order               | Five-loop computer with two memories.     | Separate Program and Data memories.              | Harvard abstract model computer.             |
| nth-Order High-Order 0  | N-loop, no global loop many-cell systems. | Controller, Map Array                            | Map Parallel Accelerator                      |
| 1st Global Loop | N-loop & 1st global loop many-cell systems.| Controller, Map Array, Reduce loop               | MapReduce Parallel Accelerator                |
| 2nd Global Loop | N-loop & 2nd global loop many-cell systems.| Controller, Map Array, Reduce loop, Scan loop    | MapScanReduce Parallel Accelerator            |


*Table 1: Orders of Computing Systems*

Part I of this book provides a mathematical foundation for the number systems used in computing systems. Part II covers orders 0 through 3 - basic combinational logic through a processor. Part III covers the theory and implementation of computing, including parallel heterogeneous systems. Part IV refers to practical aspects related to the design of frequently used combinational circuits, the design of processors, and the use of heterogeneous computing systems.

This book also differs from one that deals with digital systems in that it pays attention only to those digital systems that contribute directly to the simplest structures that allow the enunciation of general principles related to the architecture of computing systems. A minimal path has been identified through the exceptionally large set of digital structures that leads to the generic computing structures that allowed us to achieve the proposed target.

In our opinion, an advantage of the order-based approach is that it roughly follows the historical and structural development of computing systems. We also ground these developments in the theoretical models that provided for their development. 

Although we write primarily for our students, we have both industry experience and have shipped multiple machines in volume. The code we provide bridges the gap between theoretical models and commercial implementations. The code starts very simple using behavioral constructs but progresses towards code that can be used in commercial machines. Over time, it is our hope that these examples continue to expand.

The descriptions of the structures and the simulation of their behavior are written in both SystemVerilog and Chisel HDL. The Chisel code has unit tests and has been tested using Chisel 6.6.0. Some of the SystemVerilog code has unit tests. All SystemVerilog codes have been validated using the AMD/Xilinx Vivado Design Suite. It should also be executed using online tools such as EDA
Playground.

Because this book’s code is executable, it should not contain any syntax errors. The same files used for design descriptions are directly imported into the book.

This preliminary release we know is quite rough. However, it will become polished with time. The best way to help this effort is to send pull requests to https://github.com/glossner/Structured_Computer_Architecture.

John Glossner and Gheorghe M. Ștefan  
June 3rd, 2026



---
# Copyright

All text content is copyright © 2025-2026 CC-BY-NC-ND 4.0 by John Glossner and Gheorghe M. Ştefan 
licensed under a Creative Commons Attribution-NonCommercial-NoDerivatives 4.0 International License
(CC BY-NC-ND 4.0). https://creativecommons.org/licenses/by-nc-nd/4.0/deed.en

Upon our deaths, the text copyright shall convert to © 2025-2026 by John Glossner and Gheorghe M. Ştefan
licensed under a Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License
(CC BY-NC-SA 4.0)[https://creativecommons.org/licenses/by-nc-sa/4.0/deed.en].

Some portions of this document contain edited text originally generated by ChatGPT.

---

## Code License

### Chisel (Scala) Code License - Solderpad Hardware Licence v2.1
Chisel Scala code is licensed under the Solderpad Hardware License v2.1. See https://solderpad.org/licenses/SHL-2.1/ for details.

### Hand Written Verilog Code License - CERN-OHL-S v2
Hand-written SystemVerilog and Verilog code is licensed under [CERN-OHL-S v2](https://cern.ch/cern-ohl). See the link for details.
