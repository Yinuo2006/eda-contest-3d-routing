// Batch the unchanged per-net OpenROAD operations, preserving both loop orders.
#include <tcl.h>
#include <exception>
#include <vector>
#include "ord/OpenRoad.hh"
#include "grt/GlobalRouter.h"

static int prepareDie(ClientData, Tcl_Interp* interp, int objc,
                       Tcl_Obj* const objv[])
{
  if (objc != 4) {
    Tcl_WrongNumArgs(interp,1,objv,"net_names min_layer max_layer");
    return TCL_ERROR;
  }
  try {
    auto* app=ord::OpenRoad::openRoad();
    if (!app || !app->getDb() || !app->getDb()->getChip()) {
      Tcl_SetObjResult(interp,Tcl_NewStringObj("Current design missing",-1));return TCL_ERROR;
    }
    auto* db=app->getDb();auto* block=db->getChip()->getBlock();
    auto* router=app->getGlobalRouter();
    auto* min_layer=db->getTech()->findLayer(Tcl_GetString(objv[2]));
    auto* max_layer=db->getTech()->findLayer(Tcl_GetString(objv[3]));
    if (!min_layer || !max_layer || min_layer->getRoutingLevel()<1 ||
        max_layer->getRoutingLevel()<min_layer->getRoutingLevel()) {
      Tcl_SetObjResult(interp,Tcl_NewStringObj("Invalid die layer range",-1));return TCL_ERROR;
    }
    int count=0;Tcl_Obj** objects=nullptr;
    if (Tcl_ListObjGetElements(interp,objv[1],&count,&objects)!=TCL_OK)return TCL_ERROR;
    std::vector<odb::dbNet*> nets;nets.reserve(count);
    for (int i=0;i<count;++i) {
      if (auto* net=block->findNet(Tcl_GetString(objects[i])))nets.push_back(net);
    }
    // Same semantics as apply_layer_ranges, followed by add_nets_to_route.
    for (auto* net:nets)router->setNetRoutingLayerRange(net,min_layer->getRoutingLevel(),max_layer->getRoutingLevel());
    for (auto* net:nets)router->addNetToRoute(net);
    Tcl_SetObjResult(interp,Tcl_NewWideIntObj(static_cast<Tcl_WideInt>(nets.size())));
    return TCL_OK;
  } catch (const std::exception& e) {
    Tcl_SetObjResult(interp,Tcl_NewStringObj(e.what(),-1));return TCL_ERROR;
  }
}

extern "C" int Runtime636_Init(Tcl_Interp* interp)
{
  if (!Tcl_InitStubs(interp,"8.6",0))return TCL_ERROR;
  Tcl_CreateObjCommand(interp,"runtime636_prepare_die",prepareDie,nullptr,nullptr);
  return TCL_OK;
}
