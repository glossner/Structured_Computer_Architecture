// Known-path sensitivity. Reuse the trace reader and RV32 operand decode.
// The logged address is the first accessed byte. Stores only calculate
// address/data in issue. They cannot alter memory before ordered commit.
#include <unordered_map>
#define CH19_ILP_LIBRARY
#include "../ilp/ilp.cpp"

struct Token {
  U seq, issue, earliest, a, b, packet, lane, raw[4]{};
  bool load, store, product, ctrl, early;
};
struct Plan {
  const char *name;
  U size, supply, across, bubble, shortLoad, pool;
  // supply 0 packet + turn, 1 packet, 2 same packets with individual
  // slot credits, 3 four consecutive correct-path operations per clock, 4 also rotate admission by sequence.
  // A three-clock ordinary use is an intermediate sensitivity case.
  U ordinary = 5;
  static constexpr U none = ~0u;
  U num = 0, done = 0, now = 0, packets = 0, crossings = 0;
  U next = 0, hold = 0, granted = 0, rename[32]{};
  unordered_map<U,U> writer;
  Token q[256]{};
  Token &at(U k) { return q[k & 255]; }
  bool ready(U src, bool early) {
    if (src==none || src<done) return true;
    auto &s = at(src);
    return s.issue != none && now >= s.issue +
      (s.load ? (early || shortLoad ? 2 : ordinary) : s.product ? 5 : 1);
  }
  void commit() {
    if (done == num || now < hold) return;
    auto first = at(done).packet;
    bool crossed = false;
    for (U n = 0; n<4 && done < num; ++n) {
      auto &e = at(done);
      if (e.earliest > now) break;
      if (e.packet != first && (!across || (across==1 &&
          (e.packet>first+1 || e.ctrl || e.store)))) break;
      if(e.packet!=first && !crossed) { ++crossings; crossed=true; }
      ++done;
      if (e.store) { hold=now+1+bubble; break; }
    }
  }
  void admit(Record r, U group, U lane) {
    Op op(r.inst);
    require(op.d==r.rd, "unexpected destination");
    auto &e=at(num);
    e={num,none,none,rename[op.a],rename[op.b],group,lane};
    e.load=op.load; e.store=op.store; e.ctrl=op.ctrl;
    e.product=op.op==51 && (r.inst>>25)==1;
    e.early=e.load || op.op==99;
    if(op.d) rename[op.d]=num;
    for (U j=0;j<4;j++) {
      e.raw[j]=none;
      if(j<op.len) {
        auto &w=writer[r.addr+j];
        if (e.load && w) e.raw[j]=w-1;
        if (e.store) w=num+1;
      }
    }
    ++num;
  }
  void issue() {
    U busy=0, ports=0, count=0, loads=0, stores=0;
    for(U i=done; i<num && count<4;i++) {
      auto &e=at(i);
      if(e.issue!=none || (!pool && (busy & (1u<<e.lane))) ||
          (e.store && stores) || (e.load && (loads==2 ||
           (!pool && (ports & (1u<<(e.lane&1))))))) continue;
      if(!ready(e.a,e.early) || !ready(e.b,e.early)) continue;
      bool blocked=false;
      for (auto dep:e.raw) if(dep!=none && dep>=done) {
        auto &s=at(dep);
        require(s.seq==dep && s.store,"overwritten store");
        blocked |= s.issue==none || now<s.issue+2;
      }
      if(blocked) continue;
      e.issue=now; e.earliest=now+(e.product ? 8 : 6);
      ++granted; ++count;
      busy|=1u<<e.lane; if(e.load) {ports|=1u<<(e.lane&1);++loads;}
      if(e.store) ++stores;
    }
  }
  void run(const string &path,U begin,U end) {
    ifstream source(path, ios::binary);
    source.seekg(begin*sizeof(Record));
    Record nextWord{};
    require(bool(source.read(reinterpret_cast<char*>(&nextWord),sizeof nextWord)),"empty trace");
    const U total=end-begin;
    auto has=[&](){return num<total;};
    fill(rename,rename+32,none);
    while(done<end-begin) {
      commit();
      if(has() && next<=now &&
         (supply>=2 || num==done || packets-at(done).packet<size/4)) {
        U group=packets++;
        bool taken=false;
        for(U i=0;i<4 && has() && num-done<size;i++) {
          auto r=nextWord;
          if (num+1 < total) {
            require(bool(source.read(reinterpret_cast<char*>(&nextWord),sizeof nextWord)),"short trace");
            taken = Op(r.inst).ctrl && nextWord.pc != r.pc+4;
          } else taken = false;
          admit(r,group,supply==4 ? (num&3u) : i);
          if(taken && supply<3) {
            if(!supply) next=now+2;
            break;
          }
        }
      }
      issue();
      require(++now<100000000,"deadlock");
    }
    require(granted==end-begin && granted==done,"lost operation");
    cout<<name<<','<<size<<','<<supply<<','<<across<<','<<bubble<<','
        <<shortLoad<<','<<pool<<','<<done<<','<<now<<','<<crossings<<endl;
  }
};
int main(int argc,char **argv) {
  require(argc==2 || argc==3,"supply official GU raw trace and optional cohort");
  if (argc==3) {
    const string key=argv[2];
    require(key=="gzu" || key=="gzu-validation", "unknown timer");
    const bool perf=key=="gzu";
    const U start=perf ? 11291 : 11382, end=perf ? 27864629 : 27891795;
    cout<<"key,ordinary,plan,capacity,supply,cross,store_gap,fast_load,pool,retired,clocks,crossings\n";
    for (U slots : {64,128}) {
      for (U latency : {5,3,2}) {
        for (U pool : {0,1}) {
          // Both allow slot-level release and continuous, rotating admission.
          // Pool additionally drops bank affinity and port parity.
          Plan p{pool ? "pooled" : "rotate",slots,4,2,0,U(latency==2),pool};
          p.ordinary=latency;
          cout<<key<<','<<latency<<',';
          p.run(argv[1],start,end);
        }
      }
    }
    return 0;
  }
  cout<<"plan,capacity,supply,cross,store_gap,fast_load,pool,retired,clocks,crossings\n";
  Plan plans[]={
    {"packet",64,0,0,1,0,0},{"splice",64,0,1,1,0,0},
    {"suffix",64,0,1,0,0,0},{"rapid",64,0,1,1,1,0},
    {"both",64,0,1,0,1,0},{"cross",64,0,2,0,1,0},
    {"turn",64,1,2,0,1,0},{"credits",64,2,2,0,1,0},
    {"packed",64,3,2,0,1,0},{"pool",64,3,2,0,1,1},
    {"deeper",128,3,2,0,1,1},{"deepest",256,3,2,0,1,1},
    {"wide_row",128,0,1,1,0,0},{"pooled_only",64,0,1,1,0,1},
    {"turn_only",64,1,1,1,0,0},{"turn_suffix",64,1,1,0,0,0},
    {"turn_both",64,1,1,0,1,0},{"turn_pool",64,1,1,0,1,1},
    {"rotated",64,4,2,0,1,0}};
  for(auto &p:plans) p.run(argv[1],11291,27864629);
}
