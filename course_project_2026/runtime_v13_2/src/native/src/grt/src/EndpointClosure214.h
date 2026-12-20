// SPDX-License-Identifier: BSD-3-Clause
// Bounded signal reach to sequential input pins / output ports. No STA objects.
#pragma once
#include <algorithm>
#include <cstdint>
#include <fstream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>
#include "odb/db.h"

namespace grt::closure214 {
constexpr std::size_t kVisitLimit = 65536;
constexpr std::size_t kGlobalVisitLimit = 4000000;
inline std::string pin_name(odb::dbITerm* pin) {
  return std::string(pin->getInst()->getConstName())+'/'+pin->getMTerm()->getConstName();
}
struct Result {
  bool complete = true;
  std::string reason = "complete";
  std::size_t visited = 0, instances = 0;
  std::vector<std::string> endpoints;
};

template<class Boundary> Result collect(odb::dbITerm* root,const Boundary& boundary,std::size_t limit=kVisitLimit) {
  if (!root || root->getIoType()!=odb::dbIoType::INPUT || root->getSigType()!=odb::dbSigType::SIGNAL)
    throw std::invalid_argument("Closure214 needs an ordinary input pin");
  Result result;
  auto* first=root->getInst();
  if (boundary.clock(root)) throw std::invalid_argument("Closure214 register clock passed data-root guard");
  if (boundary(first)==2) {result.complete=false;result.reason="missing_liberty";return result;}
  if (boundary(first)==1) {result.endpoints={"pin:"+pin_name(root)};result.instances=1;return result;}
  std::vector<odb::dbInst*> todo{first};
  std::unordered_set<odb::dbInst*> seen{first};
  std::unordered_set<std::string> endpoints;
  for (std::size_t i=0;i<todo.size();++i) {
    auto* inst=todo[i];
    for (auto* out : inst->getITerms()) {
      if (out->getIoType()!=odb::dbIoType::OUTPUT || out->getSigType()!=odb::dbSigType::SIGNAL) continue;
      auto* net=out->getNet();
      if (!net || net->getSigType()!=odb::dbSigType::SIGNAL) continue;
      for (auto* term : net->getITerms()) {
        if (++result.visited>limit) {result.complete=false;result.reason="visit_limit";result.endpoints.clear();result.instances=seen.size();return result;}
        if (term->getIoType()==odb::dbIoType::INOUT && term->getSigType()==odb::dbSigType::SIGNAL) {result.complete=false;result.reason="unsupported_direction";result.endpoints.clear();result.instances=seen.size();return result;}
        if (term->getIoType()!=odb::dbIoType::INPUT || term->getSigType()!=odb::dbSigType::SIGNAL) continue;
        if (boundary.clock(term)) continue;
        auto* child=term->getInst();
        if (boundary(child)==2) {result.complete=false;result.reason="missing_liberty";result.endpoints.clear();result.instances=seen.size();return result;}
        if (boundary(child)==1) endpoints.insert("pin:"+pin_name(term));
        else if (seen.insert(child).second) todo.push_back(child);
      }
      for (auto* term : net->getBTerms()) {
        if (++result.visited>limit) {result.complete=false;result.reason="visit_limit";result.endpoints.clear();result.instances=seen.size();return result;}
        if (term->getIoType()==odb::dbIoType::INOUT && term->getSigType()==odb::dbSigType::SIGNAL) {result.complete=false;result.reason="unsupported_direction";result.endpoints.clear();result.instances=seen.size();return result;}
        if (term->getIoType()==odb::dbIoType::OUTPUT && term->getSigType()==odb::dbSigType::SIGNAL)
          endpoints.insert("port:"+std::string(term->getConstName()));
      }
    }
  }
  result.instances=seen.size();
  result.endpoints.assign(endpoints.begin(),endpoints.end());
  std::sort(result.endpoints.begin(),result.endpoints.end());
  return result;
}

template<class Boundary> void write(odb::dbBlock* block,const Boundary& boundary,const char* inventory,const char* filename) {
  if (!block) throw std::invalid_argument("Closure214 missing block");
  std::ifstream input(inventory);std::ofstream output(filename);
  if (!input || !output) throw std::runtime_error("Closure214 input/output open");
  output<<"kind\tnet\tload\tcomplete\tvisited\tinstances\tendpoint\treason\n";
  std::string line;
  std::size_t total_visits=0,roots=0,complete_roots=0;
  std::unordered_map<std::string,std::unordered_map<std::string,odb::dbITerm*>> all_pins;
  while (std::getline(input,line)) {
    std::istringstream fields(line);std::vector<std::string> values;std::string value;
    while (std::getline(fields,value,'\t')) values.push_back(value);
    if (values.size()!=8 || (values[1]!="L" && values[1]!="D")) throw std::invalid_argument("Closure214 scalar inventory schema");
    if (values[1]!="L") continue;
    if (!all_pins.count(values[0])) {
      if (all_pins.size()>=64) throw std::invalid_argument("Closure214 inventory net bound");
      auto* net=block->findNet(values[0].c_str());
      if (!net || net->getITerms().size()>4097) throw std::invalid_argument("Closure214 original net missing/too large");
      auto& pins=all_pins[values[0]];
      for (auto* term : net->getITerms())
        if (!pins.emplace(pin_name(term),term).second) throw std::invalid_argument("Closure214 repeated pin");
    }
    const auto& pins=all_pins.at(values[0]);const auto it=pins.find(values[2]);
    if (it==pins.end()) throw std::invalid_argument("Closure214 original load missing");
    Result result;++roots;
    if (total_visits>=kGlobalVisitLimit) {result.complete=false;result.reason="global_budget";}
    else result=collect(it->second,boundary,std::min(kVisitLimit,kGlobalVisitLimit-total_visits));
    total_visits+=result.visited;complete_roots+=result.complete;
    output<<"root\t"<<values[0]<<'\t'<<values[2]<<'\t'<<result.complete<<'\t'<<result.visited<<'\t'<<result.instances<<"\t-\t"<<result.reason<<'\n';
    for (const auto& name : result.endpoints) {
      if (name.find_first_of("\t\r\n")!=std::string::npos) throw std::invalid_argument("Closure214 endpoint name");
      output<<"endpoint\t"<<values[0]<<'\t'<<values[2]<<"\t1\t0\t0\t"<<name<<"\tcomplete\n";
    }
  }
  if (!input.eof() || !output) throw std::runtime_error("Closure214 read/write failed");
  std::ofstream stats(std::string(filename)+".stats.tsv");
  stats<<"roots\tcomplete_roots\tunknown_roots\tvisited\troot_limit\tglobal_limit\n"<<roots<<'\t'<<complete_roots<<'\t'<<roots-complete_roots<<'\t'<<total_visits<<'\t'<<kVisitLimit<<'\t'<<kGlobalVisitLimit<<'\n';
  if (!stats) throw std::runtime_error("Closure214 statistics write failed");
}
}
