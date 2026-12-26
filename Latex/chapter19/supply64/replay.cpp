// Correct-path sensitivity. This is a scheduler, never a DUT score.
// The read address, every intervening store and the next PC are known.
// Preserve the last older writer of every loaded byte. Read-before-write
// order is implied by in-order store effects. There is no speculative I/O.
#define CH19_ILP_LIBRARY
#include "../ilp/ilp.cpp"

constexpr U none = ~0u;
struct Token {
  U input[2], raw[4], issued, complete, latency, op;
  bool load, store, product, direct, unary, logic;
};
struct Plan {
  U limit, tickets, gap, banks, front, slow, policy = 0, outstanding = 0;
  U linked=0, width=4, intake=4, commit=4, back=4, admitWidth=4, ports=2;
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
    v.op=op.op;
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

  // offer independent grants first, then fill vacant issue slots
  // from true consumers of a ready integer in the same cycle.
  void issue() {
    U reads=0, offers=0, grants=0, producers[8]; bool primary[8];
    auto bypass=[&](U id) {
      if(ready(id))return true;
      for(U j=0;j<grants;++j) if(primary[j] && id==producers[j])return true;
      return false;
    };
    for(unsigned phase=0;phase<(policy && policy<5 ? 2:1);phase++){
      for(U i=done;i<num && grants<width;i++){
        auto &v=token(i);
        if(v.issued!=none)continue;
        bool link=!ready(v.input[0])||!ready(v.input[1]);
        if(link){
          if(!policy || (policy<5 && !phase))continue;
          if(!bypass(v.input[0])||!bypass(v.input[1]))continue;
          if(policy==1 && (!v.unary||!v.logic||v.input[0]!=producers[0]||producers[0]+1!=i))continue;
          if((policy==2||policy==5) && !v.direct)continue;
          if(policy==3 && !v.direct && v.op!=99)continue;
          if((policy==7||policy==8) && grants && i!=producers[0]+1)continue;
        } else if(phase)continue;
        if(v.load){
          if(reads>=ports)continue;
          bool blocked=false;
          for(U s:v.raw) if(s!=none&&s>=done) {
            auto &p=token(s); require(p.store,"alias");
            blocked|=p.issued==none||now<p.issued+2;
          }
          if(blocked)continue;
          ++reads;
        }
        producers[grants]=i;
        primary[grants]=!link && v.direct && (policy!=1||v.logic);
        v.issued=now;v.complete=now+(v.product?5:v.load?max(3u,gap):2);
        ++issued; ++grants;linked+=link;
      }
    }
  }
  void run(const vector<Record> &rc) {
    vector<U> writer(bytes, none);
    fill(renamed, renamed+32, none);
    while (done < rc.size()) {
      U free = limit - (num-done), sq = tickets-outstanding;
      U served = 0;
      bool store = false;
      while (done < num && served < commit) {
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
      U taken=0;
      for (U i = 0; i < min(intake,free) && num < rc.size(); ++i) {
        const Record &x = rc[num];
        if ((x.inst & 127) == 35) {
          if (!sq) break;
          --sq;
        }
        admit(x,writer);
        if (front && num < rc.size() && x.pc+4 != rc[num].pc && ++taken>=front) break;
      }
      require(++now < 100000000, "deadlock");
    }
    require(issued == done && done == rc.size(), "lost operation");
    cout<<limit<<','<<tickets<<','<<front<<','<<policy<<','<<width<<','<<intake<<','<<commit<<','<<ports<<','<<done<<','<<now<<','<<linked<<','<<double(done)/now<<endl;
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
  cout<<"window,sq,blocks,links,issue,intake,retire,ports,retired,clocks,linked,ipc"<<endl;
  for(auto policy:{1,2,3,4,5,6,7,0}) for(auto front:{0,2,1}) {
    if ((policy==0||policy==2||policy==3||policy==5||policy==7) && front!=0)continue;
    Plan p{64,8,1,0,U(front),0,U(policy)};
    p.run(trace);
  }
  for(auto policy:{1,6}) for(auto kind:{0,1,2,3,4,5,6,7}) {
    Plan p{64,8,1,0,2,0,U(policy)};
    if(kind==0||kind==1||kind==4)p.limit=128;
    if(kind==1||kind==2||kind==4)p.tickets=16;
    if(kind==3||kind==4)p.ports=4;
    if(kind>=5)p.intake=6;
    if(kind>=6)p.width=6;
    if(kind>=7)p.commit=6;
    p.run(trace);
  }
}