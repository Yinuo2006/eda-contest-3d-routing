// SPDX-License-Identifier: BSD-3-Clause
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <numeric>
#include <stdexcept>
#include <vector>

namespace grt::regional139 {
// Bounded proportional water filling followed by stable largest remainders.
// Zero edges remain zero, positive edges keep >=1, total budget is exact.
inline std::vector<int> allocate(const std::vector<int>& upper,
                                 const std::vector<double>& weights,
                                 std::uint64_t total)
{
  if(upper.size()!=weights.size())throw std::invalid_argument("regional139 sizes");
  std::uint64_t positive=0,available=0;
  for(std::size_t i=0;i<upper.size();++i){
    if(upper[i]<0||upper[i]>65535||!std::isfinite(weights[i])||weights[i]<=0)
      throw std::invalid_argument("regional139 invalid input");
    positive+=upper[i]>0;available+=upper[i];
  }
  if(total<positive||total>available)throw std::invalid_argument("regional139 budget");
  const auto budget=total-positive;
  double hi=1;
  auto sum=[&](double scale){double s=0;for(std::size_t i=0;i<upper.size();++i)
    if(upper[i])s+=std::min(double(upper[i]-1),scale*weights[i]);return s;};
  while(sum(hi)<double(budget)&&hi<1e12)hi*=2;
  double lo=0;for(int k=0;k<64;++k){const double mid=(lo+hi)*0.5;
    if(sum(mid)<double(budget))lo=mid;else hi=mid;}
  std::vector<int> result(upper.size(),0);
  std::vector<std::pair<double,std::size_t>> remainder;
  std::uint64_t assigned=positive;
  for(std::size_t i=0;i<upper.size();++i)if(upper[i]){
    const double ideal=std::min(double(upper[i]-1),lo*weights[i]);
    const int n=int(std::floor(ideal));result[i]=1+n;assigned+=n;
    if(result[i]<upper[i])remainder.push_back({ideal-n,i});
  }
  if(assigned>total||total-assigned>remainder.size())throw std::logic_error("regional139 rounding");
  std::sort(remainder.begin(),remainder.end(),[](const auto& a,const auto& b){
    return a.first!=b.first?a.first>b.first:a.second<b.second;});
  for(std::uint64_t n=0;n<total-assigned;++n)++result[remainder[n].second];
  return result;
}
} // namespace grt::regional139
