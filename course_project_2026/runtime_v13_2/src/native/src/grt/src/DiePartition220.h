// SPDX-License-Identifier: BSD-3-Clause
// Read-only equivalent of export_die_net_lists.py for ordinary, loaded nets.
#pragma once
#include <algorithm>
#include <cctype>
#include <cstddef>
#include <fstream>
#include <map>
#include <stdexcept>
#include <string>
#include <vector>
namespace grt::partition220 {
inline bool ends(const std::string& s,const std::string& suffix) {
  return s.size()>=suffix.size() && s.compare(s.size()-suffix.size(),suffix.size(),suffix)==0;
}
inline bool starts(const std::string& s,const std::string& prefix) {return s.compare(0,prefix.size(),prefix)==0;}
inline int nameDie(const std::string& s) {
  if(ends(s,"_bottom") || starts(s,"HBT_BOTIN_"))return 1;
  if(ends(s,"_upper") || starts(s,"HBT_TOPIN_"))return 2;
  return 0;
}
inline int instDie(const std::string& name,const std::string& master) {
  const int d=nameDie(name);return d?d:nameDie(master);
}
inline int terminalDie(const std::string& inst,const std::string& master,const std::string& pin) {
  if(starts(inst,"HBT_") || starts(inst,"LS_HBT_")) {
    if(pin=="BOT")return 1;
    if(pin=="TOP")return 2;
  }
  return instDie(inst,master);
}
inline int layerDie(const std::string& layer) {
  if(!starts(layer,"metal") || layer.size()==5)return 0;
  unsigned n=0;
  for(std::size_t i=5;i<layer.size();++i) {
    if(layer[i]<'0' || layer[i]>'9')return 0;
    if(n>1000000)return 2;
    n=n*10+unsigned(layer[i]-'0');
  }
  return n<=10?1:2;
}
inline bool shareName(const std::string& s) {return ends(s,"_SN0")||ends(s,"_SN1")||ends(s,"_SN2");}
// The original exporter assigns missing-manifest layer-share names to special.
inline int classify(const std::string& name,std::size_t terminals,int mask) {
  if(shareName(name) || terminals<2)return 0;
  if(ends(name,"_BOT"))return 1;
  if(ends(name,"_TOP"))return 2;
  return mask==1?1:(mask==2?2:0);
}
inline bool safeName(const std::string& s) {
  return !s.empty() && std::none_of(s.begin(),s.end(),[](unsigned char c){return std::isspace(c)!=0;});
}
inline void output(const std::string& path,std::vector<std::string>& names) {
  std::sort(names.begin(),names.end());names.erase(std::unique(names.begin(),names.end()),names.end());
  std::ofstream f(path,std::ios::binary|std::ios::trunc);
  for(const auto& name:names)f<<name<<'\n';
  if(!f)throw std::runtime_error("Native die-list write failed: "+path);
}
}
