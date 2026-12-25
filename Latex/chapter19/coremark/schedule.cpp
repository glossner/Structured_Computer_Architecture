// Known-path experiments on full reset traces. The old 32-entry schedules
// retain their setup history. The bounds grant a free 32-word prefix.
#define CH19_ILP_LIBRARY
#include "../ilp/ilp.cpp"

struct Times {
  U retire[32]{}, admit[4]{}, value[32]{}, last = 0, memory = 0;
  U admission(U i) {
    return admit[i%4] = max(admit[i%4] + (i>=4), retire[i%32]);
  }
  U commit(U i,U ready) {
    return retire[i%32] = last = max({last, ready, retire[(i+28)%32] + (i>=4)});
  }
};

// Earliest possible retirement under a subset of the real constraints.
// Unlimited issue, perfect inputs at entry, no row/bank/name restrictions.
// Only accessed bytes at retirement. No speculation around an unknown alias.
struct Floor : Times {
  void step(U i, const Op &o, bool mul, U gap) {
    if (i<32) return;
    i -= 32;  // reset the four-wide admission/commit clocks at this point
    U grant = max({admission(i),value[o.a],value[o.b]});
    U finish = commit(i,max(grant+6, o.len ? memory : 0u));
    if(o.len) memory=finish+1;
    if(o.d) value[o.d]=o.load ? finish+2 : grant+(mul?5:gap);
  }
};

// Even more optimistic sensitivity. Keep only true register dependencies
// through loads and the in-order commit frontier. No issue/commit width,
// non-load latency, admission or port constraints after the free prefix.
struct LoadChain {
  U value[32]{}, last = 0;
  void step(U i, const Op &o) {
    if (i<32) return;
    U available = max(value[o.a], value[o.b]);
    last=max(last, available + (o.load ? 6 : 0));
    if(o.d) value[o.d]=o.load ? last+2 : available;
  }
};

struct Schedule32 : Times {
  // The early modes have a single access reservation per clock, address
  // knowledge and a store buffer. Reads to the same byte may overlap.
  struct Byte {U write, read;};
  Byte mem[bytes];
  Schedule::Bucket slots[512]{};
  U start=0, port[512]{}, storesDone=0;
  struct Counts {
    U zero=0, held=0, busy=0, served=0;
    void show(const string &name) const {
      cout<<" "<<name<<"Zero="<<zero<<" "<<name<<"Store="<<held
          <<" "<<name<<"Port="<<busy<<" "<<name<<"Read="<<served;
    }
  } attempts;
  void step(U i, const Op &o, const Record &r, bool mul, U gap, U early, U probe=0) {
    U d=admission(i);
    U s=max({d,value[o.a],value[o.b]});
    if (early && o.len) {
      for(U b=0;b<o.len;b++) {
        const auto &a=mem[r.addr-base+b];
        s=max(s,a.write);
        if(o.store) s=max(s,a.read);
      }
    }
    for(;;s++) {
      require(s-d<512,"reservation horizon");
      auto &slot=slots[s%512];
      if(slot.t!=s) slot={s,0,0};
      if(slot.used>=4 || (early && o.len && slot.mem)) continue;
      slot.used++;slot.mem+=!!o.len; break;
    }
    U finish=commit(i,max(s+(mul?8:6), !early && o.len ? memory : 0u));
    if(!early && o.len) memory=finish+1;
    if(early && o.len) {
      for(U b=0;b<o.len;b++) {
        auto &a=mem[r.addr-base+b];
        if(o.store) a={s+early,0};
        else a.read=max(a.read,s+early);
      }
    }
    U loadReady = early ? s+early : finish+2;
    // Single optional idle-port read. The real transfer always wins.
    // Older accesses already have reservations. By in-order retirement
    // younger accesses cannot precede this load's confirmation.
    if(probe && o.len) {
      require(!early && finish-d<512 && port[finish%512]!=finish,"ordered port");
      port[finish%512]=finish;
      U attempt=s+probe;
      if(o.store) storesDone=finish+1;
      else if(!o.d) attempts.zero++;
      else if(attempt<storesDone) attempts.held++;
      else if(port[attempt%512]==attempt) attempts.busy++;
      else {
        attempts.served++;
        require(attempt<finish,"late preview");
        port[attempt%512]=attempt;
        loadReady=attempt+2;
      }
    }
    if(o.d) value[o.d]=o.load ? loadReady : s+(mul?5:gap);
  }
};

static Schedule32 q[9];
static Machine ideal;
int main(int argc,char **argv) {
  require(argc==5,"schedule spike.raw first exclusive_end alu_gap");
  U lo=stoul(argv[2]),hi=stoul(argv[3]),gap=stoul(argv[4]);
  require(hi>lo+32 && (gap==2||gap==4),"interval");
  const U indices[]={W4N32,PORT,FOUR};
  const char *names[]={"unit","onePort","uniform4"};
  const char *labels[]={"head","headAlu2","load4","both4","load2","both2","fast","probe6","probe4"};
  U left[3]{},i=0;
  Floor bound,alu2;
  LoadChain chain;
  ifstream raw(argv[1],ios::binary);
  require(raw.good(),"open");
  Record r;
  while(i<hi && raw.read((char*)&r,sizeof r)) {
    Op op(r.inst);
    bool mul=op.op==51 && (r.inst>>25)==1;
    ideal.step(op,r);
    if(i>=lo) {
      chain.step(i-lo,op);
      bound.step(i-lo,op,mul,gap);
      alu2.step(i-lo,op,mul,2);
    }
    q[0].step(i,op,r,mul,gap,0);
    q[1].step(i,op,r,mul,2,0);
    q[2].step(i,op,r,mul,gap,4);
    q[3].step(i,op,r,mul,2,4);
    q[4].step(i,op,r,mul,gap,2);
    q[5].step(i,op,r,mul,2,2);
    q[6].step(i,op,r,mul,1,2);
    if(i==lo) q[7].attempts=q[8].attempts={};
    q[7].step(i,op,r,mul,gap,0,4);
    q[8].step(i,op,r,mul,gap,0,2);
    if(i==lo) {
      for(U k=0;k<3;k++) left[k]=ideal.q[indices[k]].last;
      for(auto &m:q) m.start=m.last;
    }
    i++;
  }
  require(i==hi,"short trace");
  cout<<"roi="<<hi-lo<<" chain="<<chain.last+1<<" floor="<<bound.last+1<<" floorAlu2="<<alu2.last+1;
  for(U k=0;k<3;k++) cout<<" "<<names[k]<<"="<<ideal.q[indices[k]].last-left[k]+1;
  for(U k=0;k<9;k++) cout<<" "<<labels[k]<<"="<<q[k].last-q[k].start+1;
  q[7].attempts.show("p6");
  q[8].attempts.show("p4");
  cout<<"\n";
}
