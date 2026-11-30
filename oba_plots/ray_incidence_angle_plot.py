# -*- coding: utf-8 -*-
# ray_incidence_angle_plot.py

import os
import math

import FreeCADGui as Gui
from PySide import QtWidgets, QtCore, QtGui

import matplotlib

matplotlib.rcParams["font.family"] = "DejaVu Sans"

import numpy as np

from matplotlib.figure import Figure
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.backends.backend_qt5 import NavigationToolbar2QT as NavigationToolbar
from matplotlib.colors import LogNorm

from oba_rayengine.oba_ray_core import OBARayManager
from oba_rayengine.oba_ray_analyser import collect_ray_hits_and_stats

from .show_xyz_live_list import OBA_ShowXYZLiveList
from .filter_panel import ClusterHitFilterPanel

ICON_DIR = os.path.join(
    os.path.dirname(__file__),
    "..",
    "icons",
)


# ============================================================
# Helpers
# ============================================================


def get_valid_angle(hit):
    """
    Return incidence angle in degrees.

    Invalid / missing values are ignored.
    """

    value = hit.get("incidence_angle_deg")

    if value is None:
        return None

    try:
        value = float(value)
    except (TypeError, ValueError):
        return None

    if not math.isfinite(value):
        return None

    return value


def get_power_in(hit):
    """
    Return Power In as a finite float.
    """

    value = hit.get("power_in", 0.0)

    try:
        value = float(value or 0.0)
    except (TypeError, ValueError):
        return 0.0

    if not math.isfinite(value):
        return 0.0

    return value


def get_hit_point(hit):
    """
    Return hit position.

    Supports both:
        point
        hit_point
    """

    point = hit.get("point")

    if point is None:
        point = hit.get("hit_point")

    if point is None:
        return None

    try:
        if len(point) < 2:
            return None

        x = float(point[0])
        y = float(point[1])

    except (TypeError, ValueError, IndexError):
        return None

    if not math.isfinite(x) or not math.isfinite(y):
        return None

    return x, y


def get_ray_key(hit, fallback_index):
    """
    Return a stable identifier for a ray.

    Prefer ray_id.
    Then path_id.
    Finally hit index.
    """

    ray_id = hit.get("ray_id")

    if ray_id is not None:
        return ("ray_id", ray_id)

    path_id = hit.get("path_id")

    if path_id is not None:
        return ("path_id", path_id)

    return ("hit", fallback_index)


def filter_hits(hits, filter_spec):
    """
    Apply emitter/object filters.
    """

    result = []

    for hit in hits:

        if hit.get("emitter_id") not in filter_spec["emitters"]:
            continue

        if hit.get("object") not in filter_spec["objects"]:
            continue

        result.append(hit)

    return result


# ============================================================
# Angle / measurement data
# ============================================================


def extract_surface_data(hits):
    """
    Extract surface coordinates and incidence angle.

    Returns:

        x
        y
        angle

    Only hits with valid X/Y and incidence angle are returned.
    """

    x_values = []
    y_values = []
    angle_values = []

    for hit in hits:

        angle = get_valid_angle(hit)

        if angle is None:
            continue

        point = get_hit_point(hit)

        if point is None:
            continue

        x, y = point

        x_values.append(x)
        y_values.append(y)
        angle_values.append(angle)

    if not x_values:
        return (
            np.asarray([], dtype=float),
            np.asarray([], dtype=float),
            np.asarray([], dtype=float),
        )

    return (
        np.asarray(x_values, dtype=float),
        np.asarray(y_values, dtype=float),
        np.asarray(angle_values, dtype=float),
    )


def create_angle_bins(angles, bin_count):
    """
    Create angle bins from actual data range.
    """

    min_angle = float(np.min(angles))
    max_angle = float(np.max(angles))

    if math.isclose(min_angle, max_angle):

        min_angle -= 0.5
        max_angle += 0.5

    return np.linspace(
        min_angle,
        max_angle,
        bin_count + 1,
    )


# ============================================================
# Ray count
# ============================================================


