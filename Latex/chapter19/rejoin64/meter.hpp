// Software observer in the existing Verilator driver. All counts include
// both boundary clocks, while instruction counts include only the timed slots.
#include "VScalar___024root.h"
#ifndef D7_ROB_ROWS
#define D7_ROB_ROWS 8
#endif
using Count = uint64_t;
using Word = uint32_t;
struct Meter {
  Word start = std::stoul(getenv("TIMER_BEGIN")), stop = std::stoul(getenv("TIMER_END"));
  Word resume = 0;
  Count first = 0, last = 0, begin = 0, end = 0, redirects = 0, rob = 0, prf = 0;
  Count grants = 0, noPending = 0, none = 0, contention = 0, access = 0, conflict = 0;
  Count fetch = 0, fwords = 0, pending = 0, issues[5]{}, retires[5]{}, idle[6]{};
  Count partialMem = 0, fullRows = 0, controls = 0, conditional = 0, loads = 0, stores = 0;
  Count products = 0, tail = 0, split = 0, memEnd = 0;
  unsigned timedStart=0,timedEnd=0;
  bool recovering = false, active = false;
  static Word target(Word pc, Word x) {
    return pc + ((x & 0x80000000) ? 0xfff00000u : 0u) + (x & 0xff000)
           + ((x >> 9) & 0x800) + ((x >> 20) & 0x7fe);
  }
  void sample(VScalar &cpu, Count t, Count retired, unsigned n, const Slot *s) {
    if (last) return;
    timedStart=0; timedEnd=n;
    unsigned m = 0;
    Word finalOp = 0;
    for (unsigned j=0; j<n; j++) {
      Word x = s[j].inst, pc = s[j].pc, op = x & 127;
      const Word jump = op == 111 ? target(pc,x) : 0;
      if (jump == start) {
        if (resume) throw std::runtime_error("duplicate timing interval");
        resume = pc+4;
      }
      if (pc == resume) {
        if (first) throw std::runtime_error("reentered timer");
        timedStart=j; active = true; first=t; begin = retired+j;
      }
      if (!active) continue;
      ++m;
      finalOp = op;
      conditional += op == 99;
      controls += op==99 || op==103 || op==111;
      loads += op==3; stores += op==35;
      products += op==51 && (x>>25)==1 && ((x>>12)&7)<4;
      if (jump == stop) {
        timedEnd=j+1; last=t; end=retired+j+1;
        break;
      }
    }
    if (!active) return;
    split += n != m;
    const bool flush=cpu.events_redirect;
    if (flush) ++redirects;
#ifdef D7_CHECKPOINT
    // A real correction may overlap older retirement. Attribute empty
    // retirement cycles only after the repaired branch commits.
    if (flush && !cpu.events_repair) recovering=true;
#else
    if (flush) recovering=true;
#endif
    if (m) recovering=false;
#ifdef D7_CHECKPOINT
    if (cpu.events_repairedMiss) recovering=true;
#endif
    const unsigned issue=cpu.io_issued;
    ++issues[issue]; ++retires[m]; grants+=issue;
    rob+=cpu.events_blockedRob; prf+=cpu.events_blockedPrf;
    pending+=cpu.events_pending;
    contention+=cpu.events_contention; conflict+=cpu.events_memoryConflict;
    access+=cpu.io_mem_valid && cpu.io_mem_ready;
    noPending+=!cpu.events_pending;
    none+=cpu.events_pending && !issue;
#define TAP(x) cpu.rootp->RiscvSpeculative__DOT__##x
    if (!cpu.events_blockedRob && !cpu.events_blockedPrf && !flush) {
      fetch++; fwords+=__builtin_popcount(TAP(fMask));
    }
    fullRows+=cpu.events_occupiedRows==D7_ROB_ROWS;
    if (!m) {
      const unsigned live[]={TAP(live_0),TAP(live_1),TAP(live_2),TAP(live_3)};
      const unsigned wait[]={TAP(pending_0),TAP(pending_1),TAP(pending_2),TAP(pending_3)};
      const unsigned done[]={TAP(complete_0),TAP(complete_1),TAP(complete_2),TAP(complete_3)};
      unsigned lane=0, bit=1u<<TAP(head);
      while(lane<4 && !(live[lane]&bit)) lane++;
      ++idle[recovering ? 0 : TAP(active_discard) ? 1 : lane==4 ? 2 :
             (wait[lane]&bit) ? 3 : (done[lane]&bit) ? 5 : 4];
    }
    if (finalOp==3 || finalOp==35) {
      memEnd++;
      partialMem+=m<4;
      tail+=4-m;
    }
#undef TAP
  }
  void finish() {
    if (!last || !begin || end<=begin) throw std::runtime_error("timer not observed");
    std::ofstream out(getenv("METER"));
    if (!out) throw std::runtime_error("no output");
#define OUT(x) out<<#x<<"="<<x<<"\n"
    OUT(first); OUT(last); OUT(begin); OUT(end); OUT(redirects); OUT(rob); OUT(prf);
    OUT(grants); OUT(noPending); OUT(none); OUT(contention); OUT(access); OUT(conflict);
    OUT(fetch); OUT(fwords); OUT(pending); OUT(partialMem); OUT(fullRows); OUT(controls);
    OUT(conditional); OUT(loads); OUT(stores); OUT(products); OUT(tail); OUT(split); OUT(memEnd);
    for(int i=0;i<5;i++) out<<"issue"<<i<<"="<<issues[i]<<"\nretire"<<i<<"="<<retires[i]<<"\n";
    for(int i=0;i<6;i++) out<<"idle"<<i<<"="<<idle[i]<<"\n";
#undef OUT
  }
} meter;
