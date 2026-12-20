// SPDX-License-Identifier: BSD-3-Clause
// Optional, coarse function scopes. No routing data or scheduling is changed.
#pragma once
#include <chrono>
#include <cstdlib>
#include <fstream>
#include <iomanip>
#include <map>
#include <memory>
#include <stdexcept>
#include <string>

namespace stage4 {
using Clock = std::chrono::steady_clock;
struct Stat { unsigned long long calls=0; double inclusive=0, own=0; };
struct Frame { Frame* parent=nullptr; double children=0; };
struct Context {
  std::map<std::string,Stat> stats;
  Frame* current=nullptr;
};
inline Context*& active() { static thread_local Context* value=nullptr; return value; }

class Scope {
 public:
  explicit Scope(const char* name) : context_(active()), name_(name) {
    if (!context_) { return; }
    frame_.parent=context_->current;
    context_->current=&frame_;
    start_=Clock::now();
  }
  ~Scope() noexcept {
    if (!context_) { return; }
    const double elapsed=std::chrono::duration<double>(Clock::now()-start_).count();
    // Fixed stage labels only; this is not a per-net/per-edge event trace.
    try {
      auto& stat=context_->stats[name_];
      ++stat.calls; stat.inclusive+=elapsed; stat.own+=elapsed-frame_.children;
    } catch (...) { /* Missing/inconsistent output is rejected by the reader. */ }
    if (frame_.parent) { frame_.parent->children+=elapsed; }
    context_->current=frame_.parent;
  }
  Scope(const Scope&)=delete;
  Scope& operator=(const Scope&)=delete;
 private:
  Context* context_;
  const char* name_;
  Frame frame_;
  Clock::time_point start_;
};

class Session {
 public:
  explicit Session(int layers) : previous_(active()), layers_(layers) {
    const char* mode=std::getenv("ENGINE_V4_STAGE_PROFILE");
    if (!mode || std::string(mode)=="0") { return; }
    if (std::string(mode)!="1" || previous_) {
      throw std::invalid_argument("ENGINE_V4 requires mode 0/1 and non-nested sessions");
    }
    const char* directory=std::getenv("ENGINE_V4_STAGE_DIRECTORY");
    if (!directory || !*directory) { throw std::invalid_argument("ENGINE_V4 missing stage directory"); }
    directory_=directory;
    std::ifstream prior(directory_+"/stages_"+std::to_string(layers_)+".tsv");
    if (prior.good()) { throw std::invalid_argument("ENGINE_V4 refuses duplicate die session output"); }
    active()=&context_;
    root_=std::make_unique<Scope>("fastroute_run");
  }
  ~Session() noexcept {
    if (!root_) { return; }
    root_.reset();
    active()=previous_;
    try {
      std::ofstream out(directory_+"/stages_"+std::to_string(layers_)+".tsv");
      out << "stage\tcalls\tinclusive_seconds\town_seconds\n" << std::setprecision(17);
      for (const auto& row : context_.stats) {
        out << row.first << '\t' << row.second.calls << '\t'
            << row.second.inclusive << '\t' << row.second.own << '\n';
      }
      out.close();
    } catch (...) { /* Controller requires a valid complete TSV for each die. */ }
  }
  Session(const Session&)=delete;
  Session& operator=(const Session&)=delete;
 private:
  Context* previous_;
  int layers_;
  std::string directory_;
  Context context_;
  std::unique_ptr<Scope> root_;
};
} // namespace stage4
