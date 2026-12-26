// Correct-path branch prediction sensitivity. No speculative histories,
// training delay, or wrong-path updates and no processor performance score.
#include <array>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <string>
#include <algorithm>
using U=uint32_t;
struct Record { U pc, inst, tail[5]; };
static_assert(sizeof(Record)==28);
struct Model {
  unsigned rows, depth, fold, global;
  std::vector<U> history;
  std::vector<unsigned char> counter;
  U gh = 0, miss = 0;
  Model(U r, U d, U f, U g):rows(r),depth(d),fold(f),global(g),history(r),counter(4*r) {
    for (U k=0;k<counter.size();k++) counter[k]= (k&1) ? 2:1;
  }
  void predict(U pc, bool actual) {
    U x=pc>>2;
    U slot=(x ^ (fold?x>>fold:0)) & (rows-1);
    auto &h=history[slot];
    U top=h>>2;
    U scramble = global==0 ? top : global==1 ? (top*37) : global==2 ? (h ^ (h>>3)) : (h*5);
    U key = (slot ^ scramble) & (rows-1);
    auto &c=counter[(key<<2)|(h&3)];
    miss += actual!=(c>=2);
    if (actual) c+=c<3; else c-=c>0;
    h=((h<<1)|actual)&((1u<<depth)-1);
    gh=((gh<<1)|actual)&(rows-1);
  }
};
int main(int argc,char**argv){
  assert(argc==4); auto f=std::fopen(argv[1],"rb");assert(f);
  U begin=std::stoul(argv[2]), end=std::stoul(argv[3]);
  std::vector<Model> bank;
  for(U r:{256u,512u}) {
    for(U d:{2u,4u,6u,8u,10u}) for(U fold:{0u,8u}) for(U scheme:{0u,1u,2u,3u}) bank.emplace_back(r,d,fold,scheme);
  }
  Record w,next;
  assert(fread(&w,28,1,f)==1);
  U branches=0;
  for(U i=0;i<end;i++) {
    assert(fread(&next,28,1,f)==1);
    if(i==begin)for(auto &p:bank) p.miss=0;
    if((w.inst&127)==99){
      for(auto &p:bank)p.predict(w.pc, next.pc!=w.pc+4);
      branches+=i>=begin;
    }
    w=next;
  }
  std::puts("rows,bits,fold,scheme,branches,miss");
  for(const auto &p:bank)printf("%u,%u,%u,%u,%u,%u\n",p.rows,p.depth,p.fold,p.global,branches,p.miss);
}
