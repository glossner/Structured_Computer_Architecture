// D7 cycle audit. Standalone counterfactual replay, no hardware or clock
// claims. c++ -O3 -march=native -std=c++17 d7.cpp -o d7
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>
using namespace std;
using U = uint32_t;
using N = uint64_t;
constexpr U base = 0x80000000, never = 0x7fffffff;
void check(bool ok, const char *why) {
  if (!ok)
    throw runtime_error(why);
}
U sx(U v, int n) {
  U b = 1u << (n - 1);
  return (v ^ b) - b;
}
struct Record {
  U pc, w, rd, v, addr, mask, data;
};
struct Word {
  U pc = 0, w = 0, addr = 0, seq = 0;
  uint8_t a = 0, b = 0, d = 0, op = 0;
  bool miss = false, taken = false;
  U directionIndex = 0; // Retire into the counter read at fetch.
  bool mem() const { return op == 3 || op == 35; }
  U bytes() const { return 1u << ((w >> 12) & 3); }
};
struct Packet {
  Word words[4];
  U count = 0, dests = 0, follow = 0;
};
struct Tag {
  U at = 0;
  bool load = false;
};
struct Op {
  Word u;
  U a, b, id, dispatched, grant, retirable;
};
struct Row {
  Op ops[4];
  U first, n;
};
struct Counts {
  N groups[5]{}, issue[5]{}, ready[5]{}, front[5]{}, pkts[5]{}, misses[3]{};
  N cycles = 0, retired = 0, issued = 0, redirects = 0, decoded = 0,
    dispatched = 0, rows = 0;
  N occupied = 0, pending = 0, bank = 0, empty = 0, bypass = 0, contention = 0;
  N bubbles = 0, truncated = 0, followBubble = 0, rename = 0, reserve = 0,
    allocated = 0, releases = 0;
  N wrong = 0, right = 0, unissued = 0, lateSample = 0, loadRaw = 0, aluRaw = 0,
    aliases = 0, ports = 0;
  N lost[14]{}, idle[6]{}, acceptedMem = 0, issuedLoad = 0, issuedStore = 0,
                           memConflict = 0;
  N fetchFull = 0, canceledDecode = 0, dropReserve = 0, dropDispatch = 0;
};
struct Config {
  bool perfect = false, packed = false, direct = false, fast = false,
       unified = false, drain = false, commit = false, early = false,
       wideLSQ = false, instant = false, prf = false;
  U depth = 8;
  U entries = 64;
  bool gshare = false, perfectBranch = false, staticBackward = false;
  bool conservative = false, twoCycle = false, fastLoad = false;
};
struct Model {
  const vector<Record> &tr;
  const vector<U> &image;
  Config z;
  U ctr[1024], history = 0, map[32]{}, credit, returned = 0, serial = 0, cursor = 0,
                                commits = 0;
  U first = 0, nrows = 0, cycle = 0, pcc = base;
  Packet f, d, r, h;
  bool wrong = false, clean = false, postPop = true, postMem = false,
       refill = false;
  Row q[16]{};
  Tag tags[256]{};
  Counts k;
  FILE *events = nullptr;
  Model(const vector<Record> &t, const vector<U> &mem, Config options)
      : tr(t), image(mem), z(options) {
    fill(ctr, ctr + z.entries, 1);
    credit = 4 * z.depth;
  }
  U read(U pc) const {
    return (pc - base) / 4 < image.size() ? image[(pc - base) / 4] : 0;
  }
  U get(U id) const {
    return !id || serial - id >= 256 ? 0 : tags[id & 255].at;
  }
  bool ld(U id) const { return id && serial - id < 256 && tags[id & 255].load; }
  void set(U id, U at, bool load) { tags[id & 255] = {at, load}; }
  Row &row(U i) { return q[(first + i) & 15]; }
  // One register per architectural dependency. Older mappings may be reclaimed
  // only after their producer has retired. No WAR/WAW readiness edges survive
  // renaming.
  Packet fetch() {
    Packet out;
    for (U j = 0; j < 4; j++) {
      Word &o = out.words[j];
      o.pc = z.packed && cursor < tr.size() ? tr[cursor].pc : pcc + 4 * j;
      o.w = read(o.pc);
      U w = o.w, op = w & 127;
      o.op = op;
      bool rr = op == 51, imm = op == 19, load = op == 3, store = op == 35,
           br = op == 99, jal = op == 111, ind = op == 103;
      o.a = (rr || imm || load || store || br || ind) ? w >> 15 & 31 : 0;
      o.b = (rr || store || br) ? w >> 20 & 31 : 0;
      o.d = (rr || imm || load || jal || ind || op == 23 || op == 55)
                ? w >> 7 & 31
                : 0;
      ++out.count;
      out.dests += bool(o.d);
      bool taken = false;
      U dest = 0;
      if (br)
        dest = o.pc + sx((w >> 31 << 12) | ((w >> 7 & 1) << 11) |
                             ((w >> 25 & 63) << 5) | ((w >> 8 & 15) << 1),
                         13);
      if (jal)
        dest = o.pc + sx((w >> 31 << 20) | (w & 0xff000) |
                             ((w >> 20 & 1) << 11) | ((w >> 21 & 1023) << 1),
                         21);
      // All lanes see the pre-edge committed history. There is no update
      // for a wrong-path fetch. A taken prediction still ends the packet.
      o.directionIndex = ((o.pc >> 2) ^ (z.gshare ? history : 0)) & (z.entries - 1);
      bool direction = z.staticBackward ? dest < o.pc : ctr[o.directionIndex] >= 2;
      bool predict = jal || (br && direction);
      if (!wrong && cursor < tr.size()) {
        auto &x = tr[cursor];
        if (o.pc != x.pc || w != x.w || x.rd != o.d) {
          cerr << "Fetch at " << cycle << " cursor " << cursor << hex
               << " expected " << x.pc << "/" << x.w << " got " << o.pc << "/"
               << w << dec << "\n";
          throw runtime_error("front-end trace mismatch");
        }
        o.seq = ++cursor;
        o.addr = x.addr;
        if (o.mem())
          check(o.addr >= base && N(o.addr) + o.bytes() <= N(base) + (1u << 22),
                "scratchpad range");
        U next = cursor < tr.size() ? tr[cursor].pc : o.pc + 4;
        if (ind)
          dest = next;
        taken = jal || ind || (br && next != o.pc + 4);
        if (br && dest == o.pc + 4)
          throw runtime_error("direction ambiguous");
        check(next == (taken ? dest : o.pc + 4), "unexpected control target");
        if (z.perfect || (z.perfectBranch && br))
          predict = taken;
        o.taken = taken;
        o.miss = (predict != taken);
        if (o.miss)
          wrong = true;
      }
      if (predict && !z.packed) {
        out.follow = dest;
        break;
      }
    }
    pcc += 16;
    return out;
  }
  void dispatch(Packet &p) {
    if (!p.count)
      return;
    check(nrows < z.depth, "overflow");
    auto &a = row(nrows++);
    a.n = p.count;
    a.first = 0;
    k.dispatched += a.n;
    k.rows++;
    k.pkts[a.n]++;
    for (U i = 0; i < a.n; i++) {
      auto &u = p.words[i];
      auto &o = a.ops[i];
      o = {u, map[u.a], map[u.b], ++serial, cycle, 0, never};
      set(o.id, never, u.op == 3);
      if (u.d)
        map[u.d] = o.id;
    }
  }
  void resetpath() {
    f = d = r = h = {};
    first = nrows = 0;
    wrong = clean = false;
    cursor = commits;
    pcc = tr[commits].pc;
    credit = 4 * z.depth;
    returned = 0;
    fill(map, map + 32, 0);
    postPop = true;
    postMem = false;
  }
  // Oracle addresses only for disambiguation. Overlapping stores must be ready
  // before a load issues. All stores become visible at in-order retirement.
  bool priorStore(const Op &o) {
    for (U a = 0; a < nrows; a++) {
      auto &x = row(a);
      for (U j = x.first; j < x.n; j++) {
        auto &p = x.ops[j];
        if (p.id == o.id)
          return false;
        if (p.u.op != 35)
          continue;
        if ((z.conservative || (p.u.addr < N(o.u.addr) + o.u.bytes() &&
                                o.u.addr < N(p.u.addr) + p.u.bytes())) &&
            (!p.grant || p.grant + ((z.wideLSQ || z.fastLoad) ? 1 : 4) > cycle))
          return true;
      }
    }
    throw runtime_error("missing load");
  }
  int reason(Op &o) {
    if (o.grant) {
      if (o.retirable == cycle + 1)
        return 9; // WB done, not in snapshot
      return o.u.mem() ? 8 : 7;
    }
    bool a = get(o.a) > cycle, b = get(o.b) > cycle;
    if ((a && ld(o.a)) || (b && ld(o.b)))
      return 5;
    if (a || b)
      return 6;
    return 4;
  }
  void step() {
    ++cycle;
    check(cycle < never / 2, "cycle limit");
    const bool flush = clean;
    k.occupied += nrows;
    U retired = 0, freed = 0, pcs[4]{}, ip[4]{}, issued = 0, pending = 0,
      ready = 0;
    bool rob = (z.direct || h.count) && nrows == z.depth,
         prf = d.count && credit < 4 && !z.prf;
    bool advance = !rob && !prf && !flush;
    k.front[flush ? 4 : rob + 2 * prf]++;
    if (flush) {
      k.redirects++;
      refill = true;
    }
    // Fetch samples the old counter on the same edge as training.
    Packet incoming;
    if (advance) {
      if (f.follow && !z.direct) {
        pcc = f.follow;
        k.followBubble++;
      } else
        incoming = fetch();
      k.decoded += f.count ? 4 : 0;
      k.rename += d.count;
      k.reserve += r.count;
      if (f.count) {
        k.truncated += 4 - f.count;
        k.fetchFull += f.count == 4;
      }
    }
    bool busyPort = false;
    if (z.early && !z.wideLSQ && nrows && !flush && !postPop && !postMem) {
      // Predict the first serviceable memory op over the same retirement
      // prefix as below, even if a flexible commit crosses a row boundary.
      U left = 4;
      for (U a = 0; a < nrows && left; a++) {
        auto &x = row(a);
        for (U j = x.first; j < x.n && left; j++) {
          auto &older = x.ops[j];
          if (older.retirable > cycle || older.u.miss) {
            left = 0;
            break;
          }
          if (older.u.mem()) {
            busyPort = older.u.op == 35;
            left = 0;
            break;
          }
          --left;
        }
        if (!z.commit)
          break;
      }
    }
    U used = 0, older = 0, eligibleBanks = 0, nonAlias = 0, ageOK = 0,
      noLoad = 0, loads = 0;
    bool contended = false, skip = false;
    for (U a = 0; a < nrows; a++) {
      auto &x = row(a);
      for (U j = x.first; j < x.n; j++) {
        auto &o = x.ops[j];
        if (o.grant)
          continue;
        ++pending;
        U lane = 1u << j;
        if (flush) {
          if (o.dispatched + 2 <= cycle && get(o.a) <= cycle &&
              get(o.b) <= cycle) {
            contended |= bool(eligibleBanks & lane);
            eligibleBanks |= lane;
          }
          continue;
        }
        auto A = get(o.a), B = get(o.b);
        bool mature = o.dispatched + (z.instant ? 1 : 2) <= cycle;
        if (mature) {
          ageOK++;
          bool loadDep = (A > cycle && ld(o.a)) || (B > cycle && ld(o.b));
          noLoad += !loadDep;
        }
        if (mature && A <= cycle && B <= cycle) {
          ++nonAlias;
          bool conflict = z.early && o.u.op == 3 &&
                          (o.u.seq || z.conservative) && priorStore(o);
          if (!conflict) {
            ++ready;
            contended |= bool(eligibleBanks & lane);
            eligibleBanks |= lane;
            if ((z.unified ? issued < 4 : !(used & lane)) &&
                !(busyPort && z.early && !z.wideLSQ && o.u.op == 3)) {
              if (o.u.op == 3 && z.early && !z.wideLSQ)
                busyPort = true;
              const U track = z.unified ? issued : j;
              ip[track] = o.u.pc;
              if (!z.unified && older & lane)
                skip = true;
              ++issued;
              used |= 1u << track;
              loads += o.u.op == 3;
              k.issuedLoad += o.u.op == 3;
              k.issuedStore += o.u.op == 35;
              if (o.u.seq)
                ++k.right;
              else
                ++k.wrong;
              o.grant = cycle;
              o.retirable = cycle + (z.instant ? 1 : 6);
              if (o.u.op != 3)
                set(o.id, cycle + (z.fast ? 1 : z.twoCycle ? 2 : 4), false);
              else if (z.early)
                set(o.id, cycle + ((z.wideLSQ || z.fastLoad) ? 1 : 4), true);
            }
          }
        }
        older |= lane;
      }
    }
    k.pending += pending;
    k.issued += issued;
    k.issue[issued]++;
    k.bypass += skip;
    k.contention += contended;
    if (!flush) {
      auto cap = [](U n) { return min(4u, n); };
      ++k.ready[cap(ready)];
      k.empty += pending == 0;
      k.unissued += 4 - cap(pending);
      k.lateSample += cap(pending) - cap(ageOK);
      k.loadRaw += cap(ageOK) - cap(noLoad);
      k.aluRaw += cap(noLoad) - cap(nonAlias);
      k.aliases += cap(nonAlias) - cap(ready);
      U offered = z.unified ? cap(ready) : __builtin_popcount(eligibleBanks);
      k.bank += cap(ready) - offered;
      check(issued <= offered && ready <= nonAlias && nonAlias <= noLoad &&
                noLoad <= ageOK && ageOK <= pending,
            "slot bounds");
      if (z.early && !z.wideLSQ)
        check(loads <= 1, "single load opportunity");
      k.ports += offered - issued;
    }
    U drop = 0;
    bool miss = false, terminal = false;
    U memops = 0, stores = 0;
    int why = 0;
    int idle = 0;
    if (flush) {
      why = 1;
    } else if (postPop)
      why = 2;
    else if (!nrows)
      why = 3;
    else if (postMem)
      why = 10;
    else {
      while (retired < 4 && drop < nrows) {
        Row &x = row(drop);
        while (x.first < x.n && retired < 4) {
          Op &o = x.ops[x.first];
          if (o.retirable > cycle) {
            why = reason(o);
            break;
          }
          if (!o.u.seq || o.u.seq != commits + 1)
            throw runtime_error("commit stream mismatch");
          if (o.u.mem() && !z.wideLSQ && terminal) {
            why = 10;
            break;
          }
          pcs[retired++] = o.u.pc;
          ++commits;
          ++x.first;
          freed += bool(o.u.d);
          if (o.u.op == 3 && !z.early)
            set(o.id, cycle + 2, true);
          if (o.u.op == 99) {
            // Committed branches train in architectural order, including
            // concurrent updates to the same counter. Fetch read the old value.
            U &pred = ctr[o.u.directionIndex];
            history = ((history << 1) | U(o.u.taken)) & (z.entries - 1);
            pred = o.u.taken ? min(3u, pred + 1) : pred ? pred - 1 : 0;
          }
          if (o.u.miss) {
            ++k.misses[o.u.op == 99 ? 0 : o.u.op == 103 ? 1 : 2];
            miss = true;
            why = 11;
            break;
          }
          if (o.u.mem()) {
            ++k.acceptedMem;
            ++memops;
            stores += o.u.op == 35;
            if (!z.wideLSQ) {
              for (U l = x.first; l < x.n; l++)
                if (x.ops[l].u.mem() && x.ops[l].retirable <= cycle) {
                  ++k.memConflict;
                  break;
                }
              terminal = true;
              why = x.first < x.n ? 10 : 12;
              if (!z.commit)
                break;
            }
          }
          if (commits == tr.size()) {
            why = 12;
            break;
          }
        }
        if (x.first == x.n)
          ++drop;
        if (miss || commits == tr.size() || !z.commit || x.first < x.n)
          break;
      }
    }
    if (!z.wideLSQ)
      check(memops <= 1, "single port at commit");
    if (z.early && !z.wideLSQ)
      check(loads + stores <= 1, "port collision");
    if (retired)
      refill = false;
    if (refill) {
      why = 1;
      k.bubbles++;
    }
    if (!retired) {
      if (refill)
        idle = 0;
      else if (postPop)
        idle = 1;
      else if (!nrows)
        idle = 2;
      else {
        auto &o = row(0).ops[row(0).first];
        idle = (!o.grant || o.grant == cycle) ? 3
               : o.retirable > cycle + 1      ? 4
                                              : 5;
      }
      ++k.idle[idle];
    }
    if (!why)
      why = 12;
    k.lost[why] += 4 - retired;
    ++k.groups[retired];
    k.releases += freed;
    if (events) {
      fprintf(events, "%u %u %u %u", cycle, nrows, pending, used);
      for (auto pc : ip)
        fprintf(events, " %x", pc);
      fprintf(events, " %u %u %d %d", flush, retired, why, int(ready));
      for (auto pc : pcs)
        fprintf(events, " %x", pc);
      fprintf(events, "\n");
    }
    if (flush) {
      k.canceledDecode += d.count;
      k.dropReserve += r.count;
      k.dropDispatch += h.count;
      resetpath();
      return;
    }
    if (advance) {
      credit -= d.dests;
      k.allocated += d.dests;
    }
    credit += returned;
    returned = freed;
    if (h.count && !rob) {
      dispatch(h);
      h = {};
    }
    if (advance) {
      if (z.direct)
        dispatch(incoming);
      else {
        h = r;
        r = d;
        d = f;
        f = incoming;
      }
    }
    first = (first + drop) & 15;
    nrows -= drop;
    postPop = drop && !z.drain && !z.commit;
    postMem = terminal && !drop && !z.commit;
    clean = miss;
  }
  void run() {
    while (commits < tr.size())
      step();
    k.cycles = cycle;
    k.retired = commits;
    k.canceledDecode += d.count;
    k.dropReserve += r.count;
    k.dropDispatch += h.count;
    if (!z.direct) {
      check(k.decoded == k.truncated + k.canceledDecode + k.rename,
            "decode conservation");
      check(k.rename == k.dropReserve + k.reserve, "reserve conservation");
      check(k.reserve == k.dropDispatch + k.dispatched,
            "dispatch conservation");
    }
    N loss = 0;
    for (N v : k.lost)
      loss += v;
    check(loss + commits == 4ull * cycle, "retirement reconciliation");
    check(4ull * cycle == k.issued + k.bank + k.aliases + k.ports + k.unissued +
                              k.loadRaw + k.aluRaw + k.lateSample +
                              4 * k.redirects,
          "issue reconciliation");
    check(k.right == commits && k.right + k.wrong == k.issued, "useful issue");
  }
};
#define FIELD(x) cout << " " #x "=" << m.k.x
#define HIST(x)                                                                \
  for (unsigned i = 0; i < size(m.k.x); ++i)                                   \
  cout << " " #x << i << "=" << m.k.x[i]
