// SPDX-License-Identifier: BSD-3-Clause
// Bounded receiver-instance coverage; no timing/RC estimation and no saved handles.
#pragma once
#include <algorithm>
#include <cstdint>
#include <fstream>
#include <stdexcept>
#include <unordered_set>
#include "odb/db.h"
namespace grt::reach196 {
struct Stats {std::uint64_t queries=0,visits=0,truncated=0,sequential_roots=0;};
inline Stats& stats(){static Stats s;return s;}
inline bool sequential(odb::dbInst* inst){
  for(auto* mt:inst->getMaster()->getMTerms())if(mt->getSigType()==odb::dbSigType::CLOCK)return true;
  return false;
}
inline int one(odb::dbInst* inst){
  int n=0;
  for(auto* t:inst->getITerms())if(t->getIoType()==odb::dbIoType::OUTPUT && t->getSigType()==odb::dbSigType::SIGNAL){
    auto* net=t->getNet();if(net)n=std::max(n,int(net->getITerms().size())-1);
  }
  return n;
}
inline int coverage(odb::dbITerm* pin,int depth){
  if(!pin || (depth!=1 && depth!=2))throw std::invalid_argument("reach196 argument");
  auto& s=stats();++s.queries;auto* root=pin->getInst();const int base=one(root);
  if(depth==1)return base;
  if(sequential(root)){++s.sequential_roots;return 0;}
  std::unordered_set<odb::dbInst*> frontier{root};std::size_t visits=0;
  for(int hop=0;hop<2;++hop){
    std::unordered_set<odb::dbInst*> next;
    for(auto* inst:frontier){
      if(sequential(inst)){next.insert(inst);continue;}
      bool expanded=false;
      for(auto* t:inst->getITerms()){
        if(t->getIoType()!=odb::dbIoType::OUTPUT || t->getSigType()!=odb::dbSigType::SIGNAL)continue;
        auto* net=t->getNet();if(!net || net->getSigType()!=odb::dbSigType::SIGNAL)continue;
        for(auto* load:net->getITerms()){
          ++s.visits;
          if(++visits>4096){++s.truncated;return base;}
          if(load->getIoType()!=odb::dbIoType::INPUT || load->getSigType()!=odb::dbSigType::SIGNAL)continue;
          auto* child=load->getInst();if(child==inst)continue;
          next.insert(child);expanded=true;
        }
      }
      if(!expanded)next.insert(inst);
    }
    frontier.swap(next);
  }
  return std::max(base,int(frontier.size()));
}
inline void write(const char* filename){
  auto s=stats();std::ofstream f(filename);
  f<<"queries\tvisits\ttruncated\tsequential_roots\n"<<s.queries<<'\t'<<s.visits<<'\t'<<s.truncated<<'\t'<<s.sequential_roots<<'\n';
  if(!f)throw std::runtime_error("reach196 proof");
}
}
