// SPDX-License-Identifier: BSD-3-Clause
// Read-only OpenDB coarse structural census. Clock filtering remains in Tcl/STA.
#pragma once
#include <algorithm>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>
#include "odb/db.h"
namespace grt::structural192 {
inline void write(odb::dbBlock* block, const char* filename) {
  if(!block)throw std::invalid_argument("Structural192 needs a fresh block");
  struct Row {std::string name;double span;std::size_t count;};
  std::vector<Row> rows;std::uint64_t scanned=0;
  for(auto* net:block->getNets()) {
    ++scanned;
    if(net->getSigType()!=odb::dbSigType::SIGNAL || net->isSpecial()
       || !net->getBTerms().empty() || net->getWire()!=nullptr
       || net->getNonDefaultRule()!=nullptr)continue;
    const auto terms=net->getITerms();const auto n=terms.size();
    if(n<17 || n>4097)continue;
    int drivers=0,loads=0;bool valid=true;
    double xmin=1e30,xmax=-1e30,ymin=1e30,ymax=-1e30;
    for(auto* t:terms) {
      auto* inst=t->getInst();auto* mt=t->getMTerm();
      const std::string master=inst->getMaster()->getConstName();
      if(master.size()<7 || master.compare(master.size()-7,7,"_bottom")!=0
         || mt->getSigType()!=odb::dbSigType::SIGNAL){valid=false;break;}
      if(mt->getIoType()==odb::dbIoType::OUTPUT)++drivers;
      else if(mt->getIoType()==odb::dbIoType::INPUT)++loads;
      else {valid=false;break;}
      auto* box=inst->getBBox();
      const double x=(double(box->xMin())+box->xMax())/2.0;
      const double y=(double(box->yMin())+box->yMax())/2.0;
      xmin=std::min(xmin,x);xmax=std::max(xmax,x);
      ymin=std::min(ymin,y);ymax=std::max(ymax,y);
    }
    if(!valid || drivers!=1 || loads!=int(n)-1)continue;
    const double span=xmax-xmin+ymax-ymin;
    if(span<80.0*block->getDbUnitsPerMicron())continue;
    const std::string name=net->getConstName();
    if(name.find_first_of("\t\r\n")!=std::string::npos)throw std::invalid_argument("Structural192 TSV name");
    rows.push_back({name,span,n});
  }
  std::ofstream out(filename);out<<std::setprecision(17);
  out<<"#\t"<<scanned<<'\t'<<rows.size()<<'\n';
  for(const auto& r:rows)out<<r.name<<'\t'<<r.span<<'\t'<<r.count<<'\n';
  if(!out)throw std::runtime_error("Structural192 census write");
}
}
