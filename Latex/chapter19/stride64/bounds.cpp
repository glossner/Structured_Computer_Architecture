// Replay a fixed, separately checked GU retirement stream. Known future PCs
// and addresses are model inputs. This program cannot validate recovery.
#include <algorithm>
#include <array>
#include <cstdint>
#include <deque>
#include <fstream>
#include <iostream>
#include <map>
#include <set>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>
using namespace std;
using U = uint32_t;
using Q = uint64_t;
struct Record {
  U pc, inst, rd, data, addr, mask, wdata;
};
struct Op {
  U a, b, d, op, len;
  bool load, store, control;
  explicit Op(U v) {
    op = v & 127;
    load = op == 3;
    store = op == 35;
    control = op == 99 || op == 103 || op == 111;
    a = (op == 55 || op == 23 || op == 111) ? 0 : (v >> 15) & 31;
    b = (store || op == 99 || op == 51) ? (v >> 20) & 31 : 0;
    d = (store || op == 99) ? 0 : (v >> 7) & 31;
    len = (load || store) ? (1u << ((v >> 12) & 3)) : 0;
  }
};
static void need(bool b, const char *m) {
  if (!b)
    throw runtime_error(m);
}
struct Reader {
  ifstream f;
  Q index = 0, end = 0;
  Record a{}, b{};
  bool haveA = false, haveB = false;
  Reader(const string &p, Q lo, Q hi) : f(p, ios::binary), index(lo), end(hi) {
    need(f.good(), "open trace");
    f.seekg(lo * sizeof(Record));
    fill();
    fill();
  }
  bool read(Record &r) {
    if (index >= end)
      return false;
    need(bool(f.read((char *)&r, sizeof r)), "short trace");
    index++;
    return true;
  }
  void fill() {
    if (!haveA) {
      haveA = read(a);
      return;
    }
    if (!haveB)
      haveB = read(b);
  }
  bool has() const { return haveA; }
  Record pop(bool &taken) {
    need(haveA, "trace exhausted");
    taken = haveB && (Op(a.inst).control) && (b.pc != a.pc + 4);
    Record r = a;
    a = b;
    haveA = haveB;
    haveB = false;
    fill();
    return r;
  }
};
struct ByteState {
  Q writer = UINT64_MAX;
  vector<Q> readers;
};
struct Entry {
  Q seq = 0, issue = UINT64_MAX, ready = UINT64_MAX, packet = 0;
  U a = 0, b = 0, d = 0, lane = 0;
  Q pa = UINT64_MAX, pb = UINT64_MAX;
  bool load = false, store = false, mul = false, issued = false;
  vector<Q> memdeps;
  U addr = 0, len = 0;
};
struct Model {
  Q lo, hi, window, rowSlots, loadGap;
  bool packet, banked, fullRow;
  string path;
  vector<Entry> rob;
  Q retired = 0, admitted = 0, cycle = 0;
  Q packetIdNext = 0;
  deque<Q> packetEnds;
  Reader rd;
  array<Q, 32> rename{};
  unordered_map<U, ByteState> mem;
  set<Q> unissued;
  vector<Q> resultReady;
  Model(string p, Q l, Q h, Q w, Q lg, bool pk, bool bk = false,
        bool fr = false)
      : lo(l), hi(h), window(fr ? w * 4 : w), rowSlots(w), loadGap(lg),
        packet(pk), banked(bk), fullRow(fr), path(p), rob(fr ? w * 4 : w),
        rd(path, lo, hi), resultReady(fr ? w * 4 : w, 0) {
    rename.fill(UINT64_MAX);
  }
  Entry &at(Q s) { return rob[s % window]; }
  Q val(Q s) const {
    if (s == UINT64_MAX || s < retired)
      return 0;
    const Entry &e = rob[s % window];
    if (e.seq != s || !e.issued)
      return UINT64_MAX;
    return e.ready;
  }
  void retire() {
    U n = 0;
    while (retired < admitted && n < 4) {
      Entry &e = at(retired);
      if (e.seq != retired || !e.issued || e.ready > cycle)
        break;
      unissued.erase(retired);
      retired++;
      n++;
    }
    while (!packetEnds.empty() && packetEnds.front() < retired)
      packetEnds.pop_front();
  }
  void issue() {
    array<bool, 4> lanes{};
    array<bool, 2> loadGroups{};
    U n = 0, loads = 0, stores = 0;
    for (auto it = unissued.begin(); it != unissued.end() && n < 4;) {
      Q s = *it;
      Entry &e = at(s);
      bool ready = max(val(e.pa), val(e.pb)) <= cycle;
      for (Q d : e.memdeps)
        ready = ready && val(d) <= cycle;
      if (!ready) {
        ++it;
        continue;
      }
      if (e.store && stores == 1) {
        ++it;
        continue;
      }
      if (e.load && loads == 2) {
        ++it;
        continue;
      }
      if (banked && (lanes[e.lane] || (e.load && loadGroups[e.lane & 1]))) {
        ++it;
        continue;
      }
      e.issued = true;
      e.issue = cycle;
      U gap = e.load ? loadGap : (e.mul ? 5 : 1);
      e.ready = cycle + gap;
      resultReady[s % window] = e.ready;
      n++;
      stores += e.store;
      loads += e.load;
      if (banked) {
        lanes[e.lane] = true;
        if (e.load)
          loadGroups[e.lane & 1] = true;
      }
      it = unissued.erase(it);
    }
  }
  Q run() {
    while (retired < hi - lo) {
      retire();
      U supply = 0;
      if (packet) {
        if (fullRow) {
          if (rd.has() && packetEnds.size() < rowSlots) {
            Q p = packetIdNext++;
            vector<pair<Record, bool>> group;
            bool t = false;
            do {
              Record x = rd.pop(t);
              group.push_back({x, t});
            } while (group.size() < 4 && !t && rd.has());
            for (U lane = 0; lane < group.size(); lane++)
              admitRecord(group[lane].first, group[lane].second, p, lane);
            packetEnds.push_back(admitted - 1);
          }
        } else if (rd.has() && admitted - retired < window) {
          Q p = packetIdNext++;
          bool t = false;
          while (supply < 4 && !t && rd.has() && admitted - retired < window) {
            Record x = rd.pop(t);
            admitRecord(x, t, p, supply);
            supply++;
          }
        }
      } else {
        Q p = packetIdNext++;
        while (supply < 4 && rd.has() && admitted - retired < window) {
          bool t = false;
          Record x = rd.pop(t);
          admitRecord(x, t, p, supply);
          supply++;
        }
      }
      issue();
      cycle++;
      need(cycle < 1000000000, "runaway schedule");
    }
    return cycle;
  }
  // Packet fetch uses explicit buffered records. The reader pop advances the
  // stream; the first taken transfer closes that packet.
  void admitRecord(const Record &r, bool, Q packetId = 0, U lane = 0) {
    Op o(r.inst);
    Q s = admitted++;
    Entry &e = at(s);
    e = Entry{};
    e.seq = s;
    e.packet = packetId;
    e.lane = lane;
    e.a = o.a;
    e.b = o.b;
    e.d = o.d;
    e.pa = o.a ? rename[o.a] : UINT64_MAX;
    e.pb = o.b ? rename[o.b] : UINT64_MAX;
    e.load = o.load;
    e.store = o.store;
    e.mul = (o.op == 51 && ((r.inst >> 25) == 1));
    e.addr = r.addr;
    e.len = o.len;
    need(o.d == r.rd, "rd decode mismatch");
    if (o.len)
      for (U j = 0; j < o.len; j++) {
        auto &x = mem[r.addr + j];
        if (x.writer != UINT64_MAX)
          e.memdeps.push_back(x.writer);
        if (o.store) {
          for (Q q : x.readers)
            if (q >= retired)
              e.memdeps.push_back(q);
          x.readers.clear();
          x.writer = s;
        } else
          x.readers.push_back(s);
      }
    if (o.d)
      rename[o.d] = s;
    unissued.insert(s);
  }
};
static void selfTest() {
  const string p = "bounds-selftest.raw";
  need(!ifstream(p).good(), "use an empty scratch directory for the self-test");
  {
    ofstream f(p, ios::binary);
    array<Record, 4> r{};
    f.write((char *)r.data(), sizeof r);
  }
  Model m(p, 0, 4, 64, 2, false, false, false);
  // lw x1,0(x2); sw x1,0(x2); sw x1,4(x2)
  Record a{0, 0x00012083, 1, 0, 0x100, 0, 0};
  Record b{4, 0x00112023, 0, 0, 0x100, 1, 0};
  Record c{8, 0x00112223, 0, 0, 0x104, 1, 0};
  m.admitRecord(a, false);
  m.admitRecord(b, false);
  m.admitRecord(c, false);
  need(find(m.at(1).memdeps.begin(), m.at(1).memdeps.end(), 0) !=
           m.at(1).memdeps.end(),
       "same-byte load/store alias lost");
  need(m.at(2).memdeps.empty(), "disjoint-byte dependency invented");
  need(m.at(1).pb == 0, "RAW rename dependency lost");
  need(m.val(0) == UINT64_MAX, "unissued producer woke dependent");
  m.at(0).issued = true;
  m.at(0).ready = 3;
  m.cycle = 2;
  need(m.val(0) > m.cycle, "producer woke too early");
  m.cycle = 3;
  need(m.val(0) <= m.cycle, "producer wakeup missing");
  remove(p.c_str());
  cout << "self-test=PASS "
          "same-byte-alias,disjoint-byte,no-early-wakeup,RAW-wakeup\n";
}
int main(int argc, char **argv) {
  try {
    if (argc == 2 && string(argv[1]) == "--self-test") {
      selfTest();
      return 0;
    }
    need(argc == 9, "usage: bounds TRACE BEGIN END WINDOW LOAD_GAP "
                    "continuous|packet pooled|banked initial|fullrow");
    string p = argv[1];
    Q lo = stoull(argv[2]), hi = stoull(argv[3]), w = stoull(argv[4]),
      lg = stoull(argv[5]);
    bool pk = string(argv[6]) == "packet", bk = string(argv[7]) == "banked",
         fr = string(argv[8]) == "fullrow";
    need((pk || string(argv[6]) == "continuous") &&
         (bk || string(argv[7]) == "pooled") &&
         (fr || string(argv[8]) == "initial"), "invalid policy");
    need(hi > lo, "empty ROI");
    need(lg >= 2 && lg <= 5, "load gap must be 2/3/4/5");
    if (fr)
      need(pk && (w == 16 || w == 32 || w == 64),
           "fullrow requires packet supply and 16/32/64 rows");
    else
      need(w == 64 || w == 128 || w == 256,
           "initial-slot window must be 64/128/256");
    Model m(p, lo, hi, w, lg, pk, bk, fr);
    Q c = m.run();
    cout << "supply=" << (pk ? "packet" : "continuous")
         << ",issue=" << (bk ? "lane" : "pooled")
         << ",rob=" << (fr ? "fullrow_packets" : "initial_slots")
         << ",capacity=" << w << ",load=" << lg << ",retired=" << (hi - lo)
         << ",cycles=" << c << "\n";
  } catch (const exception &e) {
    cerr << "error: " << e.what() << "\n";
    return 1;
  }
}