int main(int argc, char **argv) {
  check(argc >= 4, "d7 image.bin retire.raw mode...");
  ifstream bin(argv[1], ios::binary | ios::ate);
  check(bool(bin), "image");
  auto bytes = bin.tellg();
  vector<U> image((size_t(bytes) + 3) / 4);
  bin.seekg(0);
  bin.read((char *)image.data(), bytes);
  ifstream in(argv[2], ios::binary | ios::ate);
  check(bool(in), "trace");
  size_t n = in.tellg();
  check(n && n % 28 == 0, "trace size");
  vector<Record> tr(n / 28);
  in.seekg(0);
  in.read((char *)tr.data(), n);
  check(bool(in), "trace read");
  for (int a = 3; a < argc; a++) {
    string s = argv[a];
    Config z;
    if (s == "backward")
      z.staticBackward = true;
    else if (s == "perfectB")
      z.perfectBranch = true;
    else if (s == "bim256" || s == "bim1024" || s == "xor64" ||
             s == "xor256" || s == "xor1024") {
      z.gshare = s[0] == 'x';
      z.entries = stoul(s.substr(3));
    } else if (s != "stock") {
      for (char c : s)
        switch (c) {
        case 'P':
          z.perfect = true;
          break;
        case 'F':
          z.packed = z.perfect = true;
          break;
        case 'D':
          z.packed = z.perfect = z.direct = z.prf = true;
          break;
        case 'R':
          z.drain = true;
          break;
        case 'C':
          z.commit = true;
          break;
        case 'A':
          z.fast = true;
          break;
        case 'B':
          z.twoCycle = true;
          break;
        case 'S':
          z.conservative = z.early = true;
          break;
        case 'J':
          z.fastLoad = z.early = true;
          break;
        case 'U':
          z.unified = true;
          break;
        case 'M':
          z.early = z.wideLSQ = true;
          break;
        case 'L':
          z.early = true;
          break;
        case 'W':
          z.depth = 16;
          break;
        case 'N':
          z.prf = true;
          break;
        case 'I':
          z.instant = z.fast = z.unified = z.early = z.wideLSQ = z.commit =
              z.direct = z.packed = z.perfect = z.prf = true;
          break;
        default:
          throw runtime_error("unknown mode");
        }
    }
    Model m(tr, image, z);
    if (getenv("TIMELINE"))
      m.events = fopen(getenv("TIMELINE"), "w");
    m.run();
    cout << s;
    FIELD(cycles);
    FIELD(retired);
    FIELD(issued);
    FIELD(redirects);
    FIELD(decoded);
    FIELD(dispatched);
    FIELD(rows);
    FIELD(occupied);
    FIELD(pending);
    FIELD(bank);
    FIELD(empty);
    FIELD(bypass);
    FIELD(contention);
    FIELD(bubbles);
    FIELD(truncated);
    FIELD(followBubble);
    FIELD(rename);
    FIELD(reserve);
    FIELD(allocated);
    FIELD(releases);
    FIELD(wrong);
    FIELD(right);
    FIELD(unissued);
    FIELD(lateSample);
    FIELD(loadRaw);
    FIELD(aluRaw);
    FIELD(aliases);
    FIELD(ports);
    FIELD(acceptedMem);
    FIELD(issuedLoad);
    FIELD(issuedStore);
    FIELD(memConflict);
    FIELD(canceledDecode);
    FIELD(dropReserve);
    FIELD(dropDispatch);
    HIST(groups);
    HIST(issue);
    HIST(ready);
    HIST(front);
    HIST(pkts);
    HIST(misses);
    HIST(lost);
    HIST(idle);
    cout << endl;
    if (m.events)
      fclose(m.events);
  }
}
