// Reuse the loaded OpenDB, but use a fresh independent global-router context
// for the existing guide importer. No routing policy or design edits here.
#include <tcl.h>
#include <exception>
#include "ord/OpenRoad.hh"
#include "grt/GlobalRouter.h"

struct SavedLimits {
  odb::dbBlock* block = nullptr;
  int min_signal = 0, max_signal = 0, min_clock = 0, max_clock = 0;
};
static SavedLimits saved;
static std::vector<std::pair<odb::dbNet*, odb::dbSigType>> saved_types;

static void restoreTypes()
{
  for (const auto& entry : saved_types) {
    if (entry.first->getSigType() != entry.second) entry.first->setSigType(entry.second);
  }
}

static int restoreMetadata(ClientData, Tcl_Interp* interp, int objc,
                            Tcl_Obj* const objv[])
{
  if (objc != 1) {Tcl_WrongNumArgs(interp, 1, objv, ""); return TCL_ERROR;}
  if (!saved.block) {
    Tcl_SetObjResult(interp,Tcl_NewStringObj("Original metadata not captured",-1));
    return TCL_ERROR;
  }
  restoreTypes();
  return TCL_OK;
}

static int captureLimits(ClientData, Tcl_Interp* interp, int objc,
                         Tcl_Obj* const objv[])
{
  if (objc != 1) {Tcl_WrongNumArgs(interp, 1, objv, ""); return TCL_ERROR;}
  auto* app = ord::OpenRoad::openRoad();
  if (!app || !app->getDb() || !app->getDb()->getChip() || saved.block) {
    Tcl_SetObjResult(interp, Tcl_NewStringObj("Missing/repeated original limits", -1));
    return TCL_ERROR;
  }
  saved.block = app->getDb()->getChip()->getBlock();
  saved.min_signal = saved.block->getMinRoutingLayer();
  saved.max_signal = saved.block->getMaxRoutingLayer();
  saved.min_clock = saved.block->getMinLayerForClock();
  saved.max_clock = saved.block->getMaxLayerForClock();
  for (auto* net : saved.block->getNets()) saved_types.emplace_back(net,net->getSigType());
  return TCL_OK;
}

static int importGuides(ClientData, Tcl_Interp* interp, int objc,
                        Tcl_Obj* const objv[])
{
  if (objc != 2) {
    Tcl_WrongNumArgs(interp, 1, objv, "guide_file");
    return TCL_ERROR;
  }
  try {
    auto* app = ord::OpenRoad::openRoad();
    if (!app || !app->getDb() || !app->getDb()->getChip()) {
      Tcl_SetObjResult(interp, Tcl_NewStringObj("Missing current database", -1));
      return TCL_ERROR;
    }
    auto* block = app->getDb()->getChip()->getBlock();
    if (saved.block != block) {
      Tcl_SetObjResult(interp, Tcl_NewStringObj("Missing original block limits", -1));
      return TCL_ERROR;
    }
    restoreTypes();
    block->setMinRoutingLayer(saved.min_signal);
    block->setMaxRoutingLayer(saved.max_signal);
    block->setMinLayerForClock(saved.min_clock);
    block->setMaxLayerForClock(saved.max_clock);
    grt::GlobalRouter importer(app->getLogger(), app->getCallBackHandler(),
                              app->getSteinerTreeBuilder(), app->getDb(),
                              app->getSta(), app->getAntennaChecker(),
                              app->getOpendp());
    importer.readGuides(Tcl_GetString(objv[1]));
    Tcl_SetObjResult(interp, Tcl_NewStringObj("fresh_context_import_complete", -1));
    return TCL_OK;
  } catch (const std::exception& e) {
    Tcl_SetObjResult(interp, Tcl_NewStringObj(e.what(), -1));
    return TCL_ERROR;
  }
}

extern "C" int Runtime631_Init(Tcl_Interp* interp)
{
  if (!Tcl_InitStubs(interp, "8.6", 0)) return TCL_ERROR;
  Tcl_CreateObjCommand(interp,"runtime631_restore_metadata",restoreMetadata,nullptr,nullptr);
  Tcl_CreateObjCommand(interp, "runtime631_capture", captureLimits, nullptr, nullptr);
  Tcl_CreateObjCommand(interp, "runtime631_import", importGuides, nullptr, nullptr);
  return TCL_OK;
}
