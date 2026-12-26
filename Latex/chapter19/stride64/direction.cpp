#include <cassert>
#include <cstdint>
#include <cstdio>
#include <vector>
struct Record {
  uint32_t pc, w, rd, v, addr, mask, data;
};
struct Test {
  unsigned n, h;
  bool global;
  std::vector<unsigned char> counters;
  std::vector<unsigned> history;
  unsigned miss = 0;
  Test(unsigned n, unsigned h, bool g)
      : n(n), h(h), global(g), counters(n << h, 1), history(g ? 1 : n) {}
  void train(unsigned pc, bool taken, bool measure) {
    const auto slot = (pc >> 2) & (n - 1);
    auto &prev = history[global ? 0 : slot];
    auto &c = counters[(slot << h) + prev];
    miss += measure && ((c >= 2) != taken);
    if (taken && c < 3)
      ++c;
    if (!taken && c)
      --c;
    prev = ((prev << 1) | taken) & ((1u << h) - 1);
  }
};
int main() {
  std::vector<Test> t;
  for (bool global : {false, true})
    for (unsigned n : {64, 128, 256, 512, 1024})
      for (unsigned h : {0, 1, 2, 3, 4, 6, 8, 10})
        if (!global || h)
          t.emplace_back(n, h, global);
  Record a{}, b;
  int i = 0, count = 0;
  while (fread(&b, sizeof b, 1, stdin)) {
    if ((a.w & 127) == 99) {
      bool timed = i > 11291 && i <= 27864629;
      count += timed;
      for (auto &s : t)
        s.train(a.pc, b.pc != a.pc + 4, timed);
    }
    a = b;
    ++i;
  }
  assert(count == 4803495 && i == 27865900 && t[0].miss == 444501);
  puts("type,pc_entries,history,counters,misses");
  for (auto &s : t)
    printf("%s,%u,%u,%zu,%u\n", s.global ? "global" : "local", s.n, s.h,
           s.counters.size(), s.miss);
}
