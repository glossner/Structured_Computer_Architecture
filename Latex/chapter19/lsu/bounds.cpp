// Same 28-byte Spike records as the CoreMark100 study, little-endian host.
// Relaxation only. In particular, no access may use this scheduler as RTL.
#define CH19_ILP_LIBRARY
#include "../ilp/ilp.cpp"

struct Limit {
  U value[32]{}, retired[32]{}, last=0;
  void step(U i, const Op& op, bool product, U aluGap, U loadGap, U productGap) {
    // A resident instruction cannot have issued before an instruction
    // 32 positions older retired. Ignore all additional allocation costs.
    const U issue = max({value[op.a], value[op.b], retired[i % 32]});
    const U gap = op.load ? loadGap : product ? productGap : aluGap;
    if (op.d) value[op.d] = issue + gap;
    last = max(last, issue + (product ? 8u : 6u));
    if (i >= 4) last = max(last, retired[(i-4)%32] + 1);
    retired[i%32] = last;
  }
};

int main(int argc, char** argv) {
  require(argc == 4, "bounds spike.raw begin end");
  const U begin = stoul(argv[2]), end = stoul(argv[3]);
  require(end > begin+32, "empty interval");
  ifstream raw(argv[1], ios::binary);
  // Give away the first window, including all values it produced. This
  // permits producers already in flight before the first timed retirement.
  raw.seekg((begin+32ull)*sizeof(Record));
  Limit real, noLoadDelay, fasterAlu, both, best;
  for (U i=0; i<end-begin-32; ++i) {
    Record r;
    require(bool(raw.read(reinterpret_cast<char*>(&r),sizeof r)), "truncated trace");
    Op op(r.inst);
    require(!op.d || op.d == r.rd, "destination decode");
    const bool product = op.op == 51 && (r.inst>>25)==1;
    real.step(i,op,product,4,5,5);
    noLoadDelay.step(i,op,product,4,0,5);
    fasterAlu.step(i,op,product,2,5,5);
    both.step(i,op,product,2,2,5);
    best.step(i,op,product,1,1,1);
  }
  cout << "retired,alu4_load5,alu4_load0,alu2_load5,alu2_load2,unit\n"
       << end-begin << ',' << real.last << ',' << noLoadDelay.last << ','
       << fasterAlu.last << ',' << both.last << ',' << best.last << '\n';
}
