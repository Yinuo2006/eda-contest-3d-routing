// A deliberately narrow fast path. Every unrecognized line uses the original
// GlobalRouter stringstream/stoi parser, including all malformed input handling.
#pragma once
#include <array>
#include <chrono>
#include <climits>
#include <cstdlib>
#include <fstream>
#include <iomanip>
#include <stdexcept>
#include <string>

namespace engineGuide30 {
inline bool canonicalNet(const std::string& s)
{
  if (s.empty()) return false;
  for (unsigned char c : s) if (c <= 32 || c >= 127) return false;
  return true;
}

// Recognize exactly four signed decimal int fields, single ASCII spaces, and
// one non-whitespace layer token. Overflow, '+' and other spellings fall back.
inline bool rectangle(const std::string& s, std::array<int, 4>& xy,
                      std::string& layer)
{
  std::size_t i = 0;
  for (int field = 0; field < 4; ++field) {
    bool neg = i < s.size() && s[i] == '-';
    if (neg) ++i;
    const auto start = i;
    const unsigned limit = neg ? unsigned(INT_MAX) + 1U : unsigned(INT_MAX);
    unsigned value = 0;
    while (i < s.size() && s[i] >= '0' && s[i] <= '9') {
      const unsigned digit = unsigned(s[i] - '0');
      if (value > (limit - digit) / 10U) return false;
      value = value * 10U + digit;
      ++i;
    }
    if (i == start || i == s.size() || s[i++] != ' ') return false;
    xy[field] = neg ? (value == unsigned(INT_MAX) + 1U ? INT_MIN : -int(value))
                    : int(value);
  }
  if (i == s.size()) return false;
  for (std::size_t j = i; j < s.size(); ++j) {
    const auto c = static_cast<unsigned char>(s[j]);
    if (c <= 32 || c >= 127) return false;
  }
  layer.assign(s, i, std::string::npos);
  return true;
}

struct Profile {
  using Clock = std::chrono::steady_clock;
  Clock::time_point start = Clock::now();
  std::ofstream out;
  bool fast = false;
  unsigned long long lines = 0, net_fast = 0, rect_fast = 0, fallback = 0;
  Profile()
  {
    const char* mode = std::getenv("ENGINE_V30_GUIDE_PARSE_MODE");
    if (mode && std::string(mode) != "legacy" && std::string(mode) != "fast")
      throw std::invalid_argument("Unknown ENGINE_V30_GUIDE_PARSE_MODE");
    fast = mode && std::string(mode) == "fast";
    const char* path = std::getenv("ENGINE_V30_IMPORT_PROFILE");
    if (path && *path) {
      out.open(path);
      if (!out) throw std::runtime_error("Cannot open guide import profile");
      out << "mode\t" << (fast ? "fast" : "legacy") << '\n';
    }
  }
  void mark(const char* phase)
  {
    if (out) out << phase << '\t' << std::setprecision(12)
                 << std::chrono::duration<double>(Clock::now() - start).count()
                 << '\n';
  }
  void finish()
  {
    mark("complete");
    if (out) out << "lines\t" << lines << "\nnet_fast\t" << net_fast
                 << "\nrect_fast\t" << rect_fast << "\nfallback\t" << fallback
                 << '\n';
  }
};
}  // namespace engineGuide30
