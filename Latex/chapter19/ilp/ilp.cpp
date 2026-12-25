// g++ -std=c++17 -O3 ilp.cpp -o ilp; ./ilp image.code retire.raw
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <vector>
using namespace std;
using U = uint32_t;
using N = uint64_t;
constexpr U base = 0x80000000u, bytes = 1u << 22;
static void require(bool x, const char *msg) {
  if (!x)
    throw runtime_error(msg);
}
struct Word {
  U pc, inst, leader;
};
struct Record {
  U pc, inst, rd, data, addr, mask, wdata;
};
struct Op {
  U a, b, d, r, w, ctrl, load, store, len, offset, op;
  explicit Op(U v) {
    op = v & 127;
    load = op == 3;
    store = op == 35;
    ctrl = op == 99 || op == 103 || op == 111;
    a = (op == 55 || op == 23 || op == 111) ? 0 : v >> 15 & 31;
    b = (store || op == 99 || op == 51) ? v >> 20 & 31 : 0;
    d = store || op == 99 ? 0 : v >> 7 & 31;
    r = ((1u << a) | (1u << b)) & ~1u;
    w = (1u << d) & ~1u;
    len = (load || store) ? 1u << (v >> 12 & 3) : 0;
    offset = store ? ((U(int32_t(v) >> 25) << 5) | (v >> 7 & 31))
                   : U(int32_t(v) >> 20);
  }
};
struct Pack {
  U reads = 0, writes = 0, n = 0, mem = 0;
  N bins[5]{};
  void close() {
    if (n)
      bins[n]++;
    reads = writes = n = mem = 0;
  }
  void add(const Op &o, U width, bool renamed) {
    if (n == width || (writes & o.r) ||
        (!renamed && (o.w & (writes | reads))) || (mem && o.len))
      close();
    reads |= o.r;
    writes |= o.w;
    mem |= o.len;
    n++;
  }
};
struct Blocks {
  N words = 0, blocks = 0, sq = 0, loads = 0, stores = 0, br = 0, jal = 0,
    jalr = 0, alu = 0, upper = 0, raw = 0, war = 0, waw = 0, bins[6]{};
  U run = 0, r = 0, w = 0;
  bool end = false;
  Pack p[2][2];
  void close() {
    if (!run)
      return;
    bins[run == 1    ? 0
         : run == 2  ? 1
         : run <= 4  ? 2
         : run <= 8  ? 3
         : run <= 16 ? 4
                     : 5]++;
    blocks++;
    sq += N(run) * run;
    run = r = w = 0;
    for (auto &v : p)
      for (auto &pp : v)
        pp.close();
  }
  void add(const Op &o, bool leader) {
    if (end || leader)
      close();
    run++;
    words++;
    loads += o.load;
    stores += o.store;
    br += o.op == 99;
    jal += o.op == 111;
    jalr += o.op == 103;
    alu += o.op == 19 || o.op == 51;
    upper += o.op == 55 || o.op == 23;
    raw += bool(w & o.r);
    war += bool(r & o.w);
    waw += bool(w & o.w);
    r |= o.r;
    w |= o.w;
    end = o.ctrl;
    for (int i = 0; i < 2; i++)
      for (int k = 0; k < 2; k++)
        p[i][k].add(o, 2u << k, i);
  }
  void report(string t) {
    close();
#define FIELD(x) cout << t << #x << "=" << x << "\n"
    FIELD(words);
    FIELD(blocks);
    FIELD(sq);
    FIELD(loads);
    FIELD(stores);
    FIELD(br);
    FIELD(jal);
    FIELD(jalr);
    FIELD(alu);
    FIELD(upper);
    FIELD(raw);
    FIELD(war);
    FIELD(waw);
    for (int j = 0; j < 6; j++)
      cout << t << "bb" << j << "=" << bins[j] << "\n";
    for (int i = 0; i < 2; i++)
      for (int k = 0; k < 2; k++)
        for (int j = 1; j <= int(2 << k); j++)
          cout << t << (i ? "ren" : "strict") << (2 << k) << "g" << j << "="
               << p[i][k].bins[j] << "\n";
  }
};
// Timings are boundaries. Issue at t with unit latency can release a slot at
// t+1. Program-order reservation with younger instructions filling unused
// earlier slots is oldest-ready selection. Dispatch/retirement have identical
// bandwidth W. Indices wrap only after all earlier scheduling decisions in the
// ring are dead.
struct Schedule {
  U regs[32]{}, ret[64]{}, start[4]{}, last = 0, beyond = 0, seen = 0;
  struct Bucket {
    U t = 0, used = 0, mem = 0;
  } table[512];
  template <U W, U WIN, U LAT = 1, bool port = false, bool head = false>
  U step(const Op &o, U edge) {
    U i = seen++, d = max(start[i % W] + (i >= W), ret[i % WIN]);
    start[i % W] = d;
    U s = max(max(regs[o.a], regs[o.b]), max(edge, d));
    while (true) {
      require(s - d < 512, "ring horizon");
      auto &q = table[s % 512];
      if (q.t != s)
        q = {s, 0, 0};
      if (q.used < W && !(port && o.len && q.mem)) {
        q.used++;
        q.mem |= o.len;
        break;
      }
      s++;
    }
    U done = s + (head ? 6 : LAT);
    last = max(max(last, done), ret[(i + WIN - W) % WIN] + (i >= W));
    if (head) {
      last = max(last, beyond);
      if (o.len)
        beyond = last + 1;
    }
    ret[i % WIN] = last;
    if (o.d)
      regs[o.d] = head ? (o.load ? last + 2 : s + 4) : done;
    return done;
  }
};
// Per byte: time of last write, latest earlier read. Oracle knows the
// trace's addresses, but never waives a conflicting pair. Parallel reads OK.
enum { RAW, ORDER, W2N16, W2N32, W2N64, W4N16, W4N32, W4N64, PORT, FOUR, K };
struct Edge {
  U when[K]{};
  void join(const Edge &e) {
    for (int j = 0; j < K; j++)
      when[j] = max(when[j], e.when[j]);
  }
};
struct Loc {
  Edge write, read;
};
static Loc loc[bytes];
struct Machine {
  U depth[2][32]{}, span[2]{}, reg[32]{}, serial = 0;
  Schedule q[K], strict, head;
  void step(const Op &o, const Record &z) {
    require(z.rd == o.d, "wrong rd");
    Edge e;
    if (o.len) {
      require(reg[o.a] + o.offset == z.addr && z.addr - base <= bytes - o.len,
              "bad EA");
      if (o.store)
        require(z.mask == ((1u << o.len) - 1u), "bad store mask");
      for (U i = 0; i < o.len; i++) {
        auto &b = loc[z.addr - base + i];
        e.join(b.write);
        if (o.store)
          e.join(b.read);
      }
      // RAW critical path ignores store-store and read-store edges.
      if (o.store)
        e.when[RAW] = 0;
    }
    for (int i = 0; i < 2; i++) {
      U end = 1 + max(max(depth[i][o.a], depth[i][o.b]), e.when[i]);
      span[i] = max(span[i], end);
      if (o.d)
        depth[i][o.d] = end;
      e.when[i] = end;
    }
#define SIM(k, ...) e.when[k] = q[k].step<__VA_ARGS__>(o, e.when[k])
    SIM(W2N16, 2, 16);
    SIM(W2N32, 2, 32);
    SIM(W2N64, 2, 64);
    SIM(W4N16, 4, 16);
    SIM(W4N32, 4, 32);
    SIM(W4N64, 4, 64);
    SIM(PORT, 4, 32, 1, true);
    SIM(FOUR, 4, 32, 4);
    U at = strict.step<4, 32>(o, o.len ? serial : 0);
    if (o.len)
      serial = at;
    head.step<4, 32, 4, false, true>(o, 0);
    if (o.len)
      for (U i = 0; i < o.len; i++) {
        auto &b = loc[z.addr - base + i];
        if (o.store) {
          b.write = e;
          b.read = {};
        } else
          b.read.join(e);
      }
    if (o.d)
      reg[o.d] = z.data;
  }
  void report() {
    cout << "trueCP=" << span[0] << "\norderedCP=" << span[1] << "\n";
    for (int j = 0; j < 6; j++)
      cout << "w" << (j < 3 ? 2 : 4) << "n" << (16 << (j % 3)) << "="
           << q[W2N16 + j].last << "\n";
    cout << "onePort=" << q[PORT].last << "\nserialMem=" << strict.last
         << "\nlatFour=" << q[FOUR].last << "\nheadModel=" << head.last << "\n";
  }
};
#ifndef CH19_ILP_LIBRARY
int main(int argc, char **argv) {
  require(argc == 3, "image.code retire.raw");
  ifstream image(argv[1], ios::binary), trace(argv[2], ios::binary);
  require(image.good() && trace.good(), "open");
  Blocks s, d;
  Machine m;
  vector<Word> code;
  Word x;
  while (image.read((char *)&x, sizeof x)) {
    require(x.pc - base < bytes && !(x.pc & 3), "pc outside image");
    U i = (x.pc - base) / 4;
    code.resize(i + 1);
    code[i] = x;
    s.add(Op(x.inst), x.leader);
  }
  s.report("s");
  array<Record, 8192> z;
  while (trace.read((char *)z.data(), sizeof z) || trace.gcount()) {
    require(trace.gcount() % sizeof(Record) == 0, "partial record");
    for (size_t i = 0; i < trace.gcount() / sizeof(Record); i++) {
      auto &v = z[i];
      U id = (v.pc - base) / 4;
      require(id < code.size() && code[id].pc == v.pc &&
                  code[id].inst == v.inst,
              "code mismatch");
      Op op(v.inst);
      d.add(op, code[id].leader);
      m.step(op, v);
    }
  }
  require(d.words, "empty trace");
  d.report("d");
  m.report();
}
#endif