def calculate_ray_count_histogram(hits, bin_edges):
    """
    Count unique rays in each incidence-angle bin.
    """

    ray_bins = {}

    for index, hit in enumerate(hits):

        angle = get_valid_angle(hit)

        if angle is None:
            continue

        ray_key = get_ray_key(hit, index)

        bin_index = (
            np.searchsorted(
                bin_edges,
                angle,
                side="right",
            )
            - 1
        )

        # Include max value in final bin.
        if bin_index == len(bin_edges) - 1:
            bin_index -= 1

        if bin_index < 0:
            continue

        if bin_index >= len(bin_edges) - 1:
            continue

        ray_bins.setdefault(
            bin_index,
            set(),
        ).add(ray_key)

    counts = np.zeros(
        len(bin_edges) - 1,
        dtype=float,
    )

    for bin_index, ray_set in ray_bins.items():
        counts[bin_index] = len(ray_set)

    return counts


# ============================================================
# Power
# ============================================================


def calculate_power_histogram(hits, bin_edges):
    """
    Sum Power In in each incidence-angle bin.
    """

    values = np.zeros(
        len(bin_edges) - 1,
        dtype=float,
    )

    for hit in hits:

        angle = get_valid_angle(hit)

        if angle is None:
            continue

        power = get_power_in(hit)

        bin_index = (
            np.searchsorted(
                bin_edges,
                angle,
                side="right",
            )
            - 1
        )

        # Include max value in final bin.
        if bin_index == len(bin_edges) - 1:
            bin_index -= 1

        if bin_index < 0:
            continue

        if bin_index >= len(bin_edges) - 1:
            continue

        values[bin_index] += power

    return values


# ============================================================
# Measurement overlay
# ============================================================


def calculate_measurement_values(
    hits,
    measurement,
):
    """
    Build values for the measurement overlay.

    measurement:

        ray_count
        power_in
        incidence_angle

    Returns:

        x
        y
        values
    """

    x_values = []
    y_values = []
    values = []

    if measurement == "ray_count":

        # ----------------------------------------------------
        # Aggregate hit points.
        #
        # A ray is counted once for each XY location.
        # ----------------------------------------------------

        point_rays = {}

        for index, hit in enumerate(hits):

            point = get_hit_point(hit)

            if point is None:
                continue

            ray_key = get_ray_key(
                hit,
                index,
            )

            point_key = (
                round(point[0], 9),
                round(point[1], 9),
            )

            point_rays.setdefault(
                point_key,
                set(),
            ).add(ray_key)

        for point_key, ray_set in point_rays.items():

            x_values.append(point_key[0])
            y_values.append(point_key[1])
            values.append(float(len(ray_set)))

    else:

        for hit in hits:

            point = get_hit_point(hit)

            if point is None:
                continue

            if measurement == "power_in":

                value = get_power_in(hit)

            elif measurement == "incidence_angle":

                value = get_valid_angle(hit)

                if value is None:
                    continue

            else:
                continue

            x_values.append(point[0])
            y_values.append(point[1])
            values.append(value)

    if not x_values:

        return (
            np.asarray([], dtype=float),
            np.asarray([], dtype=float),
            np.asarray([], dtype=float),
        )

    return (
        np.asarray(x_values, dtype=float),
        np.asarray(y_values, dtype=float),
        np.asarray(values, dtype=float),
    )


# ============================================================
# Main dialog
# ============================================================


