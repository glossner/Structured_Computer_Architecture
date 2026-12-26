// A relaxation, separate from the finite-supply, alias-aware scheduler.
// Use the same record decoder and minimum finish delays as ../lsu/bounds.cpp.
#define CH19_ILP_LIBRARY
#include "../ilp/ilp.cpp"

struct Rule {
  const char *name;
  U rows, load, other;
  bool packets, gap, cross;
  U retired[512]{}, ready[32]{}, ordinary[32]{}, last = 0;

  void step(U i, U floor, const Op &op, bool product, bool cut, bool store) {
    // Ignore all competition for lanes, all alias edges and all front-end
    // delays. After the free prefix, a grant cannot predate the retirement
    // that first makes its window position available.
    if (i < 4 * rows)
      return;
    const auto *values = (op.load || op.op == 99) ? ready : ordinary;
    const U grant = max(
        {values[op.a], values[op.b], floor ? retired[(floor - 1) % 512] : 0u});
    if (op.d) {
      const U gap = product ? 5u : 1u;
      ready[op.d] = grant + (op.load ? load : gap);
      ordinary[op.d] = grant + (op.load ? other : gap);
    }
    // A discontinuity can be crossed only in a cross-row design. Preserve
    // serialization behind an ordered store independently from occupancy.
    const U separation = store && gap ? 2u : U((!cross && cut) || store);
    last = max({last + separation, grant + (product ? 8u : 6u),
                retired[(i - 4) % 512] + 1});
    retired[i % 512] = last;
  }
};

int main() {
  vector<Rule> models;
  for (U n : {16, 32, 64}) {
    for (U delay : {5, 2}) {
      models.push_back({"spark", n, 2, delay, true, true, false});
      models.push_back({"cross", n, 2, delay, true, true, true});
      models.push_back({"cross_resume", n, 2, delay, true, false, true});
      models.push_back({"packed", n, 2, delay, false, true, true});
      models.push_back({"packed_resume", n, 2, delay, false, false, true});
    }
  }
  constexpr U begin = 11291, end = 27864629;
  U first[512]{}, run = 0, pos = 0;
  Record r{}, prev{};
  while (cin.read(reinterpret_cast<char *>(&r), sizeof r)) {
    if (pos >= begin && pos < end) {
      U i = pos - begin;
      const bool cut = i && prev.pc + 4 != r.pc,
                 store = i && (prev.inst & 127) == 35;
      if (cut)
        run = i;
      // Storage rows can contain a store AND its younger suffix.
      // Only a nonsequential PC forces a fresh storage row here.
      // Release and grant may coincide in this optimistic calculation.
      first[i % 512] = max(run, i >= 3 ? i - 3 : 0u);
      U oldest[65]{};
      oldest[0] = i + 1;
      for (U j = 1; j <= 64; j++)
        oldest[j] = oldest[j - 1] ? first[(oldest[j - 1] - 1) % 512] : 0;
      Op op(r.inst);
      require(op.d == r.rd, "destination mismatch");
      const bool product = op.op == 51 && (r.inst >> 25) == 1;
      for (auto &m : models) {
        const U floor = m.packets            ? oldest[m.rows]
                        : i + 1 > 4 * m.rows ? i + 1 - 4 * m.rows
                                             : 0u;
        m.step(i, floor, op, product, cut, store);
      }
    }
    ++pos;
    prev = r;
  }
  require(pos == 27865900 && cin.eof(), "wrong GU stream");
  cout << "rule,window,pointer,other,retired,floor_clocks\n";
  for (const auto &m : models)
    cout << m.name << ',' << 4 * m.rows << ',' << m.load << ',' << m.other
         << ',' << end - begin << ',' << m.last << '\n';
}
