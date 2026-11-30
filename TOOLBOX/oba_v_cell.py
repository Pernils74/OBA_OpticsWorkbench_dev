# oba_v_cell.py


import FreeCAD as App
import FreeCADGui as Gui

import math

from PySide import QtWidgets

from .oba_toolbox_base import (
    OBAToolboxDialogBase,
    OBAToolboxViewProviderBase,
    install_properties,
    make_optical_type,
    restore_view_provider,
    set_quantity_if_changed,
    set_property_if_changed,
    set_float_if_changed,
)

from .oba_comp_mirror import OBA_CreateCompMirror
from .oba_ellipsoid import OBA_CreateEllipsoid

from OPTIMIZER.optimize_worker import is_optimization_running
from OPTIMIZER.optuna_plotting import OptunaPlotWindow
from .xgboost_parameter_optimizer_dialog import XGBoostParameterOptimizerDialog

# ======================================================================
# P R O P E R T I E S
# ======================================================================

V_CELL_GROUPS = {
    "Comp Mirror": {"visible_when_not": "UseSimpleEndMirror"},
    "Simple Mirror": {"visible_when": "UseSimpleEndMirror"},
}


V_CELL_PROPERTIES = [
    # ==============================================================
    # CHILD OBJECTS
    # ==============================================================
    {"name": "CompMirror", "type": "App::PropertyLink", "group": "Child objects", "visible": False, "doc": "Comp Mirror belonging to this V Cell"},
    {"name": "Emitter", "type": "App::PropertyLink", "group": "Child objects", "visible": False, "doc": "Emitter ellipsoid belonging to this V Cell"},
    {"name": "Detector", "type": "App::PropertyLink", "group": "Child objects", "visible": False, "doc": "Detector ellipsoid belonging to this V Cell"},
    # Flagga för simpel mirror
    {"name": "UseSimpleEndMirror", "type": "App::PropertyBool", "group": "SimpleEndMirror", "default": True, "doc": "Switch between elipsoid och simple draftet end mirror"},
    # ==============================================================
    # SIMPLE MIRROR
    # ==============================================================
    {"name": "SimpleMirrorRadius", "label": "Inner R", "type": "App::PropertyLength", "group": "Simple Mirror", "parent_group": "End Mirror", "default": 21.0, "unit": "mm", "optuna_locked": True},
    {"name": "SimpleMirrorDraftAngle", "label": "Draft Angle", "type": "App::PropertyAngle", "group": "Simple Mirror", "parent_group": "End Mirror", "default": 2.0, "optuna_locked": True},
    {"name": "SimpleMirrorThickness", "label": "Thickness", "type": "App::PropertyLength", "group": "Simple Mirror", "parent_group": "End Mirror", "default": 0.5, "unit": "mm", "optuna_locked": True},
    {"name": "SimpleMirrorHeight", "label": "Length", "type": "App::PropertyLength", "group": "Simple Mirror", "parent_group": "End Mirror", "default": 10.0, "unit": "mm", "optuna_locked": True},
    {"name": "SimpleMirrorAngle", "label": "--Opening Angle", "type": "App::PropertyAngle", "group": "Simple Mirror", "parent_group": "End Mirror", "default": 100.0, "optuna_locked": True},
    # {"name": "SimpleMirrorX", "label": "X", "type": "App::PropertyFloat", "group": "Simple Mirror", "parent_group": "End Mirror", "default": 0.0, "unit": "mm"},
    # {"name": "SimpleMirrorY", "label": "Y", "type": "App::PropertyFloat", "group": "Simple Mirror", "parent_group": "End Mirror", "default": 0.0, "unit": "mm"},
    # {"name": "SimpleMirrorZ", "label": "Z", "type": "App::PropertyFloat", "group": "Simple Mirror", "parent_group": "End Mirror", "default": 0.0, "unit": "mm"},
    {"name": "SimpleMirrorCenterAngle", "label": "Center Angle", "type": "App::PropertyAngle", "group": "Simple Mirror", "parent_group": "End Mirror", "default": 270.0, "optuna_locked": True},
    # ==============================================================
    # COMP MIRROR
    # ==============================================================
    {"name": "CompMirrorWidth", "label": "Width", "type": "App::PropertyLength", "group": "Comp Mirror", "parent_group": "End Mirror", "default": 30.0, "unit": "mm", "min": 0, "max": 1000, "optuna_locked": True, "step": 1, "visible_when_not": "UseSimpleEndMirror"},
    {"name": "CompMirrorHeight", "label": "Height", "type": "App::PropertyLength", "group": "Comp Mirror", "parent_group": "End Mirror", "default": 9.5, "unit": "mm", "min": 0, "max": 1000, "optuna_locked": True, "visible_when_not": "UseSimpleEndMirror"},
    {"name": "CompMirrorA", "label": "A_", "type": "App::PropertyLength", "group": "Comp Mirror", "parent_group": "End Mirror", "default": 20.0, "unit": "mm", "min": 0, "max": 1000, "optuna_locked": False, "step": 0.5, "visible_when_not": "UseSimpleEndMirror"},
    {"name": "CompMirrorB", "label": "B_", "type": "App::PropertyLength", "group": "Comp Mirror", "parent_group": "End Mirror", "default": 19.0, "unit": "mm", "min": 0, "max": 1000, "optuna_locked": False, "step": 0.5, "visible_when_not": "UseSimpleEndMirror"},
    {"name": "CompMirrorRadius3Offset", "label": "Radius3 Offset", "type": "App::PropertyFloat", "group": "Comp Mirror", "parent_group": "End Mirror", "default": 0.0, "unit": "mm", "min": -1000, "max": 1000, "optuna_locked": False, "visible_when_not": "UseSimpleEndMirror"},
    # ==============================================================
    {"name": "CompMirrorRotZ", "label": "RotZ", "type": "App::PropertyAngle", "group": "Comp Mirror", "parent_group": "End Mirror", "default": 180, "unit": "mm", "min": -360, "max": 360, "optuna_locked": False, "visible_when_not": "UseSimpleEndMirror"},
    # {"name": "CompMirrorY", "label": "Y", "type": "App::PropertyDistance", "group": "Comp Mirror", "parent_group": "End Mirror","default": 0.0, "unit": "mm", "min": -1000, "max": 1000, "optuna_locked": False},
    # {"name": "CompMirrorZ", "label": "Z", "type": "App::PropertyDistance", "group": "Comp Mirror", "parent_group": "End Mirror","default": 0.0, "unit": "mm", "min": -1000, "max": 1000, "optuna_locked": False},
    # ==============================================================
    # EMITTER
    # ==============================================================
    {"name": "EmitterAPlaneWidth", "label": "A-Plane Width", "type": "App::PropertyLength", "group": "Emitter", "parent_group": "Input_Output", "default": 0.5, "unit": "mm", "min": 0, "max": 1000, "optuna_locked": True, "step": 0.1},
    {"name": "EmitterAPlaneHeight", "label": "A-Plane Height", "type": "App::PropertyLength", "group": "Emitter", "parent_group": "Input_Output", "default": 0.3, "unit": "mm", "min": 0, "max": 1000, "optuna_locked": True, "step": 0.1},
    # {"name": "EmitterAPlaneZoffset", "label": "A-Plane offset in Z", "type": "App::PropertyFloat", "group": "Emitter", "parent_group": "Input_Output", "default": 0.0, "unit": "mm", "min": -5, "max": 10, "optuna_locked": False, "step": 0.1},
    # {"name": "EmitterAPlaneYoffset", "label": "A-Plane offset in y", "type": "App::PropertyFloat", "group": "Emitter", "parent_group": "Input_Output", "default": 0.0, "unit": "mm", "min": -5, "max": 10, "optuna_locked": False, "step": 0.1},
    {"name": "EmitterNormalOffset", "label": "Normal Offset", "type": "App::PropertyLength", "group": "Emitter", "parent_group": "Input_Output", "default": 0.0, "unit": "mm", "min": 0, "max": 20, "optuna_locked": False, "step": 0.1},
    # Filter
    {"name": "EmitterFilterPlaneSize", "label": "--Filter Size", "type": "App::PropertyLength", "group": "Emitter", "parent_group": "Input_Output", "default": 0.0, "unit": "mm", "min": 0, "max": 1000, "optuna_locked": False},
    {"name": "EmitterFilterPlaneOffset", "label": "Filter Offset", "type": "App::PropertyFloat", "group": "Emitter", "parent_group": "Input_Output", "default": 0.5, "unit": "mm", "min": -20, "max": 20, "step": 0.1, "optuna_locked": False},
    # ---
    {"name": "EmitterA", "label": "--A_", "type": "App::PropertyLength", "group": "Emitter", "parent_group": "Input_Output", "default": 12.5, "unit": "mm", "min": 0, "max": 1000, "optuna_locked": False},
    {"name": "EmitterB", "label": "B_", "type": "App::PropertyLength", "group": "Emitter", "parent_group": "Input_Output", "default": 7.2, "unit": "mm", "min": 0, "max": 1000, "optuna_locked": False},
    {"name": "EmitterRadius3Offset", "label": "Radius3 Offset", "type": "App::PropertyFloat", "group": "Emitter", "parent_group": "Input_Output", "default": 0.0, "unit": "mm", "min": 0, "max": 1000, "optuna_locked": True},
    {"name": "EmitterWidthFactor", "label": "WidthFactor", "type": "App::PropertyFloat", "group": "Emitter", "parent_group": "Input_Output", "default": 1.2, "unit": "", "min": 0.5, "max": 2, "step": 0.1, "optuna_locked": False},
    {"name": "EmitterOffsetX", "label": "--Dome center offset X", "type": "App::PropertyFloat", "group": "Emitter", "parent_group": "Input_Output", "default": 0.0, "unit": "", "min": -10, "max": 10, "optuna_locked": False, "step": 0.1},
    {"name": "EmitterOffsetY", "label": "Dome center offset Y", "type": "App::PropertyFloat", "group": "Emitter", "parent_group": "Input_Output", "default": 0.0, "unit": "", "min": -10, "max": 10, "optuna_locked": False, "step": 0.1},
    {"name": "EmitterOffsetZ", "label": "Dome center offset Z", "type": "App::PropertyFloat", "group": "Emitter", "parent_group": "Input_Output", "default": 0.0, "unit": "", "min": -10, "max": 10, "optuna_locked": False, "step": 0.1},
    # aim
    {"name": "EmitterAimX", "label": "--AimX", "type": "App::PropertyFloat", "group": "Emitter", "parent_group": "Input_Output", "default": 0.0, "unit": "mm", "min": -1000, "max": 1000, "optuna_locked": True},
    {"name": "EmitterAimY", "label": "AimY", "type": "App::PropertyFloat", "group": "Emitter", "parent_group": "Input_Output", "default": 0.0, "unit": "mm", "min": -1000, "max": 1000, "optuna_locked": True},
    {"name": "EmitterAimZ", "label": "AimZ", "type": "App::PropertyFloat", "group": "Emitter", "parent_group": "Input_Output", "default": 2.5, "unit": "mm", "min": -1000, "max": 1000, "optuna_locked": True},
    #
    {"name": "EmitterPosX", "label": "--PosX", "type": "App::PropertyFloat", "group": "Emitter", "parent_group": "Input_Output", "default": 6.1, "unit": "mm", "min": -1000, "max": 1000, "optuna_locked": False},
    {"name": "EmitterPosY", "label": "PosY", "type": "App::PropertyFloat", "group": "Emitter", "parent_group": "Input_Output", "default": 20, "unit": "mm", "min": -1000, "max": 1000, "optuna_locked": True},
    #
    # ==============================================================
    # DETECTOR
    # ==============================================================
    {"name": "DetectorAPlaneWidth", "label": "A-Plane Width", "type": "App::PropertyLength", "group": "Detector", "parent_group": "Input_Output", "default": 0.8, "unit": "mm", "min": 0, "max": 1000, "optuna_locked": True, "step": 0.1},
    {"name": "DetectorAPlaneHeight", "label": "A-Plane Height", "type": "App::PropertyLength", "group": "Detector", "parent_group": "Input_Output", "default": 0.8, "unit": "mm", "min": 0, "max": 1000, "optuna_locked": True, "step": 0.1},
    # {"name": "DetectorAPlaneZoffset", "label": "A-Plane offset in Z", "type": "App::PropertyFloat", "group": "Detector", "parent_group": "Input_Output", "default": 0.0, "unit": "mm", "min": -5, "max": 10, "optuna_locked": False, "step": 0.1},
    # {"name": "DetectorAPlaneYoffset", "label": "A-Plane offset in y", "type": "App::PropertyFloat", "group": "Detector", "parent_group": "Input_Output", "default": 0.0, "unit": "mm", "min": -5, "max": 10, "optuna_locked": False, "step": 0.1},
    {"name": "DetectorNormalOffset", "label": "Normal Offset", "type": "App::PropertyLength", "group": "Detector", "parent_group": "Input_Output", "default": 0.1, "unit": "mm", "min": 0, "max": 20, "optuna_locked": False, "step": 0.1},
    # Filter
    {"name": "DetectorFilterPlaneSize", "label": "--Filter Size", "type": "App::PropertyLength", "group": "Detector", "parent_group": "Input_Output", "default": 2.0, "unit": "mm", "min": 0, "max": 1000, "optuna_locked": False},
    {"name": "DetectorFilterPlaneOffset", "label": "Filter Offset", "type": "App::PropertyFloat", "group": "Detector", "parent_group": "Input_Output", "default": 0.5, "unit": "mm", "min": -20, "max": 20, "step": 0.1, "optuna_locked": False},
    # ....
    {"name": "DetectorA", "label": "--A_", "type": "App::PropertyLength", "group": "Detector", "parent_group": "Input_Output", "default": 12.0, "unit": "mm", "min": 0, "max": 1000, "optuna_locked": True},
    {"name": "DetectorB", "label": "B_", "type": "App::PropertyLength", "group": "Detector", "parent_group": "Input_Output", "default": 7.3, "unit": "mm", "min": 0, "max": 1000, "optuna_locked": True},
    {"name": "DetectorRadius3Offset", "label": "Radius3 Offset", "type": "App::PropertyFloat", "group": "Detector", "parent_group": "Input_Output", "default": 0.0, "unit": "mm", "min": 0, "max": 1000, "optuna_locked": True},
    {"name": "DetectorWidthFactor", "label": "WidthFactor", "type": "App::PropertyFloat", "group": "Detector", "parent_group": "Input_Output", "default": 1.2, "unit": "", "min": 0.5, "max": 2, "step": 0.1, "optuna_locked": False},
    {"name": "DetectorOffsetX", "label": "--Dome center offset X", "type": "App::PropertyFloat", "group": "Detector", "parent_group": "Input_Output", "default": 0.0, "unit": "", "min": -10, "max": 10, "optuna_locked": True, "step": 0.1},
    {"name": "DetectorOffsetY", "label": "Dome center offset Y", "type": "App::PropertyFloat", "group": "Detector", "parent_group": "Input_Output", "default": 0.0, "unit": "", "min": -10, "max": 10, "optuna_locked": False, "step": 0.1},
    {"name": "DetectorOffsetZ", "label": "Dome center offset Z", "type": "App::PropertyFloat", "group": "Detector", "parent_group": "Input_Output", "default": 0.0, "unit": "", "min": -10, "max": 10, "optuna_locked": True, "step": 0.1},
    # aim
    {"name": "DetectorAimX", "label": "--AimX", "type": "App::PropertyFloat", "group": "Detector", "parent_group": "Input_Output", "default": 0.0, "unit": "mm", "min": -1000, "max": 1000, "optuna_locked": True},
    {"name": "DetectorAimY", "label": "AimY", "type": "App::PropertyFloat", "group": "Detector", "parent_group": "Input_Output", "default": 0.0, "unit": "mm", "min": -1000, "max": 1000, "optuna_locked": True},
    {"name": "DetectorAimZ", "label": "AimZ", "type": "App::PropertyFloat", "group": "Detector", "parent_group": "Input_Output", "default": 2.3, "unit": "mm", "min": -1000, "max": 1000, "optuna_locked": True},
    #
    {"name": "DetectorPosX", "label": "--PosX", "type": "App::PropertyFloat", "group": "Detector", "parent_group": "Input_Output", "default": -6.1, "unit": "mm", "min": -1000, "max": 1000, "optuna_locked": False},
    {"name": "DetectorPosY", "label": "PosY", "type": "App::PropertyFloat", "group": "Detector", "parent_group": "Input_Output", "default": 20, "unit": "mm", "min": -1000, "max": 1000, "optuna_locked": False},
    # ** OBS "App::PropertyDistance"  kan hantera negativa tal , "App::PropertyLength" kan inte göra det. Använder istället App::PropertyFloat
]

