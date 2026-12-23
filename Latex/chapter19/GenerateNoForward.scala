// Licensed under the Solderpad Hardware License v 2.1
// Match RTL/Chisel/generators/GenerateRiscvCores.scala and the no-forwarding
// run in RiscvBenchmarkSpec.scala. This launcher adds no processor logic.
package generators

import circt.stage.ChiselStage
import scabook.riscv.RiscvPipelined

object GenerateNoForward extends App {
  ChiselStage.emitSystemVerilogFile(
    new RiscvPipelined(xlen = 32, enableZmmul = true, enableForwarding = false,
      enablePipelinedMul = true, branchPredictor = "none"),
    args = Array("--target-dir", "synth/zmmul_pipelined_pipemul_nofwd"),
    firtoolOpts = Array(
      "-disable-all-randomization",
      "-strip-debug-info",
      "--lowering-options=disallowLocalVariables,disallowPackedArrays,disallowPackedStructAssignments,disallowDeclAssignments"
    )
  )
}
