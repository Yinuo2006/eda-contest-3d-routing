// SPDX-License-Identifier: BSD-3-Clause
#pragma once
#include "DiePartition220.h"
#include "odb/db.h"
namespace grt::partition220 {
inline bool write(odb::dbBlock* block,const char* directory) {
  if(!block)throw std::invalid_argument("Native partition needs loaded original block");
  std::map<odb::dbInst*,int> dies;
  for(auto* inst:block->getInsts()) {
    if(!safeName(inst->getConstName()) || !safeName(inst->getMaster()->getConstName()))return false;
    dies.emplace(inst,instDie(inst->getConstName(),inst->getMaster()->getConstName()));
  }
  std::map<odb::dbBTerm*,int> ports;
  for(auto* port:block->getBTerms()) {
    if(!safeName(port->getConstName()))return false;
    int mask=0;
    for(auto* pin:port->getBPins())for(auto* box:pin->getBoxes()) {
      auto* layer=box->getTechLayer();if(layer)mask|=layerDie(layer->getConstName());
    }
    if(mask==3)throw std::runtime_error("DEF pin spans both dies: "+port->getName());
    ports.emplace(port,mask);
  }
  std::vector<std::string> bottom,upper,special;
  for(auto* net:block->getNets()) {
    // DEF SPECIALNETS are not read by the Python NETS-only parser.
    if(net->isSpecial())continue;
    const std::string name=net->getConstName();if(!safeName(name))return false;
    const auto terms=net->getITerms();const auto bterms=net->getBTerms();
    const auto count=terms.size()+bterms.size();
    // The Python regex also counts route coordinate pairs. Fall back if that
    // distinction can change the >=2 test; ordinary multi-terminal nets are safe.
    if(count<2 && net->getWire()!=nullptr)return false;
    int mask=0;
    for(auto* term:terms) {
      auto* inst=term->getInst();const std::string iname=inst->getConstName();
      const std::string pin=term->getMTerm()->getConstName();
      if(!safeName(pin))return false;
      if((starts(iname,"HBT_") || starts(iname,"LS_HBT_")) && (pin=="BOT" || pin=="TOP"))mask|=pin=="BOT"?1:2;
      else mask|=dies.at(inst);
    }
    for(auto* port:bterms)mask|=ports.at(port);
    const int die=classify(name,count,mask);
    (die==1?bottom:(die==2?upper:special)).push_back(name);
  }
  const std::string root=directory;
  output(root+"/bottom_2d.txt",bottom);output(root+"/upper_2d.txt",upper);output(root+"/special.txt",special);
  return true;
}
}