class RayIncidenceAnglePlotDialog(QtWidgets.QDialog):

    def __init__(self):

        super().__init__(Gui.getMainWindow())

        self.setWindowTitle("Ray Incidence Angle Plot")

        self.resize(
            1350,
            950,
        )

        self._init_ui()

        OBARayManager().add_listener(self.on_rays_updated)

        self.reload_plot()

    # --------------------------------------------------------
    # UI
    # --------------------------------------------------------

    def _init_ui(self):

        root = QtWidgets.QVBoxLayout(self)

        # ====================================================
        # Top controls
        # ====================================================

        top = QtWidgets.QHBoxLayout()

        root.addLayout(top)

        # ----------------------------------------------------
        # Reload
        # ----------------------------------------------------

        btnReload = QtWidgets.QPushButton("Reload")

        btnReload.clicked.connect(self.reload_plot)

        top.addWidget(btnReload)

        # ----------------------------------------------------
        # Main measurement
        # ----------------------------------------------------

        top.addWidget(QtWidgets.QLabel("Measure:"))

        self.cmbQuantity = QtWidgets.QComboBox()

        self.cmbQuantity.addItem(
            "Ray Count",
            userData="ray_count",
        )

        self.cmbQuantity.addItem(
            "Power In",
            userData="power_in",
        )

        top.addWidget(self.cmbQuantity)

        # ----------------------------------------------------
        # Angle bins
        # ----------------------------------------------------

        top.addWidget(QtWidgets.QLabel("Angle bins:"))

        self.spnBins = QtWidgets.QSpinBox()

        self.spnBins.setRange(
            10,
            720,
        )

        self.spnBins.setValue(90)

        top.addWidget(self.spnBins)

        # ----------------------------------------------------
        # Heatmap levels
        # ----------------------------------------------------

        top.addWidget(QtWidgets.QLabel("Levels:"))

        self.spnLevels = QtWidgets.QSpinBox()

        self.spnLevels.setRange(
            5,
            200,
        )

        self.spnLevels.setValue(50)

        top.addWidget(self.spnLevels)

        # ----------------------------------------------------
        # Measurement overlay
        # ----------------------------------------------------

        self.chkOverlay = QtWidgets.QCheckBox("Overlay")

        self.chkOverlay.setChecked(True)

        top.addWidget(self.chkOverlay)

        top.addWidget(QtWidgets.QLabel("Overlay data:"))

        self.cmbOverlay = QtWidgets.QComboBox()

        self.cmbOverlay.addItem(
            "Power In",
            userData="power_in",
        )

        self.cmbOverlay.addItem(
            "Ray Count",
            userData="ray_count",
        )

        self.cmbOverlay.addItem(
            "Incidence Angle",
            userData="incidence_angle",
        )

        top.addWidget(self.cmbOverlay)

        # ----------------------------------------------------
        # Overlay size
        # ----------------------------------------------------

        top.addWidget(QtWidgets.QLabel("Point size:"))

        self.spnPointSize = QtWidgets.QSpinBox()

        self.spnPointSize.setRange(
            1,
            100,
        )

        self.spnPointSize.setValue(18)

        top.addWidget(self.spnPointSize)

        # ----------------------------------------------------
        # Grid
        # ----------------------------------------------------

        self.chkGrid = QtWidgets.QCheckBox("Grid")

        self.chkGrid.setChecked(True)

        top.addWidget(self.chkGrid)

        # ----------------------------------------------------
        # Log
        # ----------------------------------------------------

        self.chkLog = QtWidgets.QCheckBox("Log")

        top.addWidget(self.chkLog)

        # ----------------------------------------------------
        # Normalize
        # ----------------------------------------------------

        self.chkNormalize = QtWidgets.QCheckBox("Normalize")

        top.addWidget(self.chkNormalize)

        top.addStretch(1)

        # ----------------------------------------------------
        # Filter
        # ----------------------------------------------------

        self.chkShowFilter = QtWidgets.QCheckBox("Show Filter")

        self.chkShowFilter.setChecked(True)

        top.addWidget(self.chkShowFilter)

        # ----------------------------------------------------
        # XYZ list
        # ----------------------------------------------------

        self.btn_xyz_list = QtWidgets.QPushButton("XYZ list")

        self.btn_xyz_list.setIcon(
            QtGui.QIcon(
                os.path.join(
                    ICON_DIR,
                    "xyz_list.svg",
                )
            )
        )

        top.addWidget(self.btn_xyz_list)

        # ====================================================
        # Matplotlib
        # ====================================================

        self.fig = Figure(constrained_layout=False)

        self.canvas = FigureCanvas(self.fig)

        self.toolbar = NavigationToolbar(self.canvas, self)

        root.addWidget(self.toolbar)

        # ====================================================
        # Filter panel
        # ====================================================

        self.filterPanel = ClusterHitFilterPanel(self)

        self.filterPanel.filter_changed.connect(self.reload_plot)

        self.filterPanel.setMaximumHeight(220)

        self.chkShowFilter.toggled.connect(self.filterPanel.setVisible)

        # ====================================================
        # Main splitter
        # ====================================================

        mainSplitter = QtWidgets.QSplitter(QtCore.Qt.Vertical)

        mainSplitter.addWidget(self.canvas)

        mainSplitter.addWidget(self.filterPanel)

        mainSplitter.setStretchFactor(
            0,
            1,
        )

        mainSplitter.setStretchFactor(
            1,
            0,
        )

        root.addWidget(mainSplitter)

        # ====================================================
        # Status
        # ====================================================

        self.lblStatus = QtWidgets.QLabel("")

        root.addWidget(self.lblStatus)

        # ====================================================
        # Signals
        # ====================================================

        self.cmbQuantity.currentIndexChanged.connect(self.reload_plot)

        self.spnBins.valueChanged.connect(self.reload_plot)

        self.spnLevels.valueChanged.connect(self.reload_plot)

        self.chkOverlay.stateChanged.connect(self.reload_plot)

        self.cmbOverlay.currentIndexChanged.connect(self.reload_plot)

        self.spnPointSize.valueChanged.connect(self.reload_plot)

        self.chkGrid.stateChanged.connect(self.reload_plot)

        self.chkLog.stateChanged.connect(self.reload_plot)

        self.chkNormalize.stateChanged.connect(self.reload_plot)

        self.btn_xyz_list.clicked.connect(self._open_xyz_list)

    # --------------------------------------------------------
    # XYZ list
    # --------------------------------------------------------

    def _open_xyz_list(self):

        OBA_ShowXYZLiveList(parent=self)

    # --------------------------------------------------------
    # Ray update
    # --------------------------------------------------------

    def on_rays_updated(self):

        QtCore.QTimer.singleShot(0, self.reload_plot)

    # ========================================================
    # Heatmap
    # ========================================================

    def _draw_incidence_heatmap(
        self,
        ax,
        x,
        y,
        angles,
    ):
        """
        Draw the incidence-angle surface map.

        Primary method:

            tricontourf()

        Fallback:

            scatter()

        Returns:

            contour object / scatter object
        """

        if len(x) < 3:

            return ax.scatter(
                x,
                y,
                c=angles,
                cmap="plasma",
                s=30,
                edgecolors="none",
            )

        # ----------------------------------------------------
        # Remove duplicate XY points.
        #
        # Duplicated coordinates can make Delaunay
        # triangulation unstable.
        # ----------------------------------------------------

        xy = np.column_stack((x, y))

        _, unique_indices = np.unique(xy, axis=0, return_index=True)

        unique_indices = np.sort(unique_indices)

        xu = x[unique_indices]
        yu = y[unique_indices]
        au = angles[unique_indices]

        if len(xu) < 3:

            return ax.scatter(
                xu,
                yu,
                c=au,
                cmap="plasma",
                s=30,
                edgecolors="none",
            )

        # ----------------------------------------------------
        # Check if points are effectively collinear.
        # ----------------------------------------------------

        points = np.column_stack(
            (
                xu - np.mean(xu),
                yu - np.mean(yu),
            )
        )

        try:

            rank = np.linalg.matrix_rank(points)

        except Exception:

            rank = 1

        if rank < 2:

            return ax.scatter(
                xu,
                yu,
                c=au,
                cmap="plasma",
                s=30,
                edgecolors="none",
            )

        # ----------------------------------------------------
        # tricontourf
        # ----------------------------------------------------

        try:

            # contour = ax.tricontourf(
            #     xu,
            #     yu,
            #     au,
            #     levels=self.spnLevels.value(),
            #     cmap="plasma",
            # )

            # return contour

            scatter = ax.scatter(
                x,
                y,
                c=angles,
                cmap="plasma",
                s=max(20, self.spnPointSize.value() * 4),
                edgecolors="black",
                linewidths=0.5,
            )

            return scatter

        except Exception as exc:

            print(
                "tricontourf failed:",
                exc,
            )

            return ax.scatter(
                xu,
                yu,
                c=au,
                cmap="plasma",
                s=30,
                edgecolors="none",
            )

    # ========================================================
    # Measurement overlay
    # ========================================================

    def _draw_measurement_overlay(
        self,
        ax,
        hits,
    ):
        """
        Draw measurement data on top of the incidence
        angle heatmap.

        The heatmap color represents incidence angle.

        The overlay color represents selected measurement.
        """

        if not self.chkOverlay.isChecked():
            return None

        measurement = self.cmbOverlay.currentData()

        x, y, values = calculate_measurement_values(
            hits,
            measurement,
        )

        if len(x) == 0:
            return None

        # ----------------------------------------------------
        # Remove non-finite values.
        # ----------------------------------------------------

        mask = np.isfinite(x) & np.isfinite(y) & np.isfinite(values)

        x = x[mask]
        y = y[mask]
        values = values[mask]

        if len(x) == 0:
            return None

        # ----------------------------------------------------
        # Log scale
        #
        # LogNorm requires positive values.
        # ----------------------------------------------------

        norm = None

        if self.chkLog.isChecked():

            positive = values[values > 0]

            if len(positive) > 0:

                vmin = float(np.min(positive))

                vmax = float(np.max(positive))

                if vmax > vmin:

                    norm = LogNorm(
                        vmin=vmin,
                        vmax=vmax,
                    )

        # ----------------------------------------------------
        # Overlay
        # ----------------------------------------------------

        scatter = ax.scatter(
            x,
            y,
            c=values,
            cmap="viridis",
            norm=norm,
            s=self.spnPointSize.value(),
            alpha=0.85,
            edgecolors="black",
            linewidths=0.35,
            zorder=10,
        )

        # ----------------------------------------------------
        # Label
        # ----------------------------------------------------

        if measurement == "power_in":

            label = "Power In"

        elif measurement == "ray_count":

            label = "Ray Count"

        else:

            label = "Incidence Angle [deg]"

        cbar = self.fig.colorbar(
            scatter,
            ax=ax,
            pad=0.02,
        )

        cbar.set_label("Measurement: " + label)

        return scatter

    # ========================================================
    # Bottom plot
    # ========================================================

    def _draw_angle_distribution(
        self,
        ax,
        hits,
        quantity,
    ):
        """
        Draw bottom angle distribution.
        """

        angles = np.asarray(
            [get_valid_angle(hit) for hit in hits if get_valid_angle(hit) is not None],
            dtype=float,
        )

        if len(angles) == 0:
            return

        bin_edges = create_angle_bins(
            angles,
            self.spnBins.value(),
        )

        bin_centers = (bin_edges[:-1] + bin_edges[1:]) / 2.0

        # ----------------------------------------------------
        # Measurement
        # ----------------------------------------------------

        if quantity == "ray_count":

            values = calculate_ray_count_histogram(
                hits,
                bin_edges,
            )

            y_label = "Ray count"

            title = "Ray Count vs Incidence Angle"

        else:

            values = calculate_power_histogram(
                hits,
                bin_edges,
            )

            y_label = "Power In"

            title = "Power In vs Incidence Angle"

        # ----------------------------------------------------
        # Normalize
        # ----------------------------------------------------

        plot_values = values.copy()

        if self.chkNormalize.isChecked():

            max_value = np.max(np.abs(plot_values))

            if max_value > 0:

                plot_values /= max_value

                if quantity == "ray_count":

                    y_label = "Normalized Ray Count"

                else:

                    y_label = "Normalized Power In"

        # ----------------------------------------------------
        # Log
        # ----------------------------------------------------

        if self.chkLog.isChecked():

            positive = plot_values > 0

            if np.any(positive):

                plot_values = np.where(
                    positive,
                    plot_values,
                    np.nan,
                )

                ax.set_yscale("log")

        # ----------------------------------------------------
        # Plot
        # ----------------------------------------------------

        ax.plot(
            bin_centers,
            plot_values,
            linewidth=2.0,
            marker="o",
            markersize=3.5,
        )

        ax.fill_between(
            bin_centers,
            plot_values,
            alpha=0.15,
        )

        ax.set_xlabel("Incidence angle [deg]")

        ax.set_ylabel(y_label)

        ax.set_title(title)

        ax.set_xlim(
            bin_edges[0],
            bin_edges[-1],
        )

        # ----------------------------------------------------
        # Grid
        # ----------------------------------------------------

        if self.chkGrid.isChecked():

            ax.grid(
                True,
                alpha=0.3,
                linewidth=0.5,
            )

        else:

            ax.grid(False)

    # ========================================================
    # Main plot
    # ========================================================

    def reload_plot(self):

        try:

            hits, _ = collect_ray_hits_and_stats(mode="final")

        except Exception as exc:

            self.fig.clear()

            ax = self.fig.add_subplot(111)

            ax.text(
                0.5,
                0.5,
                "Failed to collect ray data",
                ha="center",
                va="center",
                transform=ax.transAxes,
            )

            ax.set_axis_off()

            self.lblStatus.setText("Error collecting ray data: " + str(exc))

            self.canvas.draw_idle()

            return

        # ====================================================
        # Filter
        # ====================================================

        if self.filterPanel.emitter_list.count() == 0:

            self.filterPanel.set_mode("final")

        filter_spec = self.filterPanel.get_filter_spec()

        hits = filter_hits(
            hits,
            filter_spec,
        )

        quantity = self.cmbQuantity.currentData()

        # ====================================================
        # Clear
        # ====================================================

        self.fig.clear()

        # ====================================================
        # Two plots
        # ====================================================

        ax_heat = self.fig.add_subplot(211)

        ax_curve = self.fig.add_subplot(212)

        # ====================================================
        # Extract surface data
        # ====================================================

        x, y, angles = extract_surface_data(hits)

        # ====================================================
        # No data
        # ====================================================

        if len(x) == 0:

            ax_heat.text(
                0.5,
                0.5,
                "No valid incidence-angle data",
                ha="center",
                va="center",
                transform=ax_heat.transAxes,
            )

            ax_curve.text(
                0.5,
                0.5,
                "No valid incidence-angle data",
                ha="center",
                va="center",
                transform=ax_curve.transAxes,
            )

            ax_heat.set_axis_off()
            ax_curve.set_axis_off()

            self.canvas.draw_idle()

            self.lblStatus.setText("No valid incidence-angle data")

            return

        # ====================================================
        # Angle range
        # ====================================================

        min_angle = float(np.min(angles))

        max_angle = float(np.max(angles))

        # ====================================================
        # Incidence angle heatmap
        # ====================================================

        heatmap = self._draw_incidence_heatmap(
            ax_heat,
            x,
            y,
            angles,
        )

        # ----------------------------------------------------
        # Colorbar for incidence angle
        # ----------------------------------------------------

        heat_cbar = self.fig.colorbar(
            heatmap,
            ax=ax_heat,
            pad=0.01,
        )

        heat_cbar.set_label("Incidence Angle [deg]")

        # ====================================================
        # Measurement overlay
        # ====================================================

        self._draw_measurement_overlay(
            ax_heat,
            hits,
        )

        # ====================================================
        # Heatmap labels
        # ====================================================

        ax_heat.set_title("Surface Incidence Angle Map")

        ax_heat.set_xlabel("Surface X")

        ax_heat.set_ylabel("Surface Y")

        # ----------------------------------------------------
        # Equal aspect
        # ----------------------------------------------------

        ax_heat.set_aspect(
            "equal",
            adjustable="box",
        )

        # ----------------------------------------------------
        # Grid
        # ----------------------------------------------------

        if self.chkGrid.isChecked():

            ax_heat.grid(
                True,
                alpha=0.25,
                linewidth=0.5,
            )

        else:

            ax_heat.grid(False)

        # ====================================================
        # Bottom graph
        # ====================================================

        self._draw_angle_distribution(
            ax_curve,
            hits,
            quantity,
        )

        # ====================================================
        # Layout
        # ====================================================

        self.fig.subplots_adjust(
            left=0.07,
            right=0.91,
            top=0.95,
            bottom=0.08,
            hspace=0.38,
        )

        # ====================================================
        # Status
        # ====================================================

        unique_rays = set()

        total_power_in = 0.0

        for index, hit in enumerate(hits):

            unique_rays.add(
                get_ray_key(
                    hit,
                    index,
                )
            )

            total_power_in += get_power_in(hit)

        overlay_name = "Off"

        if self.chkOverlay.isChecked():

            overlay_name = self.cmbOverlay.currentText()

        self.lblStatus.setText(f"Hits: {len(hits)} | " f"Unique rays: {len(unique_rays)} | " f"Angle: {min_angle:.3f}° – " f"{max_angle:.3f}° | " f"Σ Power In: " f"{total_power_in:.6g} | " f"Overlay: {overlay_name}")

        self.canvas.draw_idle()

    # --------------------------------------------------------
    # Close
    # --------------------------------------------------------

    def closeEvent(self, event):

        try:

            OBARayManager().remove_listener(self.on_rays_updated)

        except Exception:
            pass

        super().closeEvent(event)


# ============================================================
# Public entry point
# ============================================================


def ShowRayIncidenceAnglePlotDialog():

    dlg = RayIncidenceAnglePlotDialog()

    dlg.show()

    Gui._ray_incidence_angle_plot = dlg

    return dlg
