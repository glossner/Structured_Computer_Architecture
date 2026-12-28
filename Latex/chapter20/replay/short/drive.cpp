// Drive the isolated short block in its original generated RTL. Sample after
// each rising edge.
#include "VInletShort.h"

#include <iostream>
int main(int argc, char **argv) {
  Verilated::commandArgs(argc, argv);
  VInletShort d;
  unsigned x[25], n = 0;
  std::cin >> std::hex;
  std::cout << std::hex;
  while (std::cin >> x[0]) {
    for (unsigned i = 1; i < 25; i++)
      if (!(std::cin >> x[i]))
        return 2;
    d.reset = x[0];
    d.io_op_valid = x[1];
    for (int i = 0; i < 4; i++) {
      d.io_op_bits_a[i] = x[2 + i];
      d.io_op_bits_b[i] = x[6 + i];
      d.io_op_bits_c[i] = x[10 + i];
      d.io_addend[i] = x[21 + i];
    }
    d.io_op_bits_inst = x[14];
    d.io_op_bits_tag = x[15];
    d.io_op_bits_shape_wide = x[16];
    d.io_op_bits_shape_half = x[17];
    d.io_op_bits_shape_vl = x[18];
    d.io_op_bits_shape_start = x[19];
    d.io_op_bits_frm = x[20];
    d.clock = 0;
    d.eval();
    d.clock = 1;
    d.eval();
    auto emit = [](unsigned valid, unsigned tag, unsigned flags,
                   const auto &data) {
      std::cout << valid << ' ' << tag << ' ' << flags << ' ';
      for (int i = 0; i < 4; i++)
        std::cout << data[i] << ' ';
    };
    emit(d.io_out_0_valid, d.io_out_0_bits_tag, d.io_out_0_bits_flags,
         d.io_out_0_bits_data);
    emit(d.io_out_1_valid, d.io_out_1_bits_tag, d.io_out_1_bits_flags,
         d.io_out_1_bits_data);
    emit(d.io_out_2_valid, d.io_out_2_bits_tag, d.io_out_2_bits_flags,
         d.io_out_2_bits_data);
    std::cout << '\n';
    ++n;
  }
  d.final();
  return n == 16384 ? 0 : 3;
}
