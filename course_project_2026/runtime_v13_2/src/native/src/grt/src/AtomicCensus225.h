// SPDX-License-Identifier: BSD-3-Clause
// Atomic bounded path census: all PathEnd/Path pointers are consumed inside
// this call, before any subsequent query or physical scan can invalidate them.
#pragma once
#include <chrono>
#include <fstream>
#include <iomanip>
#include <map>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>
#include "odb/db.h"
#include "db_sta/dbNetwork.hh"
#include "db_sta/dbSta.hh"
#include "sta/Delay.hh"
#include "sta/MinMax.hh"
#include "sta/Network.hh"
#include "sta/PathEnd.hh"
#include "sta/PathExpanded.hh"
#include "sta/Units.hh"
namespace grt::census225 {
using Root=std::pair<std::string,std::string>;
struct Endpoint {double slack=0.;std::set<Root> roots;};
inline void safe(const std::string& s) {if(s.empty()||s.find_first_of("\t\r\n\x1e\x1f")!=std::string::npos)throw std::invalid_argument("Census225 scalar name");}
inline void write(odb::dbBlock* block,sta::dbNetwork* network,sta::dbSta* engine,
                  const char* inventory,const char* destination,int limit) {
  const auto began=std::chrono::steady_clock::now();
  if(!block||!network||!engine||limit<2||limit>4097)throw std::invalid_argument("Census225 state/cap");
  // All original DB scanning and STA identity lookup precede findPathEnds.
  std::unordered_map<const sta::Pin*,Root> watched;
  std::map<std::string,std::map<std::string,const sta::Pin*>> pins;
  std::ifstream input(inventory);std::string line;
  if(!input)throw std::runtime_error("Census225 inventory missing");
  while(std::getline(input,line)) {
    std::vector<std::string> fields;std::stringstream stream(line);std::string field;
    while(std::getline(stream,field,'\t'))fields.push_back(field);
    if(fields.size()!=8)throw std::invalid_argument("Census225 inventory schema");
    if(fields[1]=="D")continue;
    if(fields[1]!="L")throw std::invalid_argument("Census225 inventory direction");
    const auto& nn=fields[0];const auto& name=fields[2];safe(nn);safe(name);
    if(!pins.count(nn)) {
      auto* net=block->findNet(nn.c_str());if(!net)throw std::runtime_error("Census225 unknown original net");
      auto& own=pins[nn];
      for(auto* term:net->getITerms()) {
        auto* pin=network->dbToSta(term);if(!pin)throw std::runtime_error("Census225 original STA pin missing");
        own.emplace(term->getInst()->getName()+"/"+term->getMTerm()->getName(),pin);
      }
    }
    auto found=pins.at(nn).find(name);
    if(found==pins.at(nn).end()||network->pathName(found->second)!=name||!watched.emplace(found->second,Root{nn,name}).second)throw std::runtime_error("Census225 exact selected root identity differs");
  }
  if(!input.eof())throw std::runtime_error("Census225 input failed");
  auto* time_unit=engine->units()->timeUnit();
  const double global_tns=time_unit->staToUser(sta::delayAsFloat(engine->totalNegativeSlack(sta::MinMax::max())));
  sta::StringSeq groups;
  const auto ends=engine->findPathEnds(nullptr,nullptr,nullptr,false,engine->scenes(),sta::MinMaxAll::max(),
      limit,1,false,false,-1e30f,0.f,true,groups,true,true,true,true,true,true);
  const bool censored=ends.size()>=std::size_t(limit);
  std::map<std::string,Endpoint> endpoints;
  if(!censored)for(auto* end:ends) {
    const double slack=time_unit->staToUser(sta::delayAsFloat(end->slack(engine)));
    if(!(slack<0))continue;
    const auto* path=end->path();const auto* ep=path->pin(engine);
    const std::string name=(network->isTopLevelPort(ep)?"port:":"pin:")+network->pathName(ep);safe(name);
    sta::PathExpanded expanded(path,engine);std::set<Root> roots;
    for(std::size_t i=expanded.startIndex();i<expanded.size();++i) {
      const auto it=watched.find(expanded.path(i)->pin(engine));if(it!=watched.end())roots.insert(it->second);
    }
    auto found=endpoints.find(name);
    if(found==endpoints.end()||slack<found->second.slack)endpoints[name]={slack,roots};
    else if(slack==found->second.slack)found->second.roots.insert(roots.begin(),roots.end());
  }
  // Only owned strings, doubles and root-name sets remain; no path escapes.
  std::ofstream output(destination);output<<std::setprecision(17)<<"endpoint\tslack_ui\troots\n";
  double sum=0.;std::size_t matched=0;
  for(const auto& [name,ep]:endpoints) {
    output<<name<<'\t'<<ep.slack<<'\t';bool first=true;
    for(const auto& root:ep.roots) {if(!first)output<<'\x1f';first=false;output<<root.first<<'\x1e'<<root.second;}
    output<<'\n';sum+=ep.slack;matched+=!ep.roots.empty();
  }
  if(!output)throw std::runtime_error("Census225 scalar write failed");
  const auto us=std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-began).count();
  std::ofstream meta(std::string(destination)+".meta.tsv");meta<<std::setprecision(17);
  meta<<"limit\treturned\tcensored\tnegative_endpoints\tglobal_TNS_ui\tendpoint_TNS_ui\tmatched_endpoints\telapsed_us\tPath_handles_retained\tdesign_writes\n";
  meta<<limit<<'\t'<<ends.size()<<'\t'<<int(censored)<<'\t'<<endpoints.size()<<'\t'<<global_tns<<'\t'<<sum<<'\t'<<matched<<'\t'<<us<<"\t0\t0\n";
  if(!meta)throw std::runtime_error("Census225 metadata write failed");
}
}
