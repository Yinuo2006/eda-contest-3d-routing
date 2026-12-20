// SPDX-License-Identifier: BSD-3-Clause
// Exact read-only OpenDB snapshots around our own strict-pair construction.
// No STA objects, hashes, approximation, clocks or route changes are involved.
#pragma once
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <fstream>
#include <memory>
#include <set>
#include <stdexcept>
#include <string>
#include <tuple>
#include <unordered_map>
#include <vector>
#include "odb/db.h"

namespace grt::snapshot205 {
using Clock = std::chrono::steady_clock;
using Placement = std::tuple<std::string, std::string, std::string, int, int, int, int>;
using TermIds = std::vector<std::uintptr_t>;

inline Placement placement(odb::dbInst* inst) {
  auto* box = inst->getBBox();
  return {inst->getMaster()->getConstName(), inst->getOrient().getString(),
          inst->getPlacementStatus().getString(), box->xMin(), box->yMin(), box->xMax(), box->yMax()};
}

template<class Set> TermIds ids(const Set& set) {
  TermIds result;
  result.reserve(set.size());
  for (auto* term : set) result.push_back(reinterpret_cast<std::uintptr_t>(term));
  std::sort(result.begin(), result.end());
  return result;
}

struct NetRecord {
  odb::dbNet* identity;
  TermIds iterms, bterms;
};

struct Snapshot {
  odb::dbBlock* block = nullptr;
  std::unordered_map<std::string, Placement> placements;
  std::unordered_map<std::string, NetRecord> unchanged;
  std::size_t net_count = 0, groups = 0, hbt_count = 0;
  std::uint64_t begin_us = 0, finish_us = 0;
  bool finished = false;

  Snapshot(odb::dbBlock* b, const std::set<std::string>& targets): block(b), groups(targets.size()) {
    const auto began = Clock::now();
    if (!b) throw std::invalid_argument("Snapshot205 missing fresh block");
    for (const auto& name : targets)
      if (!b->findNet(name.c_str())) throw std::invalid_argument("Snapshot205 missing original target");
    for (auto* inst : b->getInsts()) {
      auto value = placement(inst);
      const auto& master = std::get<0>(value);
      if (master == "HBT_BOTIN" || master == "HBT_TOPIN") ++hbt_count;
      if (!placements.emplace(inst->getConstName(), std::move(value)).second)
        throw std::logic_error("Snapshot205 repeated original instance");
    }
    net_count = b->getNets().size();
    for (auto* net : b->getNets()) {
      const std::string name = net->getConstName();
      if (targets.count(name)) continue;
      if (!unchanged.emplace(name, NetRecord{net, ids(net->getITerms()), ids(net->getBTerms())}).second)
        throw std::logic_error("Snapshot205 repeated original net");
    }
    if (unchanged.size() + groups != net_count) throw std::logic_error("Snapshot205 original net census");
    begin_us = std::chrono::duration_cast<std::chrono::microseconds>(Clock::now()-began).count();
  }

  void verify(odb::dbBlock* actual) {
    const auto began = Clock::now();
    if (actual != block || finished) throw std::logic_error("Snapshot205 wrong or completed block");
    if (actual->getInsts().size() != placements.size()+2*groups || actual->getNets().size() != net_count+2*groups)
      throw std::logic_error("Snapshot205 final complete census differs");
    for (const auto& [name, expected] : placements) {
      auto* inst = actual->findInst(name.c_str());
      if (!inst || placement(inst) != expected) throw std::logic_error("Snapshot205 original placement/master changed: "+name);
    }
    for (const auto& [name, expected] : unchanged) {
      auto* net = actual->findNet(name.c_str());
      if (!net || net != expected.identity || ids(net->getITerms()) != expected.iterms || ids(net->getBTerms()) != expected.bterms)
        throw std::logic_error("Snapshot205 original non-target net changed: "+name);
    }
    finish_us = std::chrono::duration_cast<std::chrono::microseconds>(Clock::now()-began).count();
    finished = true;
  }
};

inline std::unique_ptr<Snapshot> saved;

inline Snapshot& state() {
  if (!saved) throw std::logic_error("Snapshot205 missing original snapshot");
  return *saved;
}

inline void begin(odb::dbBlock* block, const char* file) {
  if (saved && !saved->finished) throw std::logic_error("Snapshot205 reentrant construction");
  std::ifstream in(file);
  if (!in) throw std::runtime_error("Snapshot205 target list open");
  std::set<std::string> targets;
  std::string line;
  while (std::getline(in, line)) {
    if (line.empty() || line.find_first_of("\t\r") != std::string::npos || !targets.insert(line).second)
      throw std::invalid_argument("Snapshot205 invalid/repeated original name");
  }
  if (!in.eof()) throw std::runtime_error("Snapshot205 target list read");
  saved = std::make_unique<Snapshot>(block, targets);
}

inline void write(const char* file) {
  const auto& s = state();
  if (!s.finished) throw std::logic_error("Snapshot205 not verified");
  std::ofstream out(file);
  out << "key\tvalue\nmode\tnative\noriginal_instances\t" << s.placements.size()
      << "\noriginal_non_target_nets\t" << s.unchanged.size() << "\noriginal_nets\t" << s.net_count
      << "\ngroups\t" << s.groups << "\noriginal_hbts\t" << s.hbt_count << "\nbegin_us\t" << s.begin_us << "\nfinish_us\t" << s.finish_us
      << "\nall_original_instances_verified\t1\nall_non_target_nets_verified\t1\n";
  if (!out) throw std::runtime_error("Snapshot205 proof write");
}
}