# ======================================================================
# H E L P E R S
# ======================================================================


def _obj_exists(obj):
    """
    Return True if the FreeCAD object still exists in its document.
    """
    if obj is None:
        return False
    try:
        return obj.Document is not None and obj.Document.getObject(obj.Name) is obj
    except Exception:
        return False


def _set_link_if_changed(obj, prop, target):
    if getattr(obj, prop) is target:
        return False

    setattr(obj, prop, target)
    return True


# ======================================================================
# W H I T E   C E L L   P R O X Y
# ======================================================================


class OBAVCell:

    def _init_runtime_state(self):
        self._dirty = False  # används för att rebuilda via optuna

        self._initializing = True
        self._rebuilding = False

        self._simpleOuterCone = None
        self._simpleInnerCone = None
        self._simpleMirror = None

        self._compMirror = None
        self._emitter = None
        self._detector = None

        self._dialog = None
        # self._dialog_is_open = False

        self._rebuild_count = 0

    def __init__(self, obj):
        self._init_runtime_state()

        obj.Proxy = self
        self.Object = obj

        install_properties(obj, V_CELL_PROPERTIES)

        obj.addProperty("App::PropertyLinkList", "Group", "Base", "Owned children")

        make_optical_type(obj, "VCell")

        self._initializing = False
        App.Console.PrintMessage(f"[OBA] V Cell proxy attached: {obj.Name}\n")

    # ==================================================================
    # C H I L D R E N
    # ==================================================================

    def _get_or_create(self, doc, name, objtype, label):
        obj = doc.getObject(name)

        if obj is None:
            obj = doc.addObject(objtype, name)
            obj.Label = label
        return obj

    def _set_suppress_onchange_flags(self, flag=True):
        for child in (self._compMirror, self._emitter, self._detector):
            proxy = getattr(child, "Proxy", None)
            if proxy is None:
                continue
            proxy._suppress_onchange = flag

    def _ensure_children(self, obj):
        doc = obj.Document

        # ----------------------------------------------------------
        # Restore existing children from persistent links
        # ----------------------------------------------------------

        self._compMirror = obj.CompMirror if _obj_exists(getattr(obj, "CompMirror", None)) else None
        self._emitter = obj.Emitter if _obj_exists(getattr(obj, "Emitter", None)) else None
        self._detector = obj.Detector if _obj_exists(getattr(obj, "Detector", None)) else None

        if self._simpleOuterCone is None:
            self._simpleOuterCone = self._get_or_create(doc, f"{obj.Name}_SimpleOuterCone", "Part::Cone", f"{obj.Label} Simple Outer Cone")
        if self._simpleInnerCone is None:
            self._simpleInnerCone = self._get_or_create(doc, f"{obj.Name}_SimpleInnerCone", "Part::Cone", f"{obj.Label} Simple Inner Cone")
        if self._simpleMirror is None:
            self._simpleMirror = self._get_or_create(doc, f"{obj.Name}_SimpleMirror", "Part::Cut", f"{obj.Label} Simple Mirror")

        self._simpleMirror.Base = self._simpleOuterCone
        self._simpleMirror.Tool = self._simpleInnerCone

        # ----------------------------------------------------------
        # Comp Mirror
        # ----------------------------------------------------------

        if self._compMirror is None:
            self._compMirror = OBA_CreateCompMirror(
                doc=doc,
                label=f"{obj.Label} Comp Mirror",
                width=float(obj.CompMirrorWidth),
                height=float(obj.CompMirrorHeight),
                a=(obj.CompMirrorA),
                b=(obj.CompMirrorB),
                radius3_offset=float(obj.CompMirrorRadius3Offset),
                x=0,
                y=0,
                z=0,
                rot_z=180,
                suppress_onchange=True,
                show_dialog=False,
            )

        # ----------------------------------------------------------
        # Emitter
        # ----------------------------------------------------------

        if self._emitter is None:
            self._emitter = OBA_CreateEllipsoid(
                doc=doc,
                label=f"{obj.Label} Emitter",
                aplanewidth=float(obj.EmitterAPlaneWidth),
                aplaneheight=float(obj.EmitterAPlaneHeight),
                # aplaneZoffset=float(obj.EmitterAPlaneZoffset),
                # aplaneYoffset=float(obj.EmitterAPlaneYoffset),
                a=float(obj.EmitterA),
                b=float(obj.EmitterB),
                radius3_offset=float(obj.EmitterRadius3Offset),
                # rot_x=float(obj.EmitterRotX),
                # rot_y=0,  # float(obj.EmitterRotY),
                # rot_z=float(obj.EmitterRotZ),
                use_aim_point=True,
                aim_x=float(obj.EmitterAimX),
                aim_y=-float(obj.EmitterAimY),
                aim_z=float(obj.EmitterAimZ),
                # x=float(obj.EmitterPosX),
                # y=float(obj.CompMirrorB),
                # z=-float(obj.CompMirrorHeight) / 2.0 + float(obj.EmitterNormalOffset),
                suppress_onchange=True,
                show_dialog=False,
            )

        # ----------------------------------------------------------
        # Detector
        # ----------------------------------------------------------

        if self._detector is None:
            self._detector = OBA_CreateEllipsoid(
                doc=doc,
                label=f"{obj.Label} Detector",
                aplanewidth=float(obj.DetectorAPlaneWidth),
                aplaneheight=float(obj.DetectorAPlaneHeight),
                # aplaneZoffset=float(obj.DetectorAPlaneZoffset),
                # aplaneYoffset=float(obj.DetectorAPlaneYoffset),
                a=(obj.DetectorA),
                b=(obj.DetectorB),
                radius3_offset=float(obj.DetectorRadius3Offset),
                # rot_x=float(obj.DetectorRotX),
                # rot_y=0,  # float(obj.DetectorRotY),
                # rot_z=float(obj.DetectorRotZ),
                use_aim_point=True,
                aim_x=float(obj.DetectorAimX),
                aim_y=-float(obj.DetectorAimY),
                # aim_y=0.0,
                aim_z=float(obj.DetectorAimZ),
                # x=float(obj.DetectorPosX),
                # y=float(obj.CompMirrorB),
                # z=-float(obj.CompMirrorHeight) / 2.0 + +float(obj.DetectorNormalOffset),
                suppress_onchange=True,
                show_dialog=False,
            )

        # ----------------------------------------------------------
        # Group ownership
        # ----------------------------------------------------------

        group = [self._compMirror, self._emitter, self._detector, self._simpleMirror]

        group = [child for child in group if child is not None]

        if list(obj.Group) != group:
            obj.Group = group

        # ----------------------------------------------------------
        # Persistent links
        # ----------------------------------------------------------

        # self._compMirror._suppress_onchange = False
        # self._emitter._suppress_onchange = False
        # self._detector._suppress_onchange = False

        self._set_suppress_onchange_flags(False)

        obj.CompMirror = self._compMirror
        obj.Emitter = self._emitter
        obj.Detector = self._detector

    # ==================================================================
    # U P D A T E   S I M P L E  M I R R O R
    # ==================================================================

    def _update_simple_mirror(self, obj):
        outer = self._simpleOuterCone
        inner = self._simpleInnerCone
        changed = False

        thickness = float(obj.SimpleMirrorThickness)
        inner_r1 = float(obj.SimpleMirrorRadius)
        h = float(obj.SimpleMirrorHeight)

        draft_angle = math.radians(-float(obj.SimpleMirrorDraftAngle))
        inner_r2 = inner_r1 + math.tan(draft_angle) * h

        changed |= set_quantity_if_changed(outer, "Radius1", inner_r1 + thickness, "mm")
        changed |= set_quantity_if_changed(outer, "Radius2", inner_r2 + thickness, "mm")

        changed |= set_quantity_if_changed(inner, "Radius1", inner_r1, "mm")
        changed |= set_quantity_if_changed(inner, "Radius2", inner_r2, "mm")

        changed |= set_quantity_if_changed(outer, "Height", h, "mm")

        changed |= set_quantity_if_changed(outer, "Angle", obj.SimpleMirrorAngle, "deg")
        changed |= set_quantity_if_changed(inner, "Angle", obj.SimpleMirrorAngle, "deg")

        changed |= set_quantity_if_changed(inner, "Height", h, "mm")

        opening_angle = float(obj.SimpleMirrorAngle)
        center_angle = float(obj.SimpleMirrorCenterAngle)

        sector_rotation = center_angle - opening_angle * 0.5

        placement = App.Placement(
            App.Vector(
                0,
                inner_r1,
                0,
            ),
            App.Rotation(
                App.Vector(0, 0, 1),
                sector_rotation,
            ),
        )

        if outer.Placement != placement:
            outer.Placement = placement
            changed = True

        if inner.Placement != placement:
            inner.Placement = placement
            changed = True

        return changed

    def _update_simple_mirror_old(self, obj):

        outer = self._simpleOuterCone
        inner = self._simpleInnerCone

        thickness = float(obj.SimpleMirrorThickness)
        inner_r1 = float(obj.SimpleMirrorRadius)
        h = float(obj.SimpleMirrorHeight)

        draft_angle = math.radians(float(obj.SimpleMirrorDraftAngle))
        inner_r2 = inner_r1 + math.tan(draft_angle) * h

        set_quantity_if_changed(outer, "Radius1", inner_r1 + thickness, "mm")
        set_quantity_if_changed(outer, "Radius2", inner_r2 + thickness, "mm")

        set_quantity_if_changed(inner, "Radius1", inner_r1, "mm")
        set_quantity_if_changed(inner, "Radius2", inner_r2, "mm")

        set_quantity_if_changed(outer, "Height", h, "mm")

        set_quantity_if_changed(outer, "Angle", obj.SimpleMirrorAngle, "deg")
        set_quantity_if_changed(inner, "Angle", obj.SimpleMirrorAngle, "deg")

        set_quantity_if_changed(inner, "Height", h, "mm")

        opening_angle = float(obj.SimpleMirrorAngle)
        center_angle = float(obj.SimpleMirrorCenterAngle)

        sector_rotation = center_angle - opening_angle * 0.5

        placement = App.Placement(
            App.Vector(
                0,
                inner_r1,
                0,
            ),
            App.Rotation(
                App.Vector(0, 0, 1),
                sector_rotation,
            ),
        )

        outer.Placement = placement
        inner.Placement = placement

    # ==================================================================
    # U P D A T E   C O M P   M I R R O R
    # ==================================================================

    def _update_comp_mirror(self, obj):

        mirror = self._compMirror

        proxy = getattr(mirror, "Proxy", None)
        changed = False
        try:
            if proxy is not None:
                proxy._initializing = True

            changed |= set_quantity_if_changed(mirror, "Width", obj.CompMirrorWidth, "mm")
            changed |= set_quantity_if_changed(mirror, "Height", obj.CompMirrorHeight, "mm")

            changed |= set_quantity_if_changed(mirror, "A_", obj.CompMirrorA, "mm")
            changed |= set_quantity_if_changed(mirror, "B_", obj.CompMirrorB, "mm")

            changed |= set_float_if_changed(mirror, "Radius3Offset", obj.CompMirrorRadius3Offset)

        finally:
            if proxy is not None:
                proxy._initializing = False
        try:
            if proxy is not None and changed:
                proxy._rebuild(mirror)
                pass
                # print(mirror.Name, mirror.State)

        except Exception as exc:
            App.Console.PrintError("[OBA] Failed to rebuild Comp Mirror " f"from V Cell: {exc}\n")

        return changed

    # ==================================================================
    # U P D A T E   E L L I P S O I D
    # ==================================================================

    def _update_ellipsoid(self, ellipsoid, prefix, obj):
        # if not self._obj_exists(ellipsoid):
        #     return
        proxy = getattr(ellipsoid, "Proxy", None)
        changed = False
        try:
            proxy._suppress_onchange = True
            # ----------------------------------------------------------
            # Geometry
            # ----------------------------------------------------------
            changed |= set_quantity_if_changed(ellipsoid, "APlaneWidth", getattr(obj, f"{prefix}APlaneWidth"), "mm")
            changed |= set_quantity_if_changed(ellipsoid, "APlaneHeight", getattr(obj, f"{prefix}APlaneHeight"), "mm")
            changed |= set_quantity_if_changed(ellipsoid, "FilterPlaneSize", getattr(obj, f"{prefix}FilterPlaneSize"), "mm")
            changed |= set_float_if_changed(ellipsoid, "FilterPlaneOffset", -getattr(obj, f"{prefix}FilterPlaneOffset"))
            # changed |= set_float_if_changed(ellipsoid, "APlaneZoffset", getattr(obj, f"{prefix}APlaneZoffset"))
            # changed |= set_float_if_changed(ellipsoid, "APlaneYoffset", getattr(obj, f"{prefix}APlaneYoffset"))
            changed |= set_float_if_changed(ellipsoid, "WidthFactor", getattr(obj, f"{prefix}WidthFactor"))
            changed |= set_quantity_if_changed(ellipsoid, "A_", getattr(obj, f"{prefix}A"), "mm")
            changed |= set_quantity_if_changed(ellipsoid, "B_", getattr(obj, f"{prefix}B"), "mm")
            changed |= set_float_if_changed(ellipsoid, "Radius3Offset", getattr(obj, f"{prefix}Radius3Offset"))

            changed |= set_float_if_changed(ellipsoid, "OffsetX", getattr(obj, f"{prefix}OffsetX"))
            changed |= set_float_if_changed(ellipsoid, "OffsetY", getattr(obj, f"{prefix}OffsetY"))
            changed |= set_float_if_changed(ellipsoid, "OffsetZ", getattr(obj, f"{prefix}OffsetZ"))

            # ----------------------------------------------------------
            # Aiming
            # ----------------------------------------------------------

            pos_x = float(getattr(obj, f"{prefix}PosX"))
            offset_y = float(getattr(obj, f"{prefix}OffsetY"))
            pos_y = float(getattr(obj, f"{prefix}PosY"))
            inner_r1 = float(obj.SimpleMirrorRadius)
            normal_offset = float(getattr(obj, f"{prefix}NormalOffset"))

            if not obj.UseSimpleEndMirror:
                focus1, focus2 = self._compMirror.Proxy.get_focus_points()
                focus = focus1 if prefix == "Emitter" else focus2

                y = focus.y + offset_y
                z = -float(obj.CompMirrorHeight) / 2 + normal_offset
                new_placement = App.Placement(
                    App.Vector(
                        pos_x,
                        y,
                        z,
                    ),
                    App.Rotation(),
                )
            else:
                new_placement = App.Placement(
                    App.Vector(
                        pos_x,
                        pos_y,
                        0,
                    ),
                    App.Rotation(),
                )

            if ellipsoid.Placement != new_placement:
                ellipsoid.Placement = new_placement
                changed = True

            changed |= set_float_if_changed(ellipsoid, "AimX", getattr(obj, f"{prefix}AimX"))
            changed |= set_float_if_changed(ellipsoid, "AimZ", getattr(obj, f"{prefix}AimZ"))
            changed |= set_float_if_changed(ellipsoid, "AimY", getattr(obj, f"{prefix}AimZ"))  # -float(obj.CompMirrorB))

            # ----------------------------------------------------------
            # Placement
            # ----------------------------------------------------------

        finally:
            if proxy is not None:
                proxy._suppress_onchange = False

        # --------------------------------------------------------------
        # Rebuild
        # --------------------------------------------------------------
        try:
            if proxy is not None and changed:
                proxy._rebuild(ellipsoid)
        except Exception as exc:
            App.Console.PrintError(f"[OBA] Failed to rebuild {prefix} " f"from V Cell: {exc}\n")
        return changed

    # ==================================================================
    # R E B U I L D
    # ==================================================================

    def execute(self, obj):
        # print("=== WHITECELL EXECUTE ===")

        if self._initializing:
            # print("  skip: initializing")
            return

        if self._rebuilding:
            # print("  skip: rebuilding")
            return

        if not self._dirty:
            # print("  skip: not dirty")
            return

        self._rebuild(obj)
        self._dirty = False

    def _update_dependent_optics(self, obj):
        self._update_ellipsoid(self._emitter, "Emitter", obj)
        self._update_ellipsoid(self._detector, "Detector", obj)

    def _is_dialog_open(self):
        dlg = getattr(self, "_dialog", None)
        if dlg is None:
            return False
        try:
            return dlg.isVisible()
        except Exception:
            self._dialog = None
            return False

    def _rebuild(self, obj):
        # print("REBUILD")
        # self._rebuild_count += 1
        # print(f"{obj.Label} rebuild #{self._rebuild_count}")
        import traceback

        if self._rebuilding:
            return
        self._rebuilding = True

        self._compMirror.Proxy.set_visibility(not obj.UseSimpleEndMirror)
        self._simpleMirror.ViewObject.Visibility = obj.UseSimpleEndMirror

        try:
            if obj.UseSimpleEndMirror:
                self._update_simple_mirror(obj)
            else:
                self._update_comp_mirror(obj)
            # self._update_comp_mirror(obj)
            # self._update_dependent_optics(obj)
            self._update_ellipsoid(self._emitter, "Emitter", obj)
            self._update_ellipsoid(self._detector, "Detector", obj)

        except Exception:
            App.Console.PrintError(traceback.format_exc() + "\n")
            # App.Console.PrintError("[OBA] V Cell rebuild failed: " f"{exc}\n")
        finally:
            self._rebuilding = False

        if self._is_dialog_open() and not OptunaPlotWindow.is_open() and not XGBoostParameterOptimizerDialog.is_open():
            print("=========  [V_cell] recomputar i rebuild  ==============")
            obj.Document.recompute()

        # if not is_optimization_running():
        #     # print("  optimering körs inte ---------------")
        #     obj.Document.recompute()
        #     pass

    # ==================================================================
    # C H A N G E D
    # ==================================================================

    def onChanged(self, obj, prop):

        IGNORE = {"Group", "CompMirror", "Emitter", "Detector", "Label", "Proxy", "Shape"}
        if prop in IGNORE:
            # print("//// WHITECELL IGNORE:", prop)
            return

        # print("WHITECELL onChanged:", prop)

        if self._initializing:
            return
        if self._rebuilding:
            return

        main_properties = {
            # SIMPLE MIRROR FLAGGA
            "UseSimpleEndMirror",
            # --- simple mirror
            "SimpleMirrorRadius",
            "SimpleMirrorDraftAngle",
            "SimpleMirrorThickness",
            "SimpleMirrorHeight",
            "SimpleMirrorAngle",
            "SimpleMirrorX",
            "SimpleMirrorY",
            "SimpleMirrorZ",
            "SimpleMirrorCenterAngle",
            # --- comp mirror
            "CompMirrorWidth",
            "CompMirrorHeight",
            "CompMirrorA",
            "CompMirrorB",
            "CompMirrorRadius3Offset",
            # --- Emitter
            "EmitterAPlaneWidth",
            "EmitterAPlaneHeight",
            # "EmitterAPlaneZoffset",
            # "EmitterAPlaneYoffset",
            "EmitterNormalOffset",
            "EmitterFilterPlaneSize",
            "EmitterFilterPlaneOffset",
            "EmitterA",
            "EmitterB",
            "EmitterRadius3Offset",
            "EmitterWidthFactor",
            "EmitterOffsetX",
            "EmitterOffsetY",
            "EmitterOffsetZ",
            #
            "EmitterPosX",
            "EmitterPosY",
            # "EmitterPosZ",
            #
            "EmitterAimX",
            "EmitterAimZ",
            #
            # --- Detector
            #
            "DetectorAPlaneWidth",
            "DetectorAPlaneHeight",
            # "DetectorAPlaneZoffset",
            # "DetectorAPlaneYoffset",
            "DetectorNormalOffset",
            "DetectorFilterPlaneSize",
            "DetectorFilterPlaneOffset",
            "DetectorA",
            "DetectorB",
            "DetectorRadius3Offset",
            "DetectorWidthFactor",
            "DetectorOffsetX",
            "DetectorOffsetY",
            "DetectorOffsetZ",
            #
            "DetectorPosX",
            "DetectorPosY",
            "DetectorPosZ",
            #
            "DetectorAimX",
            "DetectorAimZ",
        }

        if prop in main_properties:
            # Expression Engine changes can arrive during recompute.  Only
            # mark the object dirty here; execute() performs one coalesced
            # rebuild in the current recompute pass.
            if is_optimization_running():
                # print("== optimisering körs ==")
                self._dirty = True
                obj.touch()
                return

            self._rebuild(obj)

            # self._dirty = True
            # obj.touch()
            self._refresh_dialog()
            return

    # ==================================================================
    # D I A L O G   R E F R E S H
    # ==================================================================

    def _refresh_dialog(self):
        dialog = getattr(self, "_dialog", None)
        if dialog is not None:
            try:
                dialog.refresh_from_object()
            except Exception:
                pass

    # ==================================================================
    # D O C U M E N T   R E S T O R E
    # ==================================================================

    def onDocumentRestored(self, obj):
        self._init_runtime_state()
        obj.Proxy = self
        self.Object = obj

        self._initializing = True

        try:
            install_properties(obj, V_CELL_PROPERTIES)
            make_optical_type(obj, "VCell")
            self._ensure_children(obj)
            self._set_suppress_onchange_flags(True)
        finally:
            self._initializing = False
        try:
            self._rebuild(obj)
        except Exception as exc:
            App.Console.PrintError("[OBA] V Cell restore rebuild failed: " f"{exc}\n")
        restore_view_provider(obj, VCellViewProvider)

    # ==================================================================
    # S T A T E
    # ==================================================================

    def __getstate__(self):
        return None

    def __setstate__(self, state):
        self._init_runtime_state()


