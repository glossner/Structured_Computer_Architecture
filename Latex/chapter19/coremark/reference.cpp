// Convert Spike's RV32 log to architectural records. Discard only ROM setup.
// Later compare all meaningful bits of every retirement in the RTL stream.
#include <charconv>
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iostream>
#include <map>
#include <stdexcept>
#include <string>
#include <string>
#include <vector>
using U = uint32_t;
using N = uint64_t;
struct Record { U pc, w, rd, v, addr, mask, data; };
static_assert(sizeof(Record)==28);
static void check(bool b, const char *why) { if(!b) throw std::runtime_error(why); }
static U number(const char *&s, int base=16) {
  while(*s==' ') ++s;
  if(base==16) {check(s[0]=='0' && s[1]=='x',"hex expected"); s+=2;}
  U n; auto r=std::from_chars(s,s+strlen(s),n,base);
  check(r.ec==std::errc{},"bad number"); s=r.ptr; return n;
}
static Record parse(const char *s) {
  Record a{};
  check(!strncmp(s,"core",4),"bad hart"); s+=4;
  check(number(s,10)==0 && !strncmp(s,": 3 ",4),"bad prefix"); s+=4;
  a.pc=number(s); check(!strncmp(s," (",2),"bad pc");s+=2;
  a.w=number(s); check(*s++==')',"bad instruction");
  while(*s==' ') ++s;
  if(*s=='x') { s++; a.rd=number(s,10); a.v=number(s); }
  while(*s==' ') ++s;
  if(!strncmp(s,"mem ",4)) {
    s+=4; a.addr=number(s);
    if((a.w&127)==35) {
      a.mask=(1u<<(1u<<(a.w>>12&3)))-1;
      a.data=number(s);
    }
  }
  check(a.rd<32 && (*s=='\n'||!*s),"unexpected write");
  return a;
}
static int convert(char **argv) {
  std::ifstream image(argv[2],std::ios::binary);
  std::vector<char> bytes((std::istreambuf_iterator<char>(image)),{});
  std::ofstream out(argv[3],std::ios::binary);
  U printer=std::stoul(argv[4]),begin=std::stoul(argv[5]),end=std::stoul(argv[6]);
  U regs[32]{},resume=0; N cnt=0,first=0,last=0,skipped=0;
  char buf[512]; Record r{};
  std::map<std::string,U> seen;
  while(fgets(buf,sizeof buf,stdin)) {
    r=parse(buf);
    if(!cnt && r.pc!=0x80000000u) {++skipped;continue;}
    if(r.pc==begin) {check(!resume,"timer twice"); resume=regs[1];}
    if(r.pc==resume) {check(!first,"return twice");first=cnt;}
    if(r.pc==end) {check(!last,"multiple ends");last=cnt;}
    if(r.pc==printer) {
      U k=regs[10]-0x80000000u;
      check(k<bytes.size() && memchr(&bytes[k],0,bytes.size()-k),"format string");
      std::string key(&bytes[k]);
      U val=regs[11];
      if(key.rfind("[%d]",0)==0) {key.erase(0,4);check(val==0,"bad context");val=regs[12];}
      key=key.substr(0,key.find(':'));
      key=key.substr(0,key.find_last_not_of(" \n")+1);
      if(key=="CoreMark Size" || key=="Iterations" || key=="seedcrc" || key.rfind("crc",0)==0) {
        if(key=="CoreMark Size") key="size";
        check(seen.emplace(key,val).second,"duplicate CRC");
      }
    }
    if(r.rd) regs[r.rd]=r.v;
    out.write(reinterpret_cast<const char*>(&r),sizeof r); ++cnt;
  }
  out.close();
  check(out.good() && !ferror(stdin) && first && last>first && last<cnt,"bad interval");
  check(r.addr==0x80040000 && r.mask==15 && r.data==1,"completion");
  std::cout<<"skipped="<<skipped<<" retired="<<cnt<<" begin="<<first<<" end="<<last;
  for(auto &p:seen)std::cout<<" "<<p.first<<"="<<p.second;
  std::cout<<"\n";
  return 0;
}
static int compare(int argc, char **argv) {
  const bool profile=argc==8;
  U lo=0, hi=0, begin=0, end=0, entries=0, words=0, controls=0;
  if(profile) {
    lo=std::stoul(argv[4]); hi=std::stoul(argv[5]);
    begin=std::stoul(argv[6]); end=std::stoul(argv[7]);
    check(lo<hi && begin<end,"empty interval");
  }
  std::ifstream x(argv[2],std::ios::binary), y(argv[3],std::ios::binary);
  Record a,b; N i=0;
  while(x.read(reinterpret_cast<char*>(&a),sizeof a)) {
    check(bool(y.read(reinterpret_cast<char*>(&b),sizeof b)),"short RTL record");
    U valid=a.mask==1?255:a.mask==3?65535:a.mask==15?~0u:0;
    if(memcmp(&a,&b,24) || ((a.data^b.data)&valid)) {
      std::cerr<<"mismatch "<<i<<" pc="<<std::hex<<a.pc<<"\n";return 2;
    }
    if(i>=lo && i<hi && a.pc>=begin && a.pc<end) {
      entries+=a.pc==begin;
      ++words;
      U op=a.w&127;
      controls+=op==99 || op==103 || op==111;
    }
    ++i;
  }
  check(i && x.eof() && !x.gcount() && y.peek()==EOF && y.eof(),"bad length");
  check(hi<=i,"interval outside trace");
  std::cout<<"matched="<<i;
  if(profile) std::cout<<" mulEntries="<<entries<<" mulWords="<<words<<" mulControls="<<controls;
  std::cout<<"\n"; return 0;
}
int main(int argc,char **argv) try {
  if(argc==7 && std::string(argv[1])=="convert") return convert(argv);
  if((argc==4 || argc==8) && std::string(argv[1])=="compare") return compare(argc,argv);
  return 1;
} catch(const std::exception &e) {std::cerr<<e.what()<<"\n";return 1;}
