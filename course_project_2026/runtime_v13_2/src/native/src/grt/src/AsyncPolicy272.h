// SPDX-License-Identifier: BSD-3-Clause
// Current linked Liberty + original SDC metadata only. No path search or edits.
#pragma once
#include "AsyncFeatures238.h"
namespace grt::async272 {
inline bool inspect(odb::dbBlock* block,sta::dbNetwork* network,sta::dbSta* engine,
                    const char* output) {
 if(!block||!network||!engine)throw std::invalid_argument("Async272 unlinked input");
 auto start=std::chrono::steady_clock::now();
 std::unordered_map<odb::dbMaster*,async238::Model> models;
 std::uint64_t scanned=0,large=0,async_large=0,qualified=0,incomplete=0,maximum=0;
 for(auto* net:block->getNets()) {
  ++scanned;
  if(net->isSpecial()||net->getSigType()!=odb::dbSigType::SIGNAL||net->getTermCount()<4096)continue;
  ++large;std::uint64_t count=0;
  for(auto* t:net->getITerms()) {
   auto* inst=t->getInst();auto* master=inst->getMaster();
   auto it=models.find(master);if(it==models.end())it=models.emplace(master,async238::model(inst,network)).first;
   if(it->second.asynchronous.count(t->getMTerm()->getName()))++count;
  }
  maximum=std::max(maximum,count);if(count<4096)continue;++async_large;
  auto r=async238::root(net,network,engine,models);incomplete+=!r.complete;
  qualified+=r.complete&&r.primary&&r.constrained&&!r.clock;
 }
 auto us=std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-start).count();
 std::ofstream out(output);
 out<<"scanned_nets\tlarge_signal_nets\tlarge_async_nets\tmaximum_async_loads\tqualified_roots\tincomplete_roots\tthreshold\tactive\twall_us\tSTA_Path_queries\tdesign_writes\tcapacity_changes\n";
 out<<scanned<<'\t'<<large<<'\t'<<async_large<<'\t'<<maximum<<'\t'<<qualified<<'\t'<<incomplete<<"\t4096\t"<<(qualified>0)<<'\t'<<us<<"\t0\t0\t0\n";
 if(!out)throw std::runtime_error("Async272 aggregate output failed");
 return qualified>0;
}
}