# ======================================================================
# D I A L O G
# ======================================================================


class VCellDialog(OBAToolboxDialogBase):

    PROPERTY_DEFINITIONS = V_CELL_PROPERTIES
    GROUP_DEFINITIONS = V_CELL_GROUPS

    def __init__(self, obj, title="V Cell Settings", parent=None):
        super().__init__(obj, title=title, parent=parent)
        self.help_button = QtWidgets.QPushButton("Help / XGBoost Optimizer")

        self.help_button.clicked.connect(self._open_xgboost_optimizer)

        self.help_button.setStyleSheet("""
        QPushButton {
            background-color: #6b4c9a;
            color: white;
            font-weight: 600;
        }
        QPushButton:hover {
            background-color: #583d80;
        }
        """)

        self.custom_layout.addWidget(self.help_button)

    def _get_spreadsheet_references(self):
        refs = []
        try:
            for prop, expr in self.obj.ExpressionEngine:
                if "Spreadsheet." in str(expr):
                    refs.append(prop)
        except Exception as exc:
            print("ExpressionEngine error:", exc)
        return refs

    def _open_xgboost_optimizer(self):
        refs = self._get_spreadsheet_references()
        if refs:
            QtWidgets.QMessageBox.warning(
                self,
                "Spreadsheet References Found",
                "The following parameters are controlled by Spreadsheet " "expressions:\n\n" + "\n".join(refs) + "\n\nRemove Spreadsheet References before using " "the XGBoost Optimizer.",
            )
            return
        from .xgboost_parameter_optimizer_dialog import OBA_CreateXGBoostParameterOptimizerDialog

        self._xgboost_optimizer_dialog = OBA_CreateXGBoostParameterOptimizerDialog(self.obj, parent=self, show_dialog=True)

    # ==================================================================
    # S E T   P R O P E R T Y
    # ==================================================================

    def _set_property(self, prop, value):
        super()._set_property(prop, value)

    # ==================================================================
    # R E F R E S H
    # ==================================================================

    def refresh_from_object(self):
        super().refresh_from_object()

    # ==================================================================
    # C L O S E
    # ==================================================================


