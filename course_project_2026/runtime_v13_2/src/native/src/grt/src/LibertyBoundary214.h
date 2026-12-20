// SPDX-License-Identifier: BSD-3-Clause
// Read Liberty metadata once per original master. Never queries timing paths.
#pragma once
#include <algorithm>
#include <fstream>
#include <stdexcept>
#include <string>
#include <tuple>
#include <unordered_map>
#include <unordered_set>
#include <vector>
#include "odb/db.h"
#include "db_sta/dbNetwork.hh"
#include "sta/Liberty.hh"

namespace grt::closure214 {
class LibertyBoundary {
  struct Model {int kind=2;std::string reason="missing_liberty";std::unordered_set<odb::dbMTerm*> clocks;};
  std::unordered_map<odb::dbMaster*,Model> models_;
 public:
  LibertyBoundary(odb::dbBlock* block,sta::dbNetwork* network) {
    if(!block||!network)throw std::invalid_argument("Closure214 needs original linked Liberty metadata");
    for(auto* inst:block->getInsts()) {
      auto* master=inst->getMaster();if(models_.count(master))continue;
      Model model;const std::string name=master->getConstName();
      if(name=="HBT_BOTIN"||name=="HBT_TOPIN") {model.kind=0;model.reason="official_passive_HBT";}
      else if(auto* cell=network->libertyCell(inst)) {
        bool sequential=cell->hasSequentials();
        for(auto* term:inst->getITerms()) {
          if(term->getIoType()!=odb::dbIoType::INPUT)continue;
          auto* pin=network->dbToSta(term);auto* port=pin?network->libertyPort(pin):nullptr;
          if(port&&port->isRegClk())model.clocks.insert(term->getMTerm());
        }
        sequential=sequential||!model.clocks.empty();model.kind=sequential?1:0;
        model.reason=cell->hasSequentials()?"liberty_sequential":(!model.clocks.empty()?"liberty_register_clock":"liberty_combinational");
      }
      models_.emplace(master,std::move(model));
    }
  }
  int operator()(odb::dbInst* inst)const {
    auto it=models_.find(inst->getMaster());return it==models_.end()?2:it->second.kind;
  }
  bool clock(odb::dbITerm* pin)const {
    auto it=models_.find(pin->getInst()->getMaster());return it!=models_.end()&&it->second.clocks.count(pin->getMTerm());
  }
  void write(const char* filename)const {
    std::ofstream out(filename);out<<"master\tkind\treason\tclock_pins\n";
    std::vector<std::tuple<std::string,int,std::string,std::size_t>> rows;
    for(const auto& [master,model]:models_)rows.emplace_back(master->getConstName(),model.kind,model.reason,model.clocks.size());
    std::sort(rows.begin(),rows.end());
    for(const auto& [name,kind,reason,n]:rows)out<<name<<'\t'<<kind<<'\t'<<reason<<'\t'<<n<<'\n';
    if(!out)throw std::runtime_error("Closure214 Liberty model proof write");
  }
};
}
