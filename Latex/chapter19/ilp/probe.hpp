#include "VScalar___024root.h"
#define R(k) cpu.rootp->RiscvSpeculative__DOT__##k
#define FOUR(k) {R(k##_0), R(k##_1), R(k##_2), R(k##_3)}
#define DF(k)                                                                  \
  {R(dispatch_0_##k), R(dispatch_1_##k), R(dispatch_2_##k), R(dispatch_3_##k)}
#define CHECK(x)                                                               \
  if (!(x))                                                                    \
  throw std::runtime_error(#x)
struct Probe {
  using U = uint64_t;
  struct Entry {
    unsigned pc, op, a, b;
    U start, grant;
  };
  Entry q[4][8]{};
  bool ld[64]{}, recovering = false, port = false;
  U issue[5]{}, pending0 = 0, ready[5]{}, blockedBank = 0, front[5]{},
                decode = 0, rename = 0, stage = 0, dispatch = 0, rows = 0,
                redirect = 0, partial = 0, postMem = 0, waitLoad = 0;
  U idle[8]{}, types[4]{}, ageI[4]{}, ageC[4]{}, headWait[4]{}, ends[4]{},
      br[4]{};
  unsigned prev = 0;
  unsigned kind(unsigned op) {
    switch (op & 127) {
    case 3:
      return 1;
    case 35:
      return 2;
    case 0x63:
    case 0x67:
    case 0x6f:
      return 3;
    default:
      return 0;
    }
  }
  void sample(VScalar &cpu, U t, unsigned n, const Slot *s) {
    const unsigned head = R(head), bit = 1u << head;
    const unsigned p[] = FOUR(pending), l[] = FOUR(live), c[] = FOUR(complete);
    const unsigned r[] = {R(ready_0_REG), R(ready_1_REG), R(ready_2_REG),
                          R(ready_3_REG)};
    const unsigned pc[] = {cpu.events_issuePc_0, cpu.events_issuePc_1,
                           cpu.events_issuePc_2, cpu.events_issuePc_3};
    unsigned cnt = 0, banks = 0, old = 4;
    const bool flush = cpu.events_redirect;
    if (flush) {
      recovering = true;
      br[(prev & 127) == 99 ? 0 : (prev & 127) == 103 ? 1 : 2]++;
      redirect++;
    }
    if (n)
      recovering = false;
    for (unsigned i = 0; i < 4; i++) {
      if (old == 4 && (l[i] & bit))
        old = i;
      unsigned elig = p[i] & r[i];
      cnt += __builtin_popcount(elig);
      if (elig)
        banks |= 1u << i;
      if ((cpu.events_issueMask >> i) & 1) {
        CHECK(elig);
        unsigned a = elig & (~0u << head);
        Entry &e = q[i][__builtin_ctz(a ? a : elig)];
        CHECK(e.pc == pc[i] && !e.grant);
        e.grant = t;
      }
    }
    unsigned grants = __builtin_popcount(cpu.events_issueMask);
    CHECK(grants == cpu.io_issued && (flush || banks == cpu.events_issueMask));
    issue[grants]++;
    if (!flush) {
      unsigned slots = std::min(4u, cnt);
      ready[slots]++;
      blockedBank += slots - grants;
      pending0 += !cpu.events_pending;
    }
    unsigned stop =
        flush ? 4 : cpu.events_blockedRob + 2 * cpu.events_blockedPrf;
    front[stop]++;
    if (!stop) {
      decode += __builtin_popcount(R(fMask));
      rename += __builtin_popcount(R(dMask));
      stage += __builtin_popcount(R(renameMask));
    }
    if (!n) {
      if (recovering)
        idle[0]++;
      else if (R(active_discard))
        idle[1]++;
      else if (old == 4)
        idle[2]++;
      else {
        auto &e = q[old][head];
        unsigned k = kind(e.op);
        headWait[k]++;
        if (port)
          postMem++;
        if (p[old] & bit) {
          if ((ld[e.a] && ((R(busy) >> e.a) & 1)) ||
              (ld[e.b] && ((R(busy) >> e.b) & 1)))
            waitLoad++;
          idle[3]++;
        } else if (c[old] & bit)
          idle[5]++;
        else
          idle[4]++;
      }
    } else {
      unsigned j = 0;
      for (unsigned i = 0; i < 4 && j < n; i++)
        if (l[i] & bit) {
          auto &e = q[i][head];
          unsigned k = kind(e.op);
          CHECK(e.op == s[j].inst && e.pc == s[j].pc && e.grant &&
                t >= e.grant);
          types[k]++;
          ageI[k] += e.grant - e.start;
          ageC[k] += t - e.grant;
          j++;
        }
      CHECK(j == n);
      prev = s[n - 1].inst;
      if (!R(pop)) {
        partial++;
        ends[kind(prev)]++;
      }
    }
    port = n && !R(pop) && (kind(prev) == 1 || kind(prev) == 2);
    if (R(push)) {
      rows++;
      const unsigned a[] = DF(a), b[] = DF(b), dest[] = DF(dest),
                     addr[] = DF(decoded_op_pc), inst[] = DF(decoded_op_inst);
      for (unsigned i = 0; i < 4; i++)
        if ((R(dispatchMask) >> i) & 1) {
          dispatch++;
          q[i][R(tail)] = {addr[i], inst[i], a[i], b[i], t, 0};
          if (dest[i])
            ld[dest[i]] = kind(inst[i]) == 1;
        }
    }
  }
  void finish() {
    std::ofstream out(getenv("PROBE"));
    CHECK(out);
#define OUT(v) out << #v << "=" << v << "\n"
#define AR(v)                                                                  \
  for (size_t ii = 0; ii < sizeof(v) / sizeof(U); ii++)                        \
    out << #v << ii << "=" << v[ii] << "\n";
    AR(issue);
    AR(ready);
    AR(front);
    AR(idle);
    AR(types);
    AR(ageI);
    AR(ageC);
    AR(headWait);
    AR(ends);
    AR(br);
    OUT(pending0);
    OUT(blockedBank);
    OUT(decode);
    OUT(rename);
    OUT(stage);
    OUT(rows);
    OUT(dispatch);
    OUT(redirect);
    OUT(partial);
    OUT(postMem);
    OUT(waitLoad);
  }
} obs;
