// Correct-path sensitivity. This is a scheduler, never a DUT score.
// The read address, every intervening store and the next PC are known.
// Preserve the last older writer of every loaded byte. Read-before-write
// order is implied by in-order store effects. There is no speculative I/O.
#define CH19_ILP_LIBRARY
#include "../ilp/ilp.cpp"

constexpr U none = ~0u;
struct Token {
  U input[2], raw[4], issued, complete, latency;
  bool load, store, product, direct, unary, logic;
};
struct Plan {
  U limit, tickets, gap, banks, front, slow, policy = 0, outstanding = 0;
  U linked=0;
  U now = 0, num = 0, done = 0, renamed[32]{};
  U issued = 0;
  Token buf[128]{};
  Token& token(U i) { return buf[i & 127]; }
  bool ready(U t) {
    if (t == none || t < done) return true;
    auto &v = token(t);
    return v.issued != none && now >= v.issued + v.latency;
  }
  void admit(const Record &x, vector<U> &writer) {
    Op op(x.inst);
    require(op.d == x.rd, "wrong destination");
    auto &v = token(num);
    v.input[0] = renamed[op.a];
    v.input[1] = renamed[op.b];
    if (x.rd) renamed[x.rd] = num;
    v.load = op.load;
    v.store = op.store;
    v.product = op.op == 51 && (x.inst >> 25) == 1;
    v.issued = v.complete = none;
    U opcode=x.inst&127;
    v.direct = x.rd && (opcode==19 || (opcode==51 && !v.product) || opcode==55 || opcode==23);
    v.unary = opcode==19;
    U fn=(x.inst>>12)&7;
    v.logic = (opcode==19 || (opcode==51 && !v.product)) && (fn==1 || fn>=4);
    v.latency = v.load ? gap : v.product ? 5 : 1;
    for (U j = 0; j < 4; ++j) {
      v.raw[j] = none;
      if (j >= op.len) continue;
      U at = x.addr + j - base;
      require(at < bytes, "outside local memory");
      if (v.load) v.raw[j] = writer[at];
      else writer[at] = num;
    }
    if (v.store) ++outstanding;
    ++num;
  }
  void issue() {
    U marks = 0, reads = 0, offers = 0, j=none, grants=0;
    for (U i = done; i < num && offers < 4; ++i) {
      auto &v = token(i);
      U lane = 1u << (i & 3);
      if (v.issued != none || (banks && (lane & marks)) ||
          !ready(v.input[0]) || !ready(v.input[1])) continue;
      bool blocked = false;
      if (v.load) {
        for (U s : v.raw) if (s != none && s >= done) {
          auto &producer = token(s);
          require(producer.store, "stale alias");
          blocked |= producer.issued == none || now < producer.issued + 2;
        }
      }
      if (blocked) continue;
      ++offers;
      marks |= lane;
      if (v.load && reads++ >= 2) continue; // no second search
      if(!grants || (policy==2 && j==none)){
        if(v.direct && (policy!=3 || v.logic) && i+1<num){
          auto &w=token(i+1);
          if(w.unary && (policy!=3 || w.logic) && w.issued==none && w.input[0]==i) j=i+1;
        }
      }
      ++grants;
      v.issued = now;
      v.complete = now + (v.product ? 5 : v.load ? max(3u,gap) : 2);
      ++issued;
    }
    if(policy && grants<4 && j!=none && token(j).issued==none){
      token(j).issued=now;
      token(j).complete=now+2;
      ++issued;
      ++linked;
    }
  }
  void run(const vector<Record> &rc) {
    vector<U> writer(bytes, none);
    fill(renamed, renamed+32, none);
    while (done < rc.size()) {
      U free = limit - (num-done), sq = tickets-outstanding;
      U served = 0;
      bool store = false;
      while (done < num && served < 4) {
        auto &v = token(done);
        if (v.complete > now || (store && v.store)) break;
        if (v.store) {
          --outstanding;
          store = true;
        }
        ++served;
        ++done;
        if (slow && store) break;
      }
      issue();
      for (U i = 0; i < min(4u,free) && num < rc.size(); ++i) {
        const Record &x = rc[num];
        if ((x.inst & 127) == 35) {
          if (!sq) break;
          --sq;
        }
        admit(x,writer);
        if (front && num < rc.size() && x.pc+4 != rc[num].pc) break;
      }
      require(++now < 100000000, "deadlock");
    }
    require(issued == done && done == rc.size(), "lost operation");
    cout << limit << ',' << tickets << ',' << gap << ',' << banks << ','
         << front << ',' << slow << ',';
#ifdef COMPARE_LINKS
    cout << policy << ',' << done << ',' << now << ',' << linked << endl;
#else
    cout << done << ',' << now << endl;
#endif
  }
};
int main(int argc, char** argv) {
  require(argc == 4,"need GU rtl.raw and zero-based begin and exclusive end indices");
  U begin = stoul(argv[2]), end = stoul(argv[3]);
  require(begin < end && end < 30000000,"bad interval");
  vector<Record> trace(end-begin);
  ifstream f(argv[1],ios::binary);
  f.seekg(begin*sizeof(Record));
  require(bool(f.read(reinterpret_cast<char*>(trace.data()), trace.size()*sizeof(Record))),"short stream");
#ifdef COMPARE_LINKS
  cout << "window,stores,gap,banks,stop_at_taken,stop_at_store,policy,retired,clocks,linked\n";
  // 0 normal, 1 allow any integer operation in grant zero, 2 any earlier
  // grant, 3 only Boolean and shift producers/consumers from grant zero.
  // All keep four lanes. Only OP-IMM consumers may take the bypass.
  for(U front: {0u,1u}) for(U policy: {0u,1u,2u,3u}) {
    Plan p{64,8,1,0,front,0,policy};
    p.run(trace);
  }
#else
  cout << "window,stores,gap,banks,stop_at_taken,stop_at_store,retired,clocks\n";
  Plan plans[] = {{64,8,5,1,0,1},{64,8,2,1,0,1},{64,8,2,1,0,0},
                  {64,8,2,0,0,0},{64,8,2,0,1,0},{128,8,2,0,0,0},
                  {64,16,2,0,0,0},{128,16,2,0,0,0},{64,8,1,0,0,0},{64,16,1,0,0,0}};
  for (auto &p: plans) p.run(trace);
#endif
}
