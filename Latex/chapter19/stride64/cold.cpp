#include <array>
#include <cassert>
#include <cstdint>
#include <cstdio>
struct Record {
  uint32_t pc, w, rd, v, addr, mask, data;
};
struct Pattern {
  unsigned char h[256]{}, counters[256][4]{};
  unsigned missed = 0;
  explicit Pattern(bool last = false) {
    for (auto &x : counters)
      for (int k = 0; k < 4; k++)
        x[k] = 1 + (last && k % 2);
  }
  void record(unsigned pc, bool taken, bool timed) {
    const auto i = (pc >> 2) & 255;
    auto &b = counters[i][h[i]];
    missed += timed && ((b >= 2) != taken);
    if (taken && b < 3)
      ++b;
    if (!taken && b)
      --b;
    h[i] = (h[i] * 2 + taken) % 4;
  }
};
int main(int argc, char **argv) {
  Record a{}, b;
  unsigned i = 0;
  Pattern cold, last(true);
  while (fread(&b, sizeof b, 1, stdin)) {
    if ((a.w & 127) == 99) {
      bool timed = (argc == 1 || (i > 11291 && i <= 27864629));
      cold.record(a.pc, b.pc != a.pc + 4, timed);
      last.record(a.pc, b.pc != a.pc + 4, timed);
    }
    a = b;
    ++i;
  }
  if (argc != 1)
    assert(i == 27865900 && cold.missed == 291046);
  std::printf("%u,%u,%u\n", i, cold.missed, last.missed);
}
