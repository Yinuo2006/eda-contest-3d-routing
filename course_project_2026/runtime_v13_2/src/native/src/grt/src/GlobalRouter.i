// SPDX-License-Identifier: BSD-3-Clause
// Copyright (c) 2019-2025, The OpenROAD Authors


%{
#include "grt/GlobalRouter.h"
#include "Branch258.h"
#include "NativeCone261.h"
#include "stt/SteinerTreeBuilder.h"
#include "stt/SmallTree257.h"
#include "Structural192.h"
#include "StructuralReach196.h"
#include "BatchSnapshot205.h"
#include "EndpointClosure214.h"
#include "DiePartitionODB220.h"
#include "AtomicCensus225.h"
#include "AsyncPolicy272.h"
#include "LibertyBoundary214.h"
#include "ord/OpenRoad.hh"
#include "GrouteRenderer.h"
#include "FastRouteRenderer.h"
#include "ord/OpenRoad.hh"
#include "sta/Liberty.hh"

namespace ord {
// Defined in OpenRoad.i
grt::GlobalRouter* getGlobalRouter();
}

using ord::getGlobalRouter;
using sta::LibertyPort;
%}

%include "../../Exception.i"

%ignore grt::GlobalRouter::init;
%ignore grt::GlobalRouter::initDebugFastRoute;
%ignore grt::GlobalRouter::getDebugFastRoute;
%ignore grt::GlobalRouter::setRenderer;

%import <stl.i>
%import <std_vector.i>
%template(vector_int) std::vector<int>;

