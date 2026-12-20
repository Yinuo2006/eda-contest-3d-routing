// SPDX-License-Identifier: BSD-3-Clause
// Pure numeric, bounded exact complete-cohort score over supplied legal sites.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <limits>
#include <vector>
#ifdef _WIN32
#define EXPORT226 __declspec(dllexport)
#else
#define EXPORT226 __attribute__((visibility("default")))
#endif
extern "C" {
struct Site226 {std::int64_t x,y;double cx,cy;};
struct Load226 {double x,y,direct,unused;};
static_assert(sizeof(Site226)==32 && sizeof(Load226)==32,"Numeric ABI337");
// Status 2 is a deterministic work-cap rejection, never a partial positive plan.
EXPORT226 int rank_pair226(std::uint64_t ns,const Site226* sources,
    std::uint64_t nr,const Site226* returns,std::uint64_t nl,const Load226* loads,
    std::uint64_t ng,const std::uint64_t* offsets,const std::uint64_t* indices,
    const double* weights,double dx,double dy,double units,double radius,
    double extra_limit,double forced_ratio,double min_direct,std::uint64_t cap,
    std::uint64_t* selected_source,std::uint64_t* selected_return,
    double* out_score,double* out_extra,std::uint8_t* out_mask) noexcept {
  try {
    if(ns>4096||nr>100000||nl>8192||ng>16384||!selected_source||!selected_return||!out_score||!out_extra
       ||(ns&&!sources)||(nr&&!returns)||(nl&&(!loads||!out_mask))||(ng&&(!offsets||!indices||!weights)))return -1;
    const auto finite=[](double v){return std::isfinite(v)&&std::abs(v)<1e15;};
    if(!finite(dx)||!finite(dy)||!finite(units)||units<=0||!finite(radius)||radius<0||!finite(extra_limit)||extra_limit<0
       ||!finite(forced_ratio)||forced_ratio<1||!finite(min_direct)||min_direct<0)return -2;
    for(std::uint64_t i=0;i<ns;++i)if(!finite(sources[i].cx)||!finite(sources[i].cy))return -2;
    for(std::uint64_t i=0;i<nr;++i)if(!finite(returns[i].cx)||!finite(returns[i].cy))return -2;
    for(std::uint64_t i=0;i<nl;++i)if(!finite(loads[i].x)||!finite(loads[i].y)||!finite(loads[i].direct)||loads[i].direct<0)return -2;
    if(!ng||!ns||!nr||!nl)return 0;
    if(offsets[0]!=0)return -2;
    if(offsets[ng]>2000000)return 2;
    for(std::uint64_t g=0;g<ng;++g) {
      if(offsets[g+1]<=offsets[g]||offsets[g+1]>offsets[ng]||!finite(weights[g])||weights[g]<=0||std::floor(weights[g])!=weights[g])return -2;
    }
    for(std::uint64_t g=0;g<ng;++g) {
      for(auto i=offsets[g];i<offsets[g+1];++i)if(indices[i]>=nl||(i>offsets[g]&&indices[i]<=indices[i-1]))return -2;
    }
    const std::uint64_t width=nl+offsets[ng];
    if(ns && nr>cap/ns)return 2;
    const std::uint64_t pairs=ns*nr;if(pairs && width>cap/pairs)return 2;
    bool found=false;double best=-std::numeric_limits<double>::infinity(),best_extra=0;
    std::uint64_t bs=0,br=0;std::vector<std::uint8_t> feasible(nl),useful(nl);
    std::vector<double> saved(nl),extra(nl);
    for(std::uint64_t s=0;s<ns;++s) {
      const auto a=sources[s];const double so=std::abs(a.cx-dx)+std::abs(a.cy-dy);
      for(std::uint64_t r=0;r<nr;++r) {
        const auto b=returns[r];if(a.x==b.x&&a.y==b.y)continue;
        const double trunk=std::abs(a.cx-b.cx)+std::abs(a.cy-b.cy);
        std::fill(feasible.begin(),feasible.end(),0);std::fill(useful.begin(),useful.end(),0);
        for(std::uint64_t i=0;i<nl;++i) {
          const auto p=loads[i];const double ro=std::abs(b.cx-p.x)+std::abs(b.cy-p.y),forced=so+trunk+ro;
          saved[i]=(p.direct-so-ro)/units;extra[i]=std::max(0.,(forced-p.direct)/units);
          feasible[i]=p.direct>=min_direct&&ro<=radius&&forced-p.direct<=extra_limit&&forced<=forced_ratio*p.direct;
        }
        double score=0.,covered335=0.;
        for(std::uint64_t g=0;g<ng;++g) {
          double gain=std::numeric_limits<double>::infinity();bool complete=true;
          for(auto j=offsets[g];j<offsets[g+1];++j) {const auto i=indices[j];if(!feasible[i]){complete=false;break;}gain=std::min(gain,saved[i]);}
          if(complete&&gain>0) {score+=weights[g]*gain;covered335+=weights[g];for(auto j=offsets[g];j<offsets[g+1];++j)useful[indices[j]]=1;}
        }
        if(!(score>0)||covered335<128)continue;
        double maximum_extra=0.;for(std::uint64_t i=0;i<nl;++i)if(useful[i])maximum_extra=std::max(maximum_extra,extra[i]);
        bool better=!found||score>best;
        if(found&&score==best) {
          const auto aa=sources[bs],bb=returns[br];
          better=maximum_extra<best_extra || (maximum_extra==best_extra && (a.x<aa.x||(a.x==aa.x&&(a.y<aa.y||(a.y==aa.y&&(b.x<bb.x||(b.x==bb.x&&b.y<bb.y)))))));
        }
        if(better){found=true;best=score;best_extra=maximum_extra;bs=s;br=r;std::memcpy(out_mask,useful.data(),nl);}
      }
    }
    if(!found)return 0;
    *selected_source=bs;*selected_return=br;*out_score=best;*out_extra=best_extra;return 1;
  } catch(...) {return -3;}
}
}
