// SPDX-License-Identifier: BSD-3-Clause
// Feature-only, Liberty-aware structural protection; no timing path objects.
#pragma once
#include <algorithm>
#include <chrono>
#include <fstream>
#include <stdexcept>
#include <string>
#include <unordered_set>
#include <vector>
#include "LibertyBoundary214.h"
#include "odb/db.h"
#include "stt/SteinerTreeBuilder.h"
namespace grt::cone261 {
inline bool root(odb::dbNet* n,int dbu,bool bounded){
 if(n->getSigType()!=odb::dbSigType::SIGNAL||n->isSpecial()||!n->getBTerms().empty()||n->getWire()||n->getNonDefaultRule())return false;
 const auto size=n->getTermCount();if(size<257||(bounded&&size>4097))return false;
 int drivers=0,loads=0;double xmin=1e30,xmax=-1e30,ymin=1e30,ymax=-1e30;
 for(auto*t:n->getITerms()){
  auto*i=t->getInst();auto*m=t->getMTerm();const std::string master=i->getMaster()->getConstName();
  if(master.size()<7||master.compare(master.size()-7,7,"_bottom")!=0||m->getSigType()!=odb::dbSigType::SIGNAL)return false;
  if(m->getIoType()==odb::dbIoType::OUTPUT)++drivers;else if(m->getIoType()==odb::dbIoType::INPUT)++loads;else return false;
  auto*b=i->getBBox();const double x=(double(b->xMin())+b->xMax())/2.,y=(double(b->yMin())+b->yMax())/2.;xmin=std::min(xmin,x);xmax=std::max(xmax,x);ymin=std::min(ymin,y);ymax=std::max(ymax,y);
 }
 return drivers==1&&loads==int(size)-1&&xmax-xmin+ymax-ymin>=80.*dbu;
}
inline void protect(odb::dbBlock* block,sta::dbNetwork* network,stt::SteinerTreeBuilder* builder,const char* mode,const char* output){
 const auto began=std::chrono::steady_clock::now();const std::string profile(mode);if(!block||!network||!builder||(profile!="protect"&&profile!="safe"&&profile!="adaptive"))throw std::invalid_argument("CONE261_STATE");
 const bool safe=profile=="safe",adaptive=profile=="adaptive";const float original=builder->getAlpha();if(original<=0.)throw std::invalid_argument("CONE261_NEEDS_POSITIVE_DEFAULT_PD_ALPHA");
 std::vector<odb::dbNet*> pending;std::unordered_set<odb::dbNet*> seen;bool complete=true;std::size_t maximum=0,signal_terms_max=0;
 for(auto*n:block->getNets()){
  if(n->getSigType()==odb::dbSigType::SIGNAL&&!n->isSpecial())signal_terms_max=std::max(signal_terms_max,std::size_t(n->getTermCount()));
  if(root(n,block->getDbUnitsPerMicron(),!safe&&!adaptive)){
   pending.push_back(n);seen.insert(n);maximum=std::max(maximum,std::size_t(n->getTermCount()-1));
  }
 }
 const auto roots=pending.size();std::size_t visited=0,missing=0,protected_count=0;bool bounded=false,all=(safe&&(roots||signal_terms_max>4097))||(adaptive&&signal_terms_max>4097);
 if(!safe&&!all&&roots){
  closure214::LibertyBoundary boundary(block,network);
  for(std::size_t i=0;i<pending.size()&&!bounded;++i)for(auto*t:pending[i]->getITerms()){
   if(++visited>400000){bounded=true;break;}
   auto*m=t->getMTerm();if(m->getIoType()!=odb::dbIoType::INPUT||m->getSigType()!=odb::dbSigType::SIGNAL)continue;
   auto*inst=t->getInst();const int kind=boundary(inst);if(kind==2){++missing;bounded=true;break;}if(kind==1)continue;
   for(auto*out:inst->getITerms()){
    auto*mt=out->getMTerm();if(mt->getIoType()!=odb::dbIoType::OUTPUT||mt->getSigType()!=odb::dbSigType::SIGNAL)continue;
    auto*n=out->getNet();if(!n||n->getSigType()!=odb::dbSigType::SIGNAL||n->isSpecial())continue;
    if(seen.insert(n).second)pending.push_back(n);
   }
  }
  all=bounded;
 }
 const auto apply=[&](odb::dbNet*n){const auto terms=n->getTermCount();if(terms>=2&&terms<=65&&n->getSigType()==odb::dbSigType::SIGNAL&&!n->isSpecial()){builder->setNetAlpha(n,original);++protected_count;}};
 if(all)for(auto*n:block->getNets())apply(n);else if(!safe)for(auto*n:pending)apply(n);
 const auto us=std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-began).count();std::ofstream f(output);if(!f)throw std::runtime_error("CONE261_OUTPUT");
 f<<"mode\troots\troot_census_complete\tmaximum_root_fanout\troot_exceeds_branch_bound\tmaximum_signal_term_count\twhole_design_PD_fallback\tvisited_terminals\tprotected_small_nets\tbounded_fallback\tmissing_models\telapsed_us\tSTA_queries\tdesign_writes\toriginal_default_alpha\n";
 f<<profile<<'\t'<<roots<<'\t'<<int(complete)<<'\t'<<maximum<<'\t'<<int(maximum>4096)<<'\t'<<signal_terms_max<<'\t'<<int(all)<<'\t'<<visited<<'\t'<<protected_count<<'\t'<<int(bounded)<<'\t'<<missing<<'\t'<<us<<"\t0\t0\t"<<original<<'\n';if(!f)throw std::runtime_error("CONE261_OUTPUT_COMPLETE");
}
}