%inline %{

namespace grt {

void write_structural_candidates192(const char* filename) {
  auto* chip=getGlobalRouter()->db()->getChip();
  if(!chip)throw std::runtime_error("Structural192 needs a fresh chip");
  structural192::write(chip->getBlock(),filename);
}

int structural_load_reach196(odb::dbITerm* pin,int depth) {return reach196::coverage(pin,depth);}
void write_structural_reach196(const char* filename) {reach196::write(filename);}

void batch_snapshot_begin205(const char* filename) {
  auto* chip=getGlobalRouter()->db()->getChip();
  if(!chip)throw std::runtime_error("Snapshot205 needs a fresh chip");
  snapshot205::begin(chip->getBlock(),filename);
}
bool batch_snapshot_original205(const char* name) {return snapshot205::state().placements.count(name)!=0;}
int batch_snapshot_instances205() {return snapshot205::state().placements.size();}
int batch_snapshot_nets205() {return snapshot205::state().net_count;}
int batch_snapshot_unchanged205() {return snapshot205::state().unchanged.size();}
int batch_snapshot_hbts205() {return snapshot205::state().hbt_count;}
void batch_snapshot_verify205() {snapshot205::state().verify(getGlobalRouter()->db()->getChip()->getBlock());}
void batch_snapshot_write205(const char* filename) {snapshot205::write(filename);}

void write_endpoint_closure214(const char* inventory,const char* filename) {
  auto* chip=getGlobalRouter()->db()->getChip();
  if(!chip)throw std::runtime_error("Closure214 needs original loaded chip");
  auto* network=ord::OpenRoad::openRoad()->getDbNetwork();
  closure214::LibertyBoundary boundary(chip->getBlock(),network);
  closure214::write(chip->getBlock(),boundary,inventory,filename);
  const std::string model=std::string(filename)+".model.tsv";
  boundary.write(model.c_str());
}

void write_atomic_census225(const char* inventory,const char* output,int limit) {
  auto* road=ord::OpenRoad::openRoad();auto* chip=getGlobalRouter()->db()->getChip();
  if(!chip)throw std::runtime_error("Census225 needs loaded original chip");
  census225::write(chip->getBlock(),road->getDbNetwork(),road->getSta(),inventory,output,limit);
}

float read_tree_alpha254(odb::dbNet* net) {
 return ord::OpenRoad::openRoad()->getSteinerTreeBuilder()->getAlpha(net);
}
void setup_tree_capture254(odb::dbNet* net,const char* file) {
 getGlobalRouter()->setDebugNet(net);
 getGlobalRouter()->setSttInputFilename(file);
}

const char* tree_policy257() { return small257::name(small257::mode()); }
void write_tree_policy257(const char* file) {
 std::ofstream out(file);if(!out)throw std::runtime_error("Tree policy output");
 auto* builder=ord::OpenRoad::openRoad()->getSteinerTreeBuilder();
 std::size_t routed=0,changed=0;int maximum=0;std::size_t invalid=0;
 for(const auto& item:getGlobalRouter()->getRoutes()) {
  auto* net=item.first;if(item.second.empty())continue;++routed;
  const int f=int(net->getTermCount())-1;
  if(builder->getAlpha(net)==0.0f) {
   ++changed;maximum=std::max(maximum,f);
   invalid+=net->getSigType()!=odb::dbSigType::SIGNAL || net->isSpecial() || f<1 || f>small257::limit(small257::mode());
  }
 }
 out<<"profile\trouted_nets\tflute_nets\tmaximum_flute_fanout\tinvalid_changed_nets\n";
 out<<tree_policy257()<<'\t'<<routed<<'\t'<<changed<<'\t'<<maximum<<'\t'<<invalid<<'\n';
 if(!out||invalid)throw std::runtime_error("Invalid tree policy scope");
}

bool export_branch258(const char* net,const char* prefix) {return branch258::exportState(getGlobalRouter(),net,prefix);}
void query_branch258(const char* net,const char* input,const char* output) {branch258::query(getGlobalRouter(),net,input,output);}
bool apply_branch258(const char* net,const char* input,const char* output,bool commit) {return branch258::apply(getGlobalRouter(),net,input,output,commit);}

void apply_cone261(const char* mode,const char* file) {
 auto* road=ord::OpenRoad::openRoad();auto* block=getGlobalRouter()->db()->getChip()->getBlock();
 cone261::protect(block,road->getDbNetwork(),road->getSteinerTreeBuilder(),mode,file);
}

bool write_die_net_lists220(const char* directory) {
  auto* chip=getGlobalRouter()->db()->getChip();
  if(!chip)throw std::runtime_error("Partition needs loaded chip");
  return partition220::write(chip->getBlock(),directory);
}

bool async_policy272(const char* output) {
 auto* road=ord::OpenRoad::openRoad();auto* chip=getGlobalRouter()->db()->getChip();
 if(!chip)throw std::runtime_error("Async272 needs original chip");
 return async272::inspect(chip->getBlock(),road->getDbNetwork(),road->getSta(),output);
}

bool
have_routes()
{
  return getGlobalRouter()->haveRoutes();
}

bool
have_detailed_routes()
{
  return getGlobalRouter()->haveDetailedRoutes();
}

void
set_capacity_adjustment(float adjustment)
{
  getGlobalRouter()->setAdjustment(adjustment);
}

void
add_layer_adjustment(int layer, float reductionPercentage)
{
  getGlobalRouter()->addLayerAdjustment(layer, reductionPercentage);
}

void
add_region_adjustment(int minX,
                           int minY,
                           int maxX,
                           int maxY,
                           int layer,
                           float reductionPercentage)
{
  getGlobalRouter()->addRegionAdjustment(
      minX, minY, maxX, maxY, layer, reductionPercentage);
}

void
set_verbose(bool v)
{
  getGlobalRouter()->setVerbose(v);
}

void
set_congestion_iterations(int iterations)
{
  getGlobalRouter()->setCongestionIterations(iterations);
}

void
set_congestion_report_iter_step(int congestion_report_iter_step)
{
  getGlobalRouter()->setCongestionReportIterStep(congestion_report_iter_step);
}

void set_congestion_report_file (const char * file_name)
{
  getGlobalRouter()->setCongestionReportFile(file_name);
}

void
set_grid_origin(int x, int y)
{
  getGlobalRouter()->setGridOrigin(x, y);
}

void
set_allow_congestion(bool allowCongestion)
{
  getGlobalRouter()->setAllowCongestion(allowCongestion);
}

void
set_resistance_aware(bool resistance_aware)
{
  getGlobalRouter()->setResistanceAware(resistance_aware);
}

void
set_critical_nets_percentage(float criticalNetsPercentage)
{
  getGlobalRouter()->setCriticalNetsPercentage(criticalNetsPercentage);
}

void
set_macro_extension(int macroExtension)
{
  getGlobalRouter()->setMacroExtension(macroExtension);
}

void
set_seed(int seed)
{
  getGlobalRouter()->setSeed(seed);
}

void
set_capacities_perturbation_percentage(float percentage)
{
  getGlobalRouter()->setCapacitiesPerturbationPercentage(percentage);
}

void
set_perturbation_amount(int perturbation)
{
  getGlobalRouter()->setPerturbationAmount(perturbation);
}

void
set_use_cugr(bool use_cugr)
{
  getGlobalRouter()->setUseCUGR(use_cugr);
}

void
set_skip_large_fanout(int skip_large_fanout)
{
  getGlobalRouter()->setSkipLargeFanoutNets(skip_large_fanout);
}

void
set_infinite_cap(bool infinite_capacity)
{
  getGlobalRouter()->setInfiniteCapacity(infinite_capacity);
}
// NOTE: Debug-only. Not part of the public incremental API.
void
update_cugr_net(odb::dbNet* net)
{
  getGlobalRouter()->updateCUGRNet(net);
}

void start_incremental()
{
  getGlobalRouter()->startIncremental();
}

void end_incremental()
{
  // Save guides by default when ending incremental routing from Tcl interface.
  getGlobalRouter()->endIncremental(true);
}

void
global_route()
{
  getGlobalRouter()->globalRoute(true);
}

std::vector<int>
route_layer_lengths(odb::dbNet* db_net)
{
  return getGlobalRouter()->routeLayerLengths(db_net);
}

int
repair_antennas(odb::dbMTerm* diode_mterm, int iterations, float ratio_margin, bool jumper_only, bool diode_only)
{
  const int num_threads = ord::OpenRoad::openRoad()->getThreadCount();
  return getGlobalRouter()->repairAntennas(diode_mterm, iterations, ratio_margin, jumper_only, diode_only, num_threads);
}

void
add_net_to_route(odb::dbNet* net)
{
  getGlobalRouter()->addNetToRoute(net);
}

void
set_net_routing_layers(odb::dbNet* net, int min_layer, int max_layer)
{
  getGlobalRouter()->setNetRoutingLayerRange(net, min_layer, max_layer);
}

void
clear_net_routing_layers()
{
  getGlobalRouter()->clearNetRoutingLayerRanges();
}

void
highlight_net_route(odb::dbNet *net, bool show_pin_locations)
{
  if (!gui::Gui::enabled()) {
    return;
  }

  GlobalRouter* router = getGlobalRouter();
  if (router->getRenderer() == nullptr) {
    router->setRenderer(std::make_unique<GrouteRenderer>(router, router->db()->getTech()));
  }

  router->getRenderer()->highlightRoute(net, show_pin_locations);
}

void
read_guides(const char* fileName)
{
  getGlobalRouter()->readGuides(fileName);
}

void set_global_route_debug_cmd(const odb::dbNet *net,
                                bool steinerTree,
                                bool rectilinearSTree,
                                bool tree2D,
                                bool tree3D)
{
  if (!gui::Gui::enabled()) {
    return;
  }

  GlobalRouter* global_router = getGlobalRouter();
  if (global_router->getDebugFastRoute() == nullptr) {
    global_router->initDebugFastRoute(std::make_unique<FastRouteRenderer>(
      global_router->db()->getTech()));
  }
  getGlobalRouter()->setDebugNet(net);
  getGlobalRouter()->setDebugSteinerTree(steinerTree);
  getGlobalRouter()->setDebugRectilinearSTree(rectilinearSTree);
  getGlobalRouter()->setDebugTree2D(tree2D);
  getGlobalRouter()->setDebugTree3D(tree3D);
}

void set_global_route_debug_stt_input_filename(const char* file_name)
{
  getGlobalRouter()->setSttInputFilename(file_name);
}

void create_wl_report_file(const char* file_name, bool verbose)
{
  getGlobalRouter()->createWLReportFile(file_name, verbose);
}

void report_net_wire_length(odb::dbNet* net,
                            bool global_route,
                            bool detailed_route,
                            bool verbose,
                            const char* file_name)
{
  getGlobalRouter()->reportNetWireLength(
      net, global_route, detailed_route, verbose, file_name);
}

void
clear_route_guides()
{
  if (auto* renderer = getGlobalRouter()->getRenderer()) {
    renderer->clearRoute();
  }
}

void
report_layer_wire_lengths(bool global_route, bool detailed_route)
{
  getGlobalRouter()->reportLayerWireLengths(global_route, detailed_route);
}

void write_segments(const char* file_name)
{
  getGlobalRouter()->writeSegments(file_name);
}

void read_segments(const char* file_name)
{
  getGlobalRouter()->readSegments(file_name);
}

void write_pin_locations(const char* file_name)
{
  getGlobalRouter()->writePinLocations(file_name);
}

odb::dbObject* iterm_to_object(odb::dbITerm* iterm)
{
  return (odb::dbObject*) iterm;
}

odb::dbObject* bterm_to_object(odb::dbBTerm* bterm)
{
  return (odb::dbObject*) bterm;
}

float estimate_path_resistance(odb::dbObject* pin1,
                                 odb::dbObject* pin2,
                                 bool verbose = false)
{
  return getGlobalRouter()->estimatePathResistance(pin1, pin2, verbose);
}

float estimate_path_resistance(odb::dbObject* pin1,
				 odb::dbObject* pin2,
				 odb::dbTechLayer* layer1,
				 odb::dbTechLayer* layer2,
				 bool verbose = false)
{
  return getGlobalRouter()->estimatePathResistance(
    pin1, pin2, layer1, layer2, verbose);
}

} // namespace

%} // inline
