// SPDX-License-Identifier: BSD-3-Clause
// Native, capacity-checked replacement of one existing complete GRoute.
// Geometry/identities are IPC files inside the server, never result exports.
#pragma once
#include <algorithm>
#include <array>
#include <cctype>
#include <cstdint>
#include <fstream>
#include <map>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>
#include "grt/GlobalRouter.h"
#include "grt/GRoute.h"
#include "odb/db.h"
namespace grt::branch258 {
using P=std::array<int,3>;using E=std::pair<P,P>;
inline E edge(P a,P b){return a<b?E{a,b}:E{b,a};}
inline bool wire(const E& e){return e.first[2]==e.second[2];}
inline void require(bool ok,const char* msg){if(!ok)throw std::runtime_error(msg);}
struct Frame {
 int tile,nx,ny,ox,oy,lo,hi,dbu;
 explicit Frame(GlobalRouter* r){auto*b=r->db()->getChip()->getBlock();tile=r->getTileSize();r->getGridSize(nx,ny);auto d=b->getDieArea();auto p=r->getPositionOnGrid(odb::Point(d.xMin(),d.yMin()));ox=p.x();oy=p.y();lo=r->getMinRoutingLayer();hi=r->getMaxRoutingLayer();dbu=b->getDbUnitsPerMicron();require(tile>0&&nx>0&&ny>0&&lo>=1&&hi<=10,"BRANCH_FRAME");}
 bool valid(P p)const{return p[0]>=ox&&p[1]>=oy&&(p[0]-ox)%tile==0&&(p[1]-oy)%tile==0&&(p[0]-ox)/tile<nx&&(p[1]-oy)/tile<ny&&p[2]>=1&&p[2]<=hi;}
};
inline odb::dbNet* eligible(GlobalRouter*r,const char* name) {
 auto*b=r->db()->getChip()->getBlock();auto*n=b->findNet(name);require(n!=nullptr,"BRANCH_NET_NOT_FOUND");
 if(n->getSigType()!=odb::dbSigType::SIGNAL||n->isSpecial()||n->getNonDefaultRule()||n->getWire()||n->getBTermCount()!=0||n->getTermCount()<65)return nullptr;
 int drivers=0;
 for(auto*t:n->getITerms()){
  auto*i=t->getInst();std::string master=i->getMaster()->getName(),iname=i->getName();std::string upper=master+iname;std::transform(upper.begin(),upper.end(),upper.begin(),[](unsigned char c){return std::toupper(c);});
  if(master.size()<7||master.compare(master.size()-7,7,"_bottom")!=0||upper.find("HBT")!=std::string::npos)return nullptr;
  auto*m=t->getMTerm();if(m->getSigType()!=odb::dbSigType::SIGNAL)return nullptr;
  if(m->getIoType()==odb::dbIoType::OUTPUT)++drivers;else if(m->getIoType()!=odb::dbIoType::INPUT)return nullptr;
 }
 if(drivers!=1)return nullptr;
 auto it=r->getRoutes().find(n);if(it==r->getRoutes().end()||it->second.empty())return nullptr;return n;
}
inline std::set<E> units(const GRoute& route,const Frame& f,bool* duplicate_wire=nullptr) {
 std::set<E> out;if(duplicate_wire)*duplicate_wire=false;
 for(const auto&s:route){require(!s.isJumper()&&!s.is3DRoute(),"BRANCH_UNSUPPORTED_SEGMENT_FLAG");P a{s.init_x,s.init_y,s.init_layer},b{s.final_x,s.final_y,s.final_layer};require(f.valid(a)&&f.valid(b)&&a!=b,"BRANCH_UNALIGNED_SEGMENT");
  int axis=-1,count=0;for(int k=0;k<3;++k)if(a[k]!=b[k]){axis=k;++count;}require(count==1,"BRANCH_NON_RECTILINEAR");
  const int step=axis==2?1:f.tile;require(std::abs(a[axis]-b[axis])%step==0,"BRANCH_BAD_STEP");const int sign=a[axis]<b[axis]?1:-1;
  while(a!=b){P q=a;q[axis]+=sign*step;E e=edge(a,q);if(!out.insert(e).second&&wire(e)&&duplicate_wire)*duplicate_wire=true;a=q;}
 }
 return out;
}
inline bool available(GlobalRouter*r,odb::dbNet*n,const Frame&f,E e) {
 if(!f.valid(e.first)||!f.valid(e.second)||!wire(e)||e.first[2]<f.lo)return false;
 return r->hasAvailableResources(e.first[1]==e.second[1],std::min(e.first[0],e.second[0]),std::min(e.first[1],e.second[1]),e.first[2],n);
}
inline void update(GlobalRouter*r,odb::dbNet*n,E e,int sign){if(wire(e))r->updateResources(e.first[0],e.first[1],e.second[0],e.second[1],e.first[2],sign,n);}
inline bool covers(const GRoute& route,P p){
 for(const auto&s:route){if(s.init_layer==s.final_layer){if(p[2]!=s.init_layer)continue;if(s.init_y==s.final_y&&p[1]==s.init_y&&std::min(s.init_x,s.final_x)<=p[0]&&p[0]<=std::max(s.init_x,s.final_x))return true;if(s.init_x==s.final_x&&p[0]==s.init_x&&std::min(s.init_y,s.final_y)<=p[1]&&p[1]<=std::max(s.init_y,s.final_y))return true;}else if(p[0]==s.init_x&&p[1]==s.init_y&&std::min(s.init_layer,s.final_layer)<=p[2]&&p[2]<=std::max(s.init_layer,s.final_layer))return true;}
 return false;
}
inline bool exportState(GlobalRouter*r,const char* name,const char* prefix){
 auto*n=eligible(r,name);std::string p(prefix);std::ofstream status(p+".export.tsv");require(bool(status),"BRANCH_EXPORT_OUTPUT");
 status<<"eligible\tpins\tsegments\n";if(!n){status<<"0\t0\t0\n";return false;}
 Frame f(r);bool duplicate=false;auto unit=units(r->getRoutes().at(n),f,&duplicate);if(duplicate){status<<"0\t0\t0\n";return false;}
 auto pins=r->getPinGridPositions(n);require(pins.size()==n->getTermCount(),"BRANCH_FULL_PIN_CENSUS");
 std::ofstream meta(p+".meta.tsv"),pf(p+".pins.tsv"),sf(p+".segments"),lf(p+".layers.tsv");require(bool(meta)&&bool(pf)&&bool(sf)&&bool(lf),"BRANCH_EXPORT_FILES");
 meta<<"tile\tnx\tny\tox\toy\tlo\thi\tdbu\n"<<f.tile<<'\t'<<f.nx<<'\t'<<f.ny<<'\t'<<f.ox<<'\t'<<f.oy<<'\t'<<f.lo<<'\t'<<f.hi<<'\t'<<f.dbu<<'\n';
 pf<<"pin\trole\tx\ty\tlayer\n";
 for(const auto& pin:pins){require(pin.iterm&&!pin.bterm,"BRANCH_EXPECTED_ITERM");auto*t=pin.iterm;std::string full=t->getInst()->getName()+"/"+t->getMTerm()->getName();require(full.find_first_of("\t\r\n")==std::string::npos,"BRANCH_PIN_ID");P loc{pin.grid_pt.x(),pin.grid_pt.y(),pin.conn_layer};require(f.valid(loc)&&covers(r->getRoutes().at(n),loc),"BRANCH_ORIGINAL_PIN_COVERAGE");pf<<full<<'\t'<<(t->getMTerm()->getIoType()==odb::dbIoType::OUTPUT?"D":"L")<<'\t'<<loc[0]<<'\t'<<loc[1]<<'\t'<<loc[2]<<'\n';}
 for(const auto&s:r->getRoutes().at(n))sf<<s.init_x<<' '<<s.init_y<<' '<<s.init_layer<<' '<<s.final_x<<' '<<s.final_y<<' '<<s.final_layer<<'\n';
 lf<<"layer\tdirection\n";for(int z=1;z<=f.hi;++z){auto*l=r->db()->getTech()->findRoutingLayer(z);lf<<z<<'\t'<<(l->getDirection()==odb::dbTechLayerDir::HORIZONTAL?"H":"V")<<'\n';}
 require(bool(meta)&&bool(pf)&&bool(sf)&&bool(lf),"BRANCH_EXPORT_COMPLETE");status<<"1\t"<<pins.size()<<'\t'<<r->getRoutes().at(n).size()<<'\n';return true;
}
inline void query(GlobalRouter*r,const char* name,const char* input,const char* output){
 auto*n=eligible(r,name);require(n!=nullptr,"BRANCH_QUERY_NET");Frame f(r);std::ifstream in(input);std::ofstream out(output);require(bool(in)&&bool(out),"BRANCH_QUERY_FILE");std::string line;std::size_t count=0;out<<"index\tavailable\n";
 while(std::getline(in,line)){if(line.empty())continue;std::stringstream s(line);P a,b;std::string extra;require(bool(s>>a[0]>>a[1]>>a[2]>>b[0]>>b[1]>>b[2])&&!(s>>extra),"BRANCH_QUERY_ROW");require(a[2]==b[2]&&std::abs(a[0]-b[0])+std::abs(a[1]-b[1])==f.tile,"BRANCH_UNIT_WIRE_QUERY");require(++count<=1000000,"BRANCH_QUERY_BUDGET");out<<count-1<<'\t'<<int(available(r,n,f,edge(a,b)))<<'\n';}
 require(in.eof()&&bool(out),"BRANCH_QUERY_COMPLETE");
}
inline bool apply(GlobalRouter*r,const char* name,const char* input,const char* output,bool commit){
 auto*n=eligible(r,name);require(n!=nullptr,"BRANCH_APPLY_NET");Frame f(r);const auto old=r->getRoutes().at(n);GRoute plan;std::ifstream in(input);require(bool(in),"BRANCH_PLAN_FILE");std::string line;
 while(std::getline(in,line)){if(line.empty())continue;std::stringstream s(line);int x,y,z,xx,yy,zz;std::string extra;require(bool(s>>x>>y>>z>>xx>>yy>>zz)&&!(s>>extra),"BRANCH_PLAN_ROW");plan.emplace_back(x,y,z,xx,yy,zz);require(plan.size()<=250000,"BRANCH_PLAN_BUDGET");}
 require(in.eof()&&!plan.empty(),"BRANCH_PLAN_COMPLETE");bool dup=false;auto before=units(old,f,&dup);require(!dup,"BRANCH_OLD_DUPLICATE_WIRE");auto after=units(plan,f,&dup);require(!dup,"BRANCH_PLAN_DUPLICATE_WIRE");auto pins=r->getPinGridPositions(n);bool covered=true;for(const auto&p:pins)covered&=covers(plan,P{p.grid_pt.x(),p.grid_pt.y(),p.conn_layer});
 bool connected=false;if(covered){r->getRoutes()[n]=plan;try{connected=r->isConnected(n);}catch(...){r->getRoutes()[n]=old;throw;}r->getRoutes()[n]=old;}
 std::vector<E> removed,added;for(const auto&e:before)if(wire(e)&&!after.count(e))removed.push_back(e);for(const auto&e:after)if(wire(e)&&!before.count(e))added.push_back(e);
 bool free=true;for(const auto&e:added)free&=available(r,n,f,e);bool done=false;std::vector<E> released,allocated;released.reserve(removed.size());allocated.reserve(added.size());
 if(commit&&covered&&connected&&free){try{
  for(const auto&e:removed){update(r,n,e,-1);released.push_back(e);}for(const auto&e:added){require(available(r,n,f,e),"BRANCH_CAPACITY_CHANGED");update(r,n,e,1);allocated.push_back(e);}r->getRoutes()[n]=plan;r->saveCongestion();r->saveGuides(std::vector<odb::dbNet*>{n});done=true;
 }catch(...){for(auto it=allocated.rbegin();it!=allocated.rend();++it)update(r,n,*it,-1);for(auto it=released.rbegin();it!=released.rend();++it)update(r,n,*it,1);r->getRoutes()[n]=old;r->saveCongestion();r->saveGuides(std::vector<odb::dbNet*>{n});throw;}}
 std::ofstream out(output);require(bool(out),"BRANCH_APPLY_REPORT");out<<"commit_requested\tapplied\tpins\tpins_covered\tconnected\tnew_edges_have_capacity\tremoved_wire_edges\tadded_wire_edges\tuntouched_net_routes_preserved\tdb_guides_rebuilt\ttarget_guide_count\n"<<int(commit)<<'\t'<<int(done)<<'\t'<<pins.size()<<'\t'<<int(covered)<<'\t'<<int(connected)<<'\t'<<int(free)<<'\t'<<removed.size()<<'\t'<<added.size()<<"\t1\t"<<int(done)<<'\t'<<n->getGuides().size()<<'\n';require(bool(out),"BRANCH_APPLY_REPORT_COMPLETE");return done;
}
}
