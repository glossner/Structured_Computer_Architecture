#include <array>
#include <map>
// Software observer in the existing Verilator driver. All counts include
// both boundary clocks, while instruction counts include only the timed slots.
#include "VScalar___024root.h"
#ifndef D7_ROB_ROWS
#define D7_ROB_ROWS 8
#endif
using Count = uint64_t;
using Word = uint32_t;
struct Meter {
  Word start = std::stoul(getenv("TIMER_BEGIN")), stop = std::stoul(getenv("TIMER_END"));
  Word resume = 0;
  Count first = 0, last = 0, begin = 0, end = 0, redirects = 0, rob = 0, prf = 0;
  Count grants = 0, noPending = 0, none = 0, contention = 0, access = 0, conflict = 0;
  Count fetch = 0, fwords = 0, pending = 0, issues[5]{}, retires[5]{}, idle[6]{};
  Count partialMem = 0, fullRows = 0, controls = 0, conditional = 0, loads = 0, stores = 0;
  Count products = 0, tail = 0, split = 0, memEnd = 0;
  Count live=0, ready=0, storeBlock=0, dispatch=0, pressure[5]{}, grantsReady[5]{};
  Count targetHits=0, targetWrong=0, primary=0, second=0, pairs=0, early=0, fwd=0;
#ifdef D7_LOGIC_LINK
  Count linked = 0;
#endif
#ifdef PREFIX_LINEAGE
  Count noSupply=0, noCredits=0, ticketLimit=0, cutFront=0, slots=0;
  Count issueVacancy=0, issueOperands=0, issuePorts=0, issueReplay=0, issueCut=0;
  Count almostFull=0, oneCredit=0, emptyFront=0, fourWords=0, veto=0, liveStores=0;
  std::map<std::array<unsigned,6>,Count> delay;
  Count assigned=0;
#endif
  Count frontSupply=0,frontRob=0,frontSq=0,frontCut=0;
  Count emptyIssue=0,waitIssue=0,portIssue=0,undoIssue=0,flushIssue=0;
  Count retireEmpty=0,retireCut=0,retirePending=0,retireMemory=0,retireAlu=0,retireLoad=0,retireMul=0;
  Count issuePossible=0,overhang=0,occQueue=0,occStores=0,occControls=0,maxBranches=0;
  Count misConditional=0,misDirect=0,misIndirect=0;
  Count secondBlock=0,secondWords=0,wrongSecond=0,bothTaken=0,fastLinks=0;
  bool recovering = false, active = false;
  static Word target(Word pc, Word x) {
    return pc + ((x & 0x80000000) ? 0xfff00000u : 0u) + (x & 0xff000)
           + ((x >> 9) & 0x800) + ((x >> 20) & 0x7fe);
  }
  void sample(VScalar &cpu, Count t, Count retired, unsigned n, const Slot *s) {
    if (last) return;
    unsigned m = 0;
    Word finalOp = 0;
    for (unsigned j=0; j<n; j++) {
      Word x = s[j].inst, pc = s[j].pc, op = x & 127;
      const Word jump = op == 111 ? target(pc,x) : 0;
      if (jump == start) {
        if (resume) throw std::runtime_error("duplicate timing interval");
        resume = pc+4;
      }
      if (pc == resume) {
        if (first) throw std::runtime_error("reentered timer");
        active = true; first=t; begin = retired+j;
      }
      if (!active) continue;
      ++m;
      finalOp = op;
      conditional += op == 99;
      controls += op==99 || op==103 || op==111;
      loads += op==3; stores += op==35;
      products += op==51 && (x>>25)==1 && ((x>>12)&7)<4;
      if (jump == stop) {
        last=t; end=retired+j+1;
        break;
      }
    }
    if (!active) return;
    split += n != m;
    const bool flush=cpu.events_redirect;
    if (flush) {recovering = true; ++redirects;}
    if (m) recovering=false;
    const unsigned issue=cpu.io_issued;
    ++issues[issue]; ++retires[m]; grants+=issue;
    rob+=cpu.events_blockedRob; prf+=cpu.events_blockedPrf;
    pending+=cpu.events_pending;
    contention+=cpu.events_contention; conflict+=cpu.events_memoryConflict;
    access+=cpu.io_mem_valid && cpu.io_mem_ready;
    noPending+=!cpu.events_pending;
    none+=cpu.events_pending && !issue;
#define TAP(x) cpu.rootp->RiscvSpeculative__DOT__##x
    fetch+=TAP(watchRamSupply)!=0;
    fwords+=TAP(watchRamSupply);
    fullRows+=TAP(watchRamLive)==ROB_SIZE;
    storeBlock+=TAP(watchRamStoreBlock);
    live+=TAP(watchRamLive);
    ready+=TAP(watchRamReady);
    unsigned count=std::min(4u,unsigned(TAP(watchRamReady)));
    grantsReady[count]++;
    pressure[cpu.events_allocated]++;
    dispatch+=cpu.events_allocated;
    targetHits+=cpu.events_rasHit;
    targetWrong+=cpu.events_rasWrong;
    const unsigned a=TAP(rapid_watchRamState), b=TAP(twin_watchRamSecond);
    primary+=(a>>6)&1; second+=b&1; pairs+=(a>>6)&b&1;
    fwd+=((a>>6)&3)==3; fwd+=(b&3)==3;
    early+=__builtin_popcount((a>>2)&15);
    if (!m) ++idle[recovering ? 0 : TAP(watchRamStall)];
    if (cpu.io_mem_valid && cpu.io_mem_ready) {
      memEnd++;
      partialMem+=m<4;
      tail+=4-m;
    }
#ifdef D7_LOGIC_LINK
    linked+=TAP(watchRamLink);
#endif
#ifdef PREFIX_LINEAGE
    const unsigned admitted = cpu.events_allocated, issued = cpu.io_issued;
    const unsigned have = std::min(4u, unsigned(TAP(count)));
    const unsigned room = std::min(have, 64u - TAP(watchRamLive));
    const unsigned waiting = std::min(4u, unsigned(__builtin_popcountll(TAP(pending))));
    if (flush) cutFront += 4-admitted;
    else {
      if (room < admitted) throw std::runtime_error("admission attribution");
      noSupply += 4-have; noCredits += have-room; ticketLimit += room-admitted;
    }
    if (waiting<count || count<issued) throw std::runtime_error("issue attribution");
    issueVacancy += 4-waiting; issueOperands += waiting-count;
    if (flush) issueCut += count-issued;
    else if (TAP(retry)) issueReplay += count-issued;
    else issuePorts += count-issued;
    almostFull+=TAP(watchRamLive)>60; oneCredit+=TAP(watchRamLive)==63;
    liveStores+=(TAP(sqTail)-TAP(sqHead))&15;
    emptyFront+=TAP(count)==0; fourWords+=have==4; veto+=TAP(retry);
    slots+=4;
    // Expand the field arrays statically. No aliases to Verilator storage.
#define GROUP(n, name) TAP(entries_##n##_ ##name)
#define EIGHT(a,b,c,d,e,f,g,h,name) GROUP(a,name),GROUP(b,name),GROUP(c,name),GROUP(d,name), \
  GROUP(e,name),GROUP(f,name),GROUP(g,name),GROUP(h,name)
#define EACH(name) EIGHT(0,1,2,3,4,5,6,7,name), EIGHT(8,9,10,11,12,13,14,15,name), \
  EIGHT(16,17,18,19,20,21,22,23,name), EIGHT(24,25,26,27,28,29,30,31,name), \
  EIGHT(32,33,34,35,36,37,38,39,name), EIGHT(40,41,42,43,44,45,46,47,name), \
  EIGHT(48,49,50,51,52,53,54,55,name), EIGHT(56,57,58,59,60,61,62,63,name)
    const unsigned A[]={EACH(a)}, B[]={EACH(b)}, tag[]={EACH(dst)};
    const unsigned loc[]={EACH(fetch_pc)}, op[]={EACH(fetch_word_inst)};
#undef EACH
#undef EIGHT
#undef GROUP
    if (waiting>count) {
      unsigned by[112] = {};
      for(unsigned t=0;t<TAP(used);++t){
        unsigned k=(TAP(head)+t)&63;
        if (tag[k]>=112 || by[tag[k]]) throw std::runtime_error("duplicate or invalid phys tag");
        by[tag[k]]=k+1;
      }
      auto memStore = [&](unsigned k){return (op[k]&127)==35;};
      auto stops = [&](unsigned k) {
        uint64_t b = uint64_t(1)<<k;
        return (b&TAP(pending)) && !((b&TAP(aReady)&TAP(bReady)) ||
           (memStore(k)&& ((b&TAP(aReady)&~TAP(haveA))||(b&TAP(bReady)&~TAP(haveB)))));
      };
      auto predecessor = [&](unsigned k) {
        unsigned name=((TAP(aReady)>>k)&1)?B[k]:A[k];
        if(name>=112 || !name || !by[name]) throw std::runtime_error("no live missing dependency");
        unsigned prev=by[name]-1;
        if(((prev-TAP(head))&63)>=((k-TAP(head))&63)) throw std::runtime_error("dependency not older");
        return prev;
      };
      unsigned nloss=waiting-count;
      for(unsigned t=0;t<TAP(used)&&nloss;++t){
        unsigned k=(TAP(head)+t)&63;
        if(!stops(k)) continue;
        unsigned j=predecessor(k),p=j;
        while(stops(p)) p=predecessor(p);
        ++delay[{loc[k],loc[j],loc[p],unsigned((TAP(pending)>>p)&1),unsigned(TAP(used)>60),unsigned(TAP(retry))}];
        --nloss;
        ++assigned;
      }
      if(nloss) throw std::runtime_error("incomplete attribution");
    }
#endif
#define GROUP(n, name) TAP(entries_##n##_ ##name)
#define EIGHT(a,b,c,d,e,f,g,h,name) GROUP(a,name),GROUP(b,name),GROUP(c,name),GROUP(d,name), \
  GROUP(e,name),GROUP(f,name),GROUP(g,name),GROUP(h,name)
#define EACH(name) EIGHT(0,1,2,3,4,5,6,7,name), EIGHT(8,9,10,11,12,13,14,15,name), \
  EIGHT(16,17,18,19,20,21,22,23,name), EIGHT(24,25,26,27,28,29,30,31,name), \
  EIGHT(32,33,34,35,36,37,38,39,name), EIGHT(40,41,42,43,44,45,46,47,name), \
  EIGHT(48,49,50,51,52,53,54,55,name), EIGHT(56,57,58,59,60,61,62,63,name)
    const unsigned ops[]={EACH(fetch_word_inst)};
#undef EACH
#undef EIGHT
#undef GROUP
    const unsigned liveNow=TAP(used),head=TAP(head),before=TAP(count),cut=TAP(cut_REG);
    const unsigned span=flush ? ((cut-head)&63)+1: liveNow;
    const unsigned arrived=std::min(4u,unsigned(flush?0:before)+unsigned(TAP(watchRamSupply)));
    const unsigned room=std::min(arrived,64u-span);
    const unsigned allocated=cpu.events_allocated;
    if(room<allocated||span>liveNow)throw std::runtime_error("prefix or credit");
    frontSupply+=4-arrived;frontRob+=arrived-room;
    if(flush)frontCut+=room-allocated;else frontSq+=room-allocated;
    occQueue+=before;occStores+=(TAP(sqTail)-TAP(sqHead))&15;
    const unsigned resident=std::min(4u,unsigned(cpu.events_pending));
    if(resident<count||count<issue)throw std::runtime_error("grant partition");
    emptyIssue+=4-resident;waitIssue+=resident-count;
    if(flush)flushIssue+=count-issue;
    else if(TAP(retry))undoIssue+=count-issue;
    else portIssue+=count-issue;
    issuePossible+=count;
    overhang+=n-m;
    if(n<4){
      unsigned k=(head+n)&63u,op=ops[k]&127;
      auto bit=[&](uint64_t v){return (v>>k)&1;};
      auto slots=4-n;
      if(n>=liveNow)retireEmpty+=slots;
      else if(n>=span)retireCut+=slots;
      else if(bit(TAP(pending)))retirePending+=slots;
      else if(bit(TAP(done)))retireMemory+=slots;
      else if(op==3)retireLoad+=slots;
      else if(op==51&&(ops[k]>>25)==1)retireMul+=slots;
      else retireAlu+=slots;
    }
    if(flush) {
      unsigned op=ops[cut]&127;
      if(op==99)++misConditional;
      else if(op==111)++misDirect;
      else if(op==103)++misIndirect;
      else throw std::runtime_error("noncontrol cut");
    }
    unsigned controlsNow=0;
    for(unsigned k=0;k<liveNow;++k){
      unsigned j=(head+k)&63u,op=ops[j]&127;
      if((op==99||op==103||op==111)&&!((TAP(done)>>j)&1))++controlsNow;
    }
    maxBranches=std::max(maxBranches,Count(controlsNow));
    occControls+=controlsNow;
#ifdef D7_SCOUT_FETCH
    secondWords+=TAP(extension_watchRamExtra);
    secondBlock+=TAP(extension_watchRamExtra)!=0;
    wrongSecond+=TAP(extension_watchRamStale);
    bothTaken+=TAP(extension_watchRamBoth);
#endif
#ifdef D7_CHAIN
    fastLinks+=TAP(cascadeActive_watchRamChains);
#endif
#undef TAP
  }
  void finish() {
    if (!last || !begin || end<=begin) throw std::runtime_error("timer not observed");
    std::ofstream out(getenv("METER"));
    if (!out) throw std::runtime_error("no output");
#define OUT(x) out<<#x<<"="<<x<<"\n"
    OUT(first); OUT(last); OUT(begin); OUT(end); OUT(redirects); OUT(rob); OUT(prf);
    OUT(grants); OUT(noPending); OUT(none); OUT(contention); OUT(access); OUT(conflict);
    OUT(fetch); OUT(fwords); OUT(pending); OUT(partialMem); OUT(fullRows); OUT(controls);
    OUT(conditional); OUT(loads); OUT(stores); OUT(products); OUT(tail); OUT(split); OUT(memEnd);
    for(int i=0;i<5;i++) out<<"issue"<<i<<"="<<issues[i]<<"\nretire"<<i<<"="<<retires[i]<<"\n";
    for(int i=0;i<6;i++) out<<"idle"<<i<<"="<<idle[i]<<"\n";
    OUT(live); OUT(ready); OUT(storeBlock); OUT(dispatch);
    OUT(targetHits); OUT(targetWrong); OUT(primary); OUT(second); OUT(pairs); OUT(fwd); OUT(early);
    for(int i=0;i<5;i++) out<<"dispatch"<<i<<"="<<pressure[i]<<"\nready"<<i<<"="<<grantsReady[i]<<"\n";
#ifdef D7_LOGIC_LINK
    OUT(linked);
#endif
#ifdef PREFIX_LINEAGE
    OUT(slots); OUT(noSupply); OUT(noCredits); OUT(ticketLimit); OUT(cutFront);
    OUT(issueVacancy); OUT(issueOperands); OUT(issuePorts); OUT(issueReplay); OUT(issueCut);
    OUT(almostFull); OUT(oneCredit); OUT(emptyFront); OUT(fourWords); OUT(veto); OUT(liveStores);
    if (noSupply+noCredits+ticketLimit+cutFront+dispatch!=slots ||
        issueVacancy+issueOperands+issuePorts+issueReplay+issueCut+grants!=slots)
      throw std::runtime_error("nonconserving score");
    if (assigned!=issueOperands) throw std::runtime_error("lineage imbalance");
    std::ofstream rows(std::string(getenv("METER"))+".csv");
    rows<<"consumer,producer,root,pending,near_full,retry,slots\n";
    for (const auto &i:delay) {for(auto j:i.first)rows<<j<<","; rows<<i.second<<"\n";}
#endif
    OUT(frontSupply);OUT(frontRob);OUT(frontSq);OUT(frontCut);
    OUT(emptyIssue);OUT(waitIssue);OUT(portIssue);OUT(undoIssue);OUT(flushIssue);
    OUT(retireEmpty);OUT(retireCut);OUT(retirePending);OUT(retireMemory);OUT(retireAlu);OUT(retireLoad);OUT(retireMul);
    OUT(issuePossible);OUT(overhang);OUT(occQueue);OUT(occStores);OUT(occControls);OUT(maxBranches);
    OUT(misConditional);OUT(misDirect);OUT(misIndirect);
    OUT(secondBlock);OUT(secondWords);OUT(wrongSecond);OUT(bothTaken);OUT(fastLinks);
    Count slots=4*(last-first+1);
    if(frontSupply+frontRob+frontSq+frontCut+dispatch!=slots ||
       emptyIssue+waitIssue+portIssue+undoIssue+flushIssue+grants!=slots ||
       retireEmpty+retireCut+retirePending+retireMemory+retireAlu+retireLoad+retireMul+(end-begin)+overhang!=slots ||
       misConditional+misDirect+misIndirect!=redirects)
      throw std::runtime_error("unbalanced counters");
#undef OUT
  }
} meter;
