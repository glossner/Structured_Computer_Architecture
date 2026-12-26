// Architectural retirement constraints shared by the four-wide presets.
// Counts instruction groups, not simulated cycles. Input is the full GU
// performance stream. Its final timed instruction is a call, not a store.
#include <array>
#include <cstdint>
#include <iostream>
#include <stdexcept>
struct Record {
  uint32_t pc, inst, rd, data, address, mask, write;
};
static_assert(sizeof(Record) == 28);

struct Groups {
  unsigned occupied = 0;
  std::array<uint64_t, 5> bins{};
  void close() {
    if (occupied) ++bins[occupied];
    occupied = 0;
  }
  void append(bool cut) {
    if (cut || occupied == 4) close();
    ++occupied;
  }
  void print(const char *rule) {
    close();
    uint64_t words = 0, clocks = 0;
    std::cout << rule;
    for (int i = 1; i <= 4; ++i) {
      words += i*bins[i];
      clocks += bins[i];
      std::cout << ',' << bins[i];
    }
    std::cout << ',' << words << ',' << clocks << '\n';
  }
};

int main() {
  Record r{}, prev{};
  unsigned index = 0, stores = 0, jumps = 0;
  Groups width, packet, terminal;
  while (std::cin.read(reinterpret_cast<char *>(&r), sizeof r)) {
    if (index >= 11291 && index < 27864629) {
      const bool interior = index > 11291;
      const bool redirected = interior && prev.pc + 4 != r.pc;
      const bool store = interior && (prev.inst & 127) == 35;
      stores += store;
      jumps += redirected;
      width.append(false);
      packet.append(redirected);
      terminal.append(redirected || store);
    }
    ++index;
    prev = r;
  }
  if (index != 27865900 || stores != 1427631 || !std::cin.eof())
    throw std::runtime_error("expected the GU performance record envelope");
  std::cerr << "stores=" << stores << " nonsequential=" << jumps << '\n';
  std::cout << "rule,one,two,three,four,retired,groups\n";
  width.print("width");
  packet.print("packet");
  terminal.print("terminal");
}
