// SPDX-License-Identifier: BSD-3-Clause
// Coarse global resource regime. No design identifiers or timing histories.
#pragma once
#include <algorithm>
#include <cmath>

namespace grt::adaptive180 {
constexpr double kWireDominance = 1.5;
struct Choice { double pressure; bool strong; bool finite; };
inline Choice choose(double pin90, double h90, double v90, bool compatible) {
  const bool valid=std::isfinite(pin90)&&std::isfinite(h90)&&std::isfinite(v90)
      &&pin90>0&&h90>=0&&v90>=0;
  const double ratio=valid?std::max(h90,v90)/pin90:0;
  const bool finite=valid&&std::isfinite(ratio);
  return {finite?ratio:0,finite&&compatible&&ratio>=kWireDominance,finite};
}
inline int adjusted(int raw, float reservation) {
  const int c=static_cast<int>(std::floor(float(raw)*(1-reservation)));
  return raw>0&&reservation!=1?std::max(c,1):c;
}
} // namespace grt::adaptive180
