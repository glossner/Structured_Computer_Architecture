// Licensed under the Solderpad Hardware License v 2.1
// Attach to the existing textbook/rv32i project as a test-only source.
package scabook.riscv

import chisel3._
import chisel3.simulator.EphemeralSimulator._
import org.scalatest.flatspec.AnyFlatSpec
import scala.collection.mutable.ArrayBuffer

class ExistingProductSpec extends AnyFlatSpec {
  private val base = 0x80000000L
  private val nop = 0x13L
  private val stop = 0x6fL
  private val writes = ArrayBuffer.empty[(Int, Long, Long)]

  // Every hart has a different first operand and a private group of four words.
  private def code(t: Int): Seq[Long] = Seq(
    ((0xfffL-t) << 20) | 0x93L, 0xfff00113L, ((16L*t) << 20) | 0x393L
  ) ++ (0 until 4).flatMap { fn =>
    val rd = fn+3
    Seq(0x02208033L | (fn << 12) | (rd << 7),    // mul* rd,x1,x2
        0x0003a023L | (rd << 20) | (fn << 9))    // sw rd,4*fn(x7)
  }

  private def word(pc: Long, t: Int = 0): Long =
    code(t).lift(((pc-base)/4).toInt).getOrElse(stop)

  private def check(n: Int): Unit = {
    val expected = (0 until n).flatMap { t =>
      val v = t+1L
      Seq(v, 0L, 0x100000000L-v, 0xffffffffL-v).zipWithIndex.map {
        case (value, index) => (t, 16L*t+4*index, value)
      }
    }
    assert(writes.toList.sortBy(_._1) == expected.toList)
  }

  private def store(port: DmemPort, t: Int = 0): Unit = {
    if (port.memWrite.peek().litToBoolean)
      writes += ((t, port.addr.peek().litValue.toLong, port.writeData.peek().litValue.toLong))
  }

  it should "store all four product words on FetchExecute" in {
    writes.clear()
    simulate(new RiscvFetchExecute(initPC = base, enableZmmul = true)) { dut =>
      dut.io.imem.inst.poke(nop.U)
      dut.io.dmem.readData.poke(0.U)
      dut.reset.poke(true.B)
      dut.clock.step(5)
      dut.reset.poke(false.B)
      for (_ <- 0 until 36) {
        dut.io.imem.inst.poke(word(dut.io.imem.addr.peek().litValue.toLong).U)
        store(dut.io.dmem)
        dut.clock.step()
      }
      check(1)
    }
  }

  for (split <- Seq(false, true)) {
    it should s"forward across an I-cache refill with split=$split" in {
      writes.clear()
      simulate(new RiscvCachedPipelined(initPC = base, enableZmmul = true, enablePipelinedMul = split,
        icacheBytes = 256, icacheWays = 2, enableDcache = false)) { dut =>
        val req = dut.io.imemRefill.get
        val resp = dut.io.imemResp.get
        val data = dut.io.rawDmem.get
        data.readData.poke(0.U)
        req.ready.poke(true.B)
        resp.valid.poke(false.B)
        resp.bits.ready.poke(true.B)
        resp.bits.readData.poke(0.U)
        dut.reset.poke(true.B)
        dut.clock.step(5)
        dut.reset.poke(false.B)
        var response: Option[BigInt] = None
        var misses = 0
        for (_ <- 0 until 84) {
          resp.valid.poke(response.isDefined.B)
          resp.bits.readData.poke(response.getOrElse(BigInt(0)).U)
          response = if (req.valid.peek().litToBoolean) {
            val pc = req.bits.addr.peek().litValue.toLong
            misses += 1
            Some((0 until 8).map(i => BigInt(word(pc+4L*i)) << (32*i)).sum)
          } else None
          store(data)
          dut.clock.step()
        }
        assert(misses >= 2)
        check(1)
      }
    }

    it should s"preserve four independent barrel contexts with split=$split" in {
      writes.clear()
      simulate(new RiscvBarrel4T(initPC = base, enableZmmul = true, enablePipelinedMul = split,
        icacheBytes = 256, dcacheBytes = 256, icacheWays = 2, dcacheWays = 2)) { dut =>
        dut.io.bypassCaches.poke(true.B)
        dut.io.imemRefill.ready.poke(false.B)
        dut.io.dmemRefill.ready.poke(false.B)
        for (resp <- Seq(dut.io.imemResp, dut.io.dmemResp)) {
          resp.valid.poke(false.B)
          resp.bits.ready.poke(false.B)
          resp.bits.readData.poke(0.U)
        }
        dut.io.threadReset.poke(0.U)
        for (i <- 0 until 4) dut.io.threadResetPC(i).poke(base.U)
        dut.io.rawImem.inst.poke(nop.U)
        dut.io.rawDmem.readData.poke(0.U)
        dut.reset.poke(true.B)
        dut.clock.step(5)
        dut.reset.poke(false.B)
        for (_ <- 0 until 100) {
          val t = dut.io.currentThread.peek().litValue.toInt
          val pc = dut.io.rawImem.addr.peek().litValue.toLong
          dut.io.rawImem.inst.poke(word(pc, t).U)
          store(dut.io.rawDmem, dut.io.retiredThread.peek().litValue.toInt)
          dut.clock.step()
        }
        check(4)
      }
    }
  }
}
