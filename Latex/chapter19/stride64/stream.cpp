#include <cassert>
#include <cstdint>
#include <cstdio>
struct R {
  uint32_t pc, w, rd, v, a, m, d;
};
struct Stat {
  int n, ld, st, br, taken, mul, x, link, ptr;
} pc[16384];
int main() {
  R r, prev{};
  R reg[32]{};
  int i = 0;
  while (fread(&r, 28, 1, stdin)) {
    if (i >= 11291 && i < 27864629) {
      auto op = r.w & 127, w = r.w;
      assert(r.pc >= 0x80000000 && r.pc < 0x80010000);
      auto &p = pc[(r.pc & 65535) >> 2];
      p.n++;
      p.ld += op == 3;
      p.st += op == 35;
      p.br += op == 99;
      p.mul += op == 51 && (w >> 25) == 1;
      if (i > 11291 && prev.pc + 4 != r.pc)
        pc[(prev.pc & 65535) >> 2].taken++;
      auto a = (w >> 15) & 31, b = (w >> 20) & 31;
      if (op == 3 || op == 19 || op == 35 || op == 51 || op == 99 ||
          op == 103) {
        if (a && (reg[a].w & 127) == 3) {
          p.x++;
          p.ptr += op == 3;
          if (op == 3 && r.rd == a)
            p.link++;
        }
      }
      if ((op == 35 || op == 51 || op == 99) && b && (reg[b].w & 127) == 3)
        p.x++;
    }
    prev = r;
    if (r.rd) {
      reg[r.rd] = r;
    }
    i++;
  }
  assert(i == 27865900);
  puts("pc,retired,load,store,branch,taken,product,load_edges,self_chase,load_"
       "chain");
  for (int j = 0; j < 16384; j++)
    if (pc[j].n) {
      auto p = pc[j];
      printf("%x,%d,%d,%d,%d,%d,%d,%d,%d,%d\n", 0x80000000 + 4 * j, p.n, p.ld,
             p.st, p.br, p.taken, p.mul, p.x, p.link, p.ptr);
    }
}