# ======================================================================
# V I E W   P R O V I D E R
# ======================================================================


class VCellViewProvider(OBAToolboxViewProviderBase):

    dialog_class = VCellDialog

    def __init__(self, vobj):
        super().__init__(vobj, VCellDialog)

    # ==================================================================
    # D E L E T E
    # ==================================================================

    def onDelete(self, vobj, subelements):
        obj = getattr(self, "Object", None)
        if obj is None:
            return True
        proxy = getattr(obj, "Proxy", None)
        if proxy and hasattr(proxy, "delete"):
            proxy.delete()
        return True

    def onDelete_old(self, vobj, subelements):
        obj = getattr(self, "Object", None)
        if obj is None:
            return True

        doc = obj.Document
        for child in reversed(list(obj.Group)):
            if not _obj_exists(child):
                continue
            child_proxy = getattr(child, "Proxy", None)
            if child_proxy and hasattr(child_proxy, "delete"):
                child_proxy.delete()
            else:
                doc.removeObject(child.Name)
        return True


# ======================================================================
# F A C T O R Y
# ======================================================================


def OBA_CreateVCell(doc=None, label="V_Cell", show_dialog=True):
    doc = doc or App.ActiveDocument or App.newDocument()
    # ==================================================================
    # C R E A T E   W H I T E   C E L L
    # ==================================================================

    obj = doc.addObject("Part::FeaturePython", "OBA_VCell")
    obj.Label = label
    proxy = OBAVCell(obj)
    proxy._initializing = True
    # install_properties(obj, V_CELL_PROPERTIES)
    # ==================================================================
    # C R E A T E   C H I L D R E N
    # ==================================================================
    proxy._ensure_children(obj)
    proxy._initializing = False

    # ==================================================================
    # I N I T I A L   R E B U I L D
    # ==================================================================

    proxy._rebuild(obj)

    # ==================================================================
    # V I E W   P R O V I D E R
    # ==================================================================
    if App.GuiUp:
        VCellViewProvider(obj.ViewObject)

    doc.recompute()

    # ==================================================================
    # O P E N   D I A L O G
    # ==================================================================

    if show_dialog and App.GuiUp:
        dialog = VCellDialog(obj, title="V Cell Settings")
        proxy._dialog = dialog
        # proxy._dialog_is_open = True

        dialog.show()
        dialog.raise_()
        dialog.activateWindow()
    return obj


# ======================================================================
# P U B L I C   C R E A T E
# ======================================================================


def create(**kwargs):
    return OBA_CreateVCell(**kwargs)
