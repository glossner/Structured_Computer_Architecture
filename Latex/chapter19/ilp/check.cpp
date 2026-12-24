// Independent functional replay of these nine RV32I opcode classes.
// The linked-word verifier first rejects illegal subopcodes. No privileged
// state.
#include <cstdint>
#include <fstream>
#include <iostream>
#include <stdexcept>
using U = uint32_t;
using S = int32_t;
constexpr U base = 0x80000000u, size = 1 << 22;
unsigned char mem[size];
U regs[32], pc = base;
U sx(U v, U bits) {
  U sign = 1u << (bits - 1);
  return (v ^ sign) - sign;
}
U load(U a, U n) {
  if (a - base > size - n)
    throw std::runtime_error("load range");
  U v = 0;
  for (U i = 0; i < n; i++)
    v |= U(mem[a - base + i]) << (8 * i);
  return v;
}
struct R {
  U pc, w, rd, data, addr, mask, store;
};
int main(int argc, char **argv) {
  if (argc != 5)
    return 1;
  std::ifstream image(argv[1], std::ios::binary),
      trace(argv[2], std::ios::binary);
  image.read(reinterpret_cast<char *>(mem), size);
  if (!image.gcount() || !image.eof())
    return 1;
  U host = std::stoul(argv[3]), goal = std::stoul(argv[4]);
  uint64_t count = 0;
  R record;
  bool done = false;
  while (trace.read(reinterpret_cast<char *>(&record), sizeof record)) {
    if (done)
      throw std::runtime_error("after tohost");
    U w = load(pc, 4), op = w & 127, f = w >> 12 & 7, d = w >> 7 & 31,
      a = regs[w >> 15 & 31], b = regs[w >> 20 & 31];
    U next = pc + 4, v = 0, addr = 0, mask = 0, store = 0,
      imm = sx(w >> 20, 12);
    switch (op) {
    case 55:
      v = w & ~4095u;
      break;
    case 23:
      v = pc + (w & ~4095u);
      break;
    case 111:
      v = next;
      next = pc + sx((w >> 31 << 20) | (w & 0xff000) | ((w >> 20 & 1) << 11) |
                         ((w >> 21 & 1023) << 1),
                     21);
      break;
    case 103:
      v = next;
      next = (a + imm) & ~1u;
      break;
    case 99: {
      d = 0;
      bool take = f < 2 ? a == b : f < 6 ? S(a) < S(b) : a < b;
      if (take != bool(f & 1))
        next = pc + sx((w >> 31 << 12) | ((w >> 7 & 1) << 11) |
                           ((w >> 25 & 63) << 5) | ((w >> 8 & 15) << 1),
                       13);
      break;
    }
    case 3: {
      U n = 1u << (f & 3);
      addr = a + imm;
      v = load(addr, n);
      if (f < 4)
        v = sx(v, 8 * n);
      break;
    }
    case 35: {
      U n = 1u << f;
      addr = a + sx((w >> 25 << 5) | d, 12);
      mask = (1u << n) - 1;
      store = b;
      d = 0;
      if (addr - base > size - n)
        throw std::runtime_error("store range");
      for (U i = 0; i < n; i++)
        mem[addr - base + i] = b >> (8 * i);
      if (n < 4)
        store &= (1u << (8 * n)) - 1;
      if (n == 4 && addr == host && store) {
        if (store != goal)
          throw std::runtime_error("result");
        done = true;
      }
      break;
    }
    case 19:
    case 51:
      if (op == 19)
        b = imm;
      switch (f) {
      case 0:
        v = (op == 51 && (w >> 30 & 1)) ? a - b : a + b;
        break;
      case 1:
        v = a << (b & 31);
        break;
      case 2:
        v = S(a) < S(b);
        break;
      case 3:
        v = a < b;
        break;
      case 4:
        v = a ^ b;
        break;
      case 5:
        v = (w >> 30 & 1) ? U(S(a) >> (b & 31)) : a >> (b & 31);
        break;
      case 6:
        v = a | b;
        break;
      case 7:
        v = a & b;
        break;
      }
      break;
    default:
      throw std::runtime_error("unsupported instruction");
    }
    if (d)
      regs[d] = v;
    else
      v = 0;
    if (pc != record.pc || w != record.w || d != record.rd ||
        v != record.data || addr != record.addr || mask != record.mask ||
        (store != record.store && mask == 15)) {
      std::cerr << "record " << count << std::hex << " pc " << pc
                << " expected word " << w << " data " << v << " store " << store
                << " recorded " << record.pc << " " << record.w << " "
                << record.data << " " << record.store << "\n";
      return 2;
    }
    if (mask == 1 && (record.store & 255) != store)
      return 3;
    if (mask == 3 && (record.store & 65535) != store)
      return 4;
    pc = next;
    count++;
  }
  if (!done || trace.gcount())
    return 5;
  std::cout << count << '\n';
}
