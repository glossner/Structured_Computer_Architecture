// Match a grant to its row at register read. Retain the final grant
// when address and data of one store issue separately.
struct Detail {
  using U = uint32_t;
  using N = uint64_t;
  struct Row {
    U pc = 0;
    N time = 0;
  } bank[4][16]{}, prior[4]{};
  struct Owner {
    N time = 0;
    U op = 0, pc = 0;
  } reg[32]{};
  struct PC {
    N retired = 0, grants = 0, lead = 0, empty = 0, redirect = 0, load = 0,
      slow = 0, ordered = 0, store = 0, product = 0, branch = 0, gap = 0,
      loadEdges = 0, lag[9]{};
  } pc[16385]{};
  U index(U p) {
    return p >= 0x80000000u && p < 0x80010000u ? (p & 65535) / 4 : 16384;
  }
  N crossings = 0, borrowed = 0, pairs = 0;
  N empty = 0, last = 0, dispatch = 0, held = 0, ready[5]{}, lost[4]{},
    retired = 0, grants = 0;
  void take(VScalar &cpu, N t, unsigned n, const Slot *s) {
#define D(x) cpu.rootp->RiscvSpeculative__DOT__##x
    U rows[] = {D(read_row), D(read_1_row), D(read_2_row), D(read_3_row)};
    U issue[] = {cpu.events_issuePc_0, cpu.events_issuePc_1,
                 cpu.events_issuePc_2, cpu.events_issuePc_3};
    for (unsigned i = 0; i < 4; i++) {
      if (prior[i].time)
        bank[i][rows[i]] = prior[i];
      prior[i] = {issue[i], (cpu.events_issueMask >> i & 1) ? t : 0};
    }
    if (!meter.active || (meter.last && meter.last != t))
      return;
    U available[] = {D(ready_0_layerCapture), D(ready_1_layerCapture),
                     D(ready_2_layerCapture), D(ready_3_layerCapture)};
    U pend[] = {D(pending_0), D(pending_1), D(pending_2), D(pending_3)};
    unsigned count = 0;
    for (unsigned i = 0; i < 4; i++) {
      count += !!available[i];
      if (cpu.events_issueMask >> i & 1) {
        ++pc[index(issue[i])].grants;
        ++grants;
      } else
        ++lost[cpu.events_redirect ? 0 : !pend[i] ? 1 : !available[i] ? 2 : 3];
    }
    ++ready[count];
#ifdef D7_CHECKPOINT
    if (cpu.events_redirect && !cpu.events_repair) ++pc[last].redirect;
#else
    if (cpu.events_redirect) ++pc[last].redirect;
#endif
    dispatch += D(advance);
    held += !D(advance) && !cpu.events_blockedRob && !cpu.events_blockedPrf &&
            !cpu.events_redirect;
    if (!n) {
      ++empty;
      return;
    }
    const U accept[] = {D(accept_0), D(accept_1), D(accept_2), D(accept_3)};
    unsigned j = 0;
#ifdef D7_SPLICE
    const U guest = D(joined);
    crossings += guest != 0;
    borrowed += __builtin_popcount(guest);
    pairs += D(popTwo);
#else
    const U guest = 0;
#endif
    for (unsigned k = 0; k < 8; k++)
      if (k < 4 ? accept[k] : (guest >> (k-4)) & 1U) {
        const unsigned i = k & 3;
        if (j >= n)
          throw std::runtime_error("retire count");
        auto &r = s[j];
        auto &g = bank[i][(D(head) + k/4) & 15];
        if (g.pc != r.pc || g.time >= t)
          throw std::runtime_error("issue slot mismatch");
        if (j < meter.timedStart || j >= meter.timedEnd) { ++j; continue; }
        last = index(r.pc);
#ifdef D7_SPLICE
        const unsigned slot = j;
#else
        const unsigned slot = i;
#endif
        auto &p = pc[last];
        ++p.retired;
        ++retired;
        if (j++ == meter.timedStart) {
          ++p.lead;
          p.empty += empty;
          empty = 0;
        }
        auto x = r.inst, op = x & 127;
        p.gap += t - g.time;
        p.load += op == 3;
        p.store += op == 35;
        p.ordered += op == 3 && !(D(rapid_watchRamState) >> (slot + 2) & 1);
        p.product += op == 51 && (x >> 25) == 1;
        p.branch += op == 99;
        auto consume = [&](U rs) {
          if (!rs || reg[rs].op != 3)
            return;
          auto &src = pc[reg[rs].pc];
          if (reg[rs].time >= g.time)
            throw std::runtime_error("RAW chronology");
          N d = g.time - reg[rs].time;
          ++src.loadEdges;
          ++src.lag[std::min<N>(d, 8)];
          src.slow += d;
        };
        if (op == 3 || op == 19 || op == 35 || op == 51 || op == 99 ||
            op == 103)
          consume(x >> 15 & 31);
        if (op == 35 || op == 51 || op == 99)
          consume(x >> 20 & 31);
        if (r.rd)
          reg[r.rd] = {g.time, op, U(last)};
      }
#ifdef D7_CHECKPOINT
    if (cpu.events_repairedMiss) ++pc[last].redirect;
#endif
    if (n != j)
      throw std::runtime_error("retire lanes");
#undef D
  }
  void finish() {
    if (retired != meter.end - meter.begin || grants != meter.grants || empty)
      throw std::runtime_error("meter boundary");
    std::ofstream f(std::string(getenv("METER")) + ".pc");
    f << "pc,retired,grants,lead,empty,redirect,load,ordered,store,product,"
         "branch,gap,loadEdges,loadSum,d0,d1,d2,d3,d4,d5,d6,d7,d8plus\n";
    for (U i = 0; i <= 16384; i++) {
      const auto &p = pc[i];
      if (!p.retired && !p.grants)
        continue;
      f << std::hex << (0x80000000u + 4 * i) << std::dec << ',' << p.retired
        << ',' << p.grants << ',' << p.lead << ',' << p.empty << ','
        << p.redirect << ',' << p.load << ',' << p.ordered << ',' << p.store
        << ',' << p.product << ',' << p.branch << ',' << p.gap << ','
        << p.loadEdges << ',' << p.slow;
      for (auto k : p.lag)
        f << ',' << k;
      f << '\n';
    }
    std::ofstream q(std::string(getenv("METER")) + ".join");
    q << "crossings " << crossings << " borrowed " << borrowed << " pairs " << pairs << "\n";
    std::ofstream l(std::string(getenv("METER")) + ".issue");
    l << "advance " << dispatch << " hold " << held << " lost";
    for (auto k : lost)
      l << " " << k;
    l << " readyBanks";
    for (auto k : ready)
      l << " " << k;
    l << "\n";
  }
} detail;
