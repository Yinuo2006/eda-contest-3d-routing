// SPDX-License-Identifier: BSD-3-Clause
// Experimental spatial reservation model, inspired by SPRoute 2.0.
#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <vector>

namespace grt::spatial3 {
struct Point { int x, y; };
struct Fields {
  int width = 0, height = 0;
  std::uint64_t pins = 0, clamped = 0;
  double pin90 = 1, h90 = 1, v90 = 1;
  std::vector<double> pin, h, v;
};

inline std::vector<double> smooth(const std::vector<double>& input, int w, int h)
{
  std::vector<double> out(input.size(), 0);
  for (int y = 0; y < h; ++y) {
    for (int x = 0; x < w; ++x) {
      int count = 0;
      for (int yy = std::max(0, y - 1); yy <= std::min(h - 1, y + 1); ++yy) {
        for (int xx = std::max(0, x - 1); xx <= std::min(w - 1, x + 1); ++xx) {
          out[y * w + x] += input[yy * w + xx];
          ++count;
        }
      }
      out[y * w + x] /= count;
    }
  }
  return out;
}

inline double positive90(const std::vector<double>& values)
{
  std::vector<double> positive;
  for (double v : values) {
    if (!std::isfinite(v) || v < 0) {
      throw std::invalid_argument("non-finite/negative spatial field");
    }
    if (v > 1e-12) { positive.push_back(v); }
  }
  if (positive.empty()) { return 1; }
  std::sort(positive.begin(), positive.end());
  return positive[(positive.size() - 1) * 9 / 10];
}

inline Fields build(int w, int h, const std::vector<std::vector<Point>>& nets)
{
  if (w < 1 || h < 1 || static_cast<std::uint64_t>(w) * h > 50000000) {
    throw std::invalid_argument("invalid spatial grid size");
  }
  Fields f;
  f.width = w; f.height = h;
  f.pin.assign(static_cast<std::size_t>(w) * h, 0);
  const int stride = w + 1;
  std::vector<double> hd(static_cast<std::size_t>(w + 1) * (h + 1), 0), vd(hd.size(), 0);
  auto rectangle = [&](std::vector<double>& d, int x0, int y0, int x1, int y1, double val) {
    d[y0 * stride + x0] += val;
    d[y0 * stride + x1 + 1] -= val;
    d[(y1 + 1) * stride + x0] -= val;
    d[(y1 + 1) * stride + x1 + 1] += val;
  };
  for (const auto& net : nets) {
    if (net.empty()) { continue; }
    int x0 = w, y0 = h, x1 = 0, y1 = 0;
    for (auto p : net) {
      ++f.pins;
      const int x = std::clamp(p.x, 0, w - 1), y = std::clamp(p.y, 0, h - 1);
      f.clamped += (x != p.x || y != p.y);
      f.pin[y * w + x] += 1;
      x0 = std::min(x0, x); x1 = std::max(x1, x);
      y0 = std::min(y0, y); y1 = std::max(y1, y);
    }
    // Grid-unit directional HPWL divided by inclusive bbox area. A one-row
    // or one-column net has finite area; a local net contributes pins only.
    const double area = static_cast<double>(x1 - x0 + 1) * (y1 - y0 + 1);
    rectangle(hd, x0, y0, x1, y1, (x1 - x0) / area);
    rectangle(vd, x0, y0, x1, y1, (y1 - y0) / area);
  }
  f.h.resize(f.pin.size()); f.v.resize(f.pin.size());
  for (int y = 0; y < h; ++y) {
    for (int x = 0; x < w; ++x) {
      const int i = y * stride + x;
      for (auto* d : {&hd, &vd}) {
        if (x) { (*d)[i] += (*d)[i - 1]; }
        if (y) { (*d)[i] += (*d)[i - stride]; }
        if (x && y) { (*d)[i] -= (*d)[i - stride - 1]; }
      }
      f.h[y * w + x] = std::max(0.0, hd[i]);
      f.v[y * w + x] = std::max(0.0, vd[i]);
    }
  }
  f.pin = smooth(f.pin, w, h); f.h = smooth(f.h, w, h); f.v = smooth(f.v, w, h);
  f.pin90 = positive90(f.pin); f.h90 = positive90(f.h); f.v90 = positive90(f.v);
  return f;
}

inline std::vector<double> edgePressure(const Fields& f, bool horizontal)
{
  std::vector<double> out;
  const auto& rudy = horizontal ? f.h : f.v;
  const double r90 = horizontal ? f.h90 : f.v90;
  auto pressure = [&](int x, int y) {
    const int i = y * f.width + x;
    return 0.5 * std::min(4.0, f.pin[i] / f.pin90)
           + 0.5 * std::min(4.0, rudy[i] / r90);
  };
  for (int y = 0; y < f.height - (horizontal ? 0 : 1); ++y) {
    for (int x = 0; x < f.width - (horizontal ? 1 : 0); ++x) {
      out.push_back((pressure(x, y) + pressure(x + (horizontal ? 1 : 0), y + (horizontal ? 0 : 1))) * 0.5);
    }
  }
  return out;
}

inline double reserveRatio(double pressure, int relative_layer)
{
  return (0.02 + 0.18 / (1.0 + std::exp(-4.0 * (pressure - 1.0))))
         / (1.0 + 0.25 * relative_layer);
}

inline std::vector<int> plan(const std::vector<int>& cap,
                             const std::vector<double>& pressure,
                             int relative_layer, const std::string& mode)
{
  if (cap.size() != pressure.size() || relative_layer < 0
      || (mode != "baseline" && mode != "uniform" && mode != "spatial")) {
    throw std::invalid_argument("invalid spatial plan input");
  }
  std::vector<int> result(cap);
  std::uint64_t budget = 0, available = 0;
  for (std::size_t i = 0; i < cap.size(); ++i) {
    if (cap[i] < 0 || cap[i] > 65535 || !std::isfinite(pressure[i]) || pressure[i] < 0) {
      throw std::invalid_argument("invalid capacity or pressure");
    }
    if (cap[i] == 0) { continue; }
    available += cap[i] - 1;
    if (mode != "baseline") {
      const int reduction = std::min(cap[i] - 1,
          static_cast<int>(std::floor(cap[i] * reserveRatio(pressure[i], relative_layer) + 0.5)));
      result[i] -= reduction; budget += reduction;
    }
  }
  if (mode == "uniform" && available) {
    // Exact integer apportionment of the SAME spatial reservation budget to
    // all usable edges, proportional to cap-1. Stable y/x order, no random tie.
    std::uint64_t remainder = 0, assigned = 0;
    for (std::size_t i = 0; i < cap.size(); ++i) {
      if (!cap[i]) { continue; }
      const auto numerator = static_cast<std::uint64_t>(cap[i] - 1) * budget + remainder;
      const auto reduction = numerator / available;
      remainder = numerator % available;
      result[i] = cap[i] - static_cast<int>(reduction);
      assigned += reduction;
    }
    if (assigned != budget) { throw std::logic_error("uniform budget mismatch"); }
  }
  return result;
}

inline std::uint64_t digest(const std::vector<int>& values)
{
  std::uint64_t h = UINT64_C(14695981039346656037);
  for (auto v : values) {
    for (int b = 0; b < 4; ++b) { h = (h ^ ((v >> (b * 8)) & 255)) * UINT64_C(1099511628211); }
  }
  return h;
}
} // namespace grt::spatial3
