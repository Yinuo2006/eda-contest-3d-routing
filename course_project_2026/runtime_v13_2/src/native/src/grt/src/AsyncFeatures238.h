// SPDX-License-Identifier: BSD-3-Clause
// Observation only. No path query, parasitic estimation or capacity change.
#pragma once
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <fstream>
#include <map>
#include <set>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include "odb/db.h"
#include "db_sta/dbNetwork.hh"
#include "db_sta/dbSta.hh"
#include "sta/Liberty.hh"
#include "sta/Mode.hh"
#include "sta/Sdc.hh"
#include "sta/TimingArc.hh"
#include "sta/TimingRole.hh"

namespace grt::async238 {
struct Model {bool known=false,buffer=false;std::set<std::string> asynchronous;};
struct Root {bool complete=true,primary=false,constrained=false,clock=false;int steps=0;std::string name,reason;};
inline void safe(const std::string& s){if(s.find_first_of("\t\r\n")!=std::string::npos)throw std::invalid_argument("async238 TSV identifier");}
inline Model model(odb::dbInst* inst,sta::dbNetwork* network) {
  auto* cell=network->libertyCell(inst);if(!cell)return {};
  Model m;m.known=true;m.buffer=cell->isBuffer()||cell->isInverter();
  for(auto* arcs:cell->timingArcSets()) {
    const auto* role=arcs->role();
    if(role!=sta::TimingRole::recovery()&&role!=sta::TimingRole::removal())continue;
    auto* a=arcs->from();auto* b=arcs->to();
    if(!a||!b)throw std::runtime_error("async238 incomplete recovery/removal endpoints");
    if(a->isRegClk()&&!b->isRegClk())m.asynchronous.insert(b->name());
    else if(b->isRegClk()&&!a->isRegClk())m.asynchronous.insert(a->name());
    else throw std::runtime_error("async238 ambiguous clock side of async check");
  }
  return m;
}
inline Root root(odb::dbNet* net,sta::dbNetwork* network,sta::dbSta* engine,
                 std::unordered_map<odb::dbMaster*,Model>& models) {
  std::set<odb::dbNet*> visited;Root out;
  for(int depth=0;depth<64;++depth) {
    out.steps=depth;
    if(!net){out.complete=false;out.reason="missing_net";return out;}
    if(!visited.insert(net).second){out.complete=false;out.reason="cycle";return out;}
    odb::dbBTerm* input=nullptr;odb::dbITerm* driver=nullptr;int inputs=0,drivers=0;
    for(auto* bt:net->getBTerms())if(bt->getIoType()==odb::dbIoType::INPUT){input=bt;++inputs;}
    for(auto* it:net->getITerms())if(it->getMTerm()->getIoType()==odb::dbIoType::OUTPUT){driver=it;++drivers;}
    if(inputs==1&&drivers==0) {
      auto* pin=network->dbToSta(input);if(!pin)throw std::runtime_error("async238 original primary pin missing");
      out.primary=true;out.name=input->getName();safe(out.name);
      out.constrained=engine->cmdMode()->sdc()->hasInputDelay(pin);
      out.clock=out.constrained && !engine->clocks(pin,engine->cmdMode()).empty();
      out.reason="original_primary_input";return out;
    }
    if(inputs||drivers!=1){out.complete=false;out.reason="non_unique_driver";return out;}
    auto* inst=driver->getInst();auto key=inst->getMaster();
    auto it=models.find(key);if(it==models.end())it=models.emplace(key,model(inst,network)).first;
    if(!it->second.known){out.complete=false;out.reason="unknown_liberty";return out;}
    if(!it->second.buffer){out.reason="non_buffer_logic";return out;}
    odb::dbNet* fanin=nullptr;int count=0;
    for(auto* t:inst->getITerms())if(t->getMTerm()->getSigType()==odb::dbSigType::SIGNAL&&t->getMTerm()->getIoType()==odb::dbIoType::INPUT){fanin=t->getNet();++count;}
    if(count!=1){out.complete=false;out.reason="non_unique_buffer_input";return out;}
    net=fanin;
  }
  out.complete=false;out.reason="depth_limit";out.steps=64;return out;
}
inline void write(odb::dbBlock* block,sta::dbNetwork* network,sta::dbSta* engine,
                  const char* prefix,int threshold) {
  if(!block||!network||!engine||threshold!=4096)throw std::invalid_argument("async238 input/threshold");
  auto begin=std::chrono::steady_clock::now();std::unordered_map<odb::dbMaster*,Model> models;
  std::unordered_map<odb::dbNet*,std::uint64_t> counts;std::uint64_t instances=0,unknown=0,controls=0,unconnected=0;
  for(auto* inst:block->getInsts()) {
    ++instances;auto key=inst->getMaster();auto m=models.find(key);
    if(m==models.end())m=models.emplace(key,model(inst,network)).first;
    if(!m->second.known){++unknown;continue;}
    if(m->second.asynchronous.empty())continue;
    for(auto* t:inst->getITerms())if(m->second.asynchronous.count(t->getMTerm()->getName())) {
      ++controls;if(auto* net=t->getNet())++counts[net];else ++unconnected;
    }
  }
  std::map<std::string,odb::dbNet*> ordered;
  std::uint64_t maximum=0,large=0,qualified=0,incomplete=0;
  for(auto& item:counts){maximum=std::max(maximum,item.second);ordered.emplace(item.first->getName(),item.first);}
  std::ofstream nets(std::string(prefix)+".nets.tsv");
  nets<<"net\tasync_controls\troot_checked\tcomplete\tprimary_input\tinput_delay\tclock_root\troot\tsteps\treason\n";
  for(auto& item:ordered) {
    safe(item.first);const auto count=counts.at(item.second);Root r;const bool checked=count>=std::uint64_t(threshold);
    if(checked){++large;r=root(item.second,network,engine,models);incomplete+=!r.complete;qualified+=r.complete&&r.primary&&r.constrained&&!r.clock;}
    else r.reason="below_large_fanout_threshold";
    nets<<item.first<<'\t'<<count<<'\t'<<checked<<'\t'<<r.complete<<'\t'<<r.primary<<'\t'<<r.constrained<<'\t'<<r.clock<<'\t'<<r.name<<'\t'<<r.steps<<'\t'<<r.reason<<'\n';
  }
  if(!nets)throw std::runtime_error("async238 net output");
  std::ofstream types(std::string(prefix)+".masters.tsv");types<<"master\tasync_control_port\n";
  std::map<std::string,std::set<std::string>> port_names;
  for(auto& p:models)if(!p.second.asynchronous.empty())port_names[p.first->getName()]=p.second.asynchronous;
  for(auto& p:port_names)for(auto& n:p.second){safe(p.first);safe(n);types<<p.first<<'\t'<<n<<'\n';}
  if(!types)throw std::runtime_error("async238 Liberty output");
  auto micros=std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-begin).count();
  std::ofstream meta(std::string(prefix)+".meta.tsv");
  meta<<"instances\tunknown_liberty_instances\tasync_controls\tunconnected_controls\tasync_nets\tmaximum_async_net_load\tthreshold\tlarge_async_nets\tconstrained_primary_large_nets\tincomplete_large_roots\twall_us\tPath_handles_retained\ttiming_path_queries\tparasitic_estimations\tdesign_writes\tcapacity_changes\n";
  meta<<instances<<'\t'<<unknown<<'\t'<<controls<<'\t'<<unconnected<<'\t'<<counts.size()<<'\t'<<maximum<<'\t'<<threshold<<'\t'<<large<<'\t'<<qualified<<'\t'<<incomplete<<'\t'<<micros<<"\t0\t0\t0\t0\t0\n";
  if(!meta)throw std::runtime_error("async238 metadata output");
}
}
