# -*- coding: utf-8 -*-
"""
/***************************************************************************
 LULCCarbonEstimatorDialog
                                 A QGIS plugin
 Estimates Above-Ground Biomass (AGB) and Above-Ground Carbon (AGC) stock from
 Land Use/Land Cover (LULC) raster and vector data based on SNI 7645:2010
 and Tosiani (2015).
                             -------------------
        begin                : 2026-12-02
        copyright            : (C) 2026 by Muhammad Parif
        email                : payip28muhammad@apps.ipb.ac.id
 ***************************************************************************/
"""

import csv
import json
import math
import os
import re
import tempfile

import numpy as np
from osgeo import gdal

from qgis.PyQt import uic
from qgis.PyQt.QtCore import Qt, QVariant
from qgis.PyQt.QtGui import QColor, QFont
from qgis.PyQt.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QFileDialog,
    QHeaderView,
    QMessageBox,
    QTableWidgetItem,
)
from qgis.core import (
    Qgis,
    QgsColorRampShader,
    QgsDistanceArea,
    QgsFeature,
    QgsField,
    QgsGradientColorRamp,
    QgsGraduatedSymbolRenderer,
    QgsMapLayerProxyModel,
    QgsMessageLog,
    QgsPointXY,
    QgsProject,
    QgsRasterLayer,
    QgsRasterShader,
    QgsSingleBandPseudoColorRenderer,
    QgsSymbol,
    QgsVectorLayer,
    QgsWkbTypes,
)

# Cross-compatible Qt5 / Qt6 Scoped Enums & Field Types
RESIZE_TO_CONTENTS = getattr(QHeaderView, "ResizeMode", QHeaderView).ResizeToContents
RESIZE_STRETCH = getattr(QHeaderView, "ResizeMode", QHeaderView).Stretch
ITEM_IS_EDITABLE = getattr(Qt, "ItemFlag", Qt).ItemIsEditable
ALIGN_RIGHT = getattr(Qt, "AlignmentFlag", Qt).AlignRight
ALIGN_VCENTER = getattr(Qt, "AlignmentFlag", Qt).AlignVCenter
SELECT_ROWS = getattr(QAbstractItemView, "SelectionBehavior", QAbstractItemView).SelectRows
NO_EDIT_TRIGGERS = getattr(QAbstractItemView, "EditTrigger", QAbstractItemView).NoEditTriggers
RAMP_INTERPOLATED = getattr(QgsColorRampShader, "Type", QgsColorRampShader).Interpolated
GRADUATED_QUANTILE = getattr(QgsGraduatedSymbolRenderer, "Mode", QgsGraduatedSymbolRenderer).Quantile
LAYER_FILTER_RASTER = getattr(QgsMapLayerProxyModel, "Filter", QgsMapLayerProxyModel).RasterLayer
LAYER_FILTER_POLYGON = getattr(QgsMapLayerProxyModel, "Filter", QgsMapLayerProxyModel).PolygonLayer
MSG_LEVEL_SUCCESS = getattr(Qgis, "MessageLevel", Qgis).Success

if Qgis.QGIS_VERSION_INT >= 33800:
    from qgis.PyQt.QtCore import QMetaType
    FIELD_TYPE_STRING = QMetaType.Type.QString
    FIELD_TYPE_DOUBLE = QMetaType.Type.Double
else:
    FIELD_TYPE_STRING = QVariant.String
    FIELD_TYPE_DOUBLE = QVariant.Double

MAX_IMPORT_BYTES = 5 * 1024 * 1024  # 5 MB safety cap for CSV/JSON lookup files

FORM_CLASS, _ = uic.loadUiType(
    os.path.join(os.path.dirname(__file__), "lulc_carbon_estimator_dialog_base.ui")
)

# 23 Kelas Penutup Lahan Universal (SNI 7645:2010, Tosiani 2015, Tabel 3 IPCC / Modul KHT.IK02.053.01)
# Nilai AGB & AGC mengacu pada Tosiani (2015); nilai NAP strictly mengacu pada Tabel 3 IPCC (kelas non-Tabel 3 = 0.00)
UNIVERSAL_LULC_CLASSES = [
    {"code": 1,  "acr": "HP",  "klhk": "2001",  "name": "Hutan Lahan Kering Primer",     "agb": 269.4, "agc": 126.618, "nap": 0.37},
    {"code": 2,  "acr": "HS",  "klhk": "2002",  "name": "Hutan Lahan Kering Sekunder",   "agb": 203.3, "agc": 95.551,  "nap": 0.37},
    {"code": 3,  "acr": "HMP", "klhk": "2004",  "name": "Hutan Mangrove Primer",         "agb": 263.9, "agc": 124.033, "nap": 0.37},
    {"code": 4,  "acr": "HMS", "klhk": "20041", "name": "Hutan Mangrove Sekunder",       "agb": 201.7, "agc": 94.799,  "nap": 0.37},
    {"code": 5,  "acr": "HRP", "klhk": "2005",  "name": "Hutan Rawa Primer",             "agb": 274.8, "agc": 129.156, "nap": 0.37},
    {"code": 6,  "acr": "HRS", "klhk": "20051", "name": "Hutan Rawa Sekunder",           "agb": 170.5, "agc": 80.135,  "nap": 0.37},
    {"code": 7,  "acr": "HT",  "klhk": "2006",  "name": "Hutan Tanaman",                 "agb": 64.0,  "agc": 30.080,  "nap": 0.24},
    {"code": 8,  "acr": "PK",  "klhk": "2010",  "name": "Perkebunan",                    "agb": 63.0,  "agc": 29.610,  "nap": 0.24},
    {"code": 9,  "acr": "B",   "klhk": "2007",  "name": "Semak Belukar",                 "agb": 30.0,  "agc": 14.100,  "nap": 0.40},
    {"code": 10, "acr": "BR",  "klhk": "20071", "name": "Semak Belukar Rawa",            "agb": 30.0,  "agc": 14.100,  "nap": 0.40},
    {"code": 11, "acr": "PC",  "klhk": "20092", "name": "Pertanian Lahan Kering Campur", "agb": 30.0,  "agc": 14.100,  "nap": 0.00},
    {"code": 12, "acr": "PT",  "klhk": "20091", "name": "Pertanian Lahan Kering",        "agb": 10.0,  "agc": 4.700,   "nap": 0.00},
    {"code": 13, "acr": "TR",  "klhk": "20122", "name": "Transmigrasi",                  "agb": 10.0,  "agc": 4.700,   "nap": 0.00},
    {"code": 14, "acr": "PM",  "klhk": "2012",  "name": "Pemukiman",                     "agb": 5.0,   "agc": 2.350,   "nap": 0.00},
    {"code": 15, "acr": "S",   "klhk": "3000",  "name": "Savanna / Padang Rumput",       "agb": 4.5,   "agc": 2.115,   "nap": 0.42},
    {"code": 16, "acr": "T",   "klhk": "2014",  "name": "Tanah Terbuka",                 "agb": 2.5,   "agc": 1.175,   "nap": 0.00},
    {"code": 17, "acr": "SW",  "klhk": "20093", "name": "Sawah",                         "agb": 2.0,   "agc": 0.940,   "nap": 0.00},
    {"code": 18, "acr": "TM",  "klhk": "20094", "name": "Tambak",                        "agb": 0.0,   "agc": 0.000,   "nap": 0.00},
    {"code": 19, "acr": "A",   "klhk": "5001",  "name": "Badan Air",                     "agb": 0.0,   "agc": 0.000,   "nap": 0.00},
    {"code": 20, "acr": "RW",  "klhk": "50011", "name": "Rawa",                          "agb": 0.0,   "agc": 0.000,   "nap": 0.00},
    {"code": 21, "acr": "BDR", "klhk": "20121", "name": "Bandara / Pelabuhan",           "agb": 0.0,   "agc": 0.000,   "nap": 0.00},
    {"code": 22, "acr": "PB",  "klhk": "20141", "name": "Pertambangan",                  "agb": 0.0,   "agc": 0.000,   "nap": 0.00},
    {"code": 23, "acr": "AW",  "klhk": "2500",  "name": "Awan",                          "agb": 0.0,   "agc": 0.000,   "nap": 0.00},
]

SIMPLE_5_CLASSES = [
    {"code": 1, "acr": "HS", "name": "Hutan (Forest)",            "agb": 203.3, "agc": 95.551, "nap": 0.37},
    {"code": 2, "acr": "B",  "name": "Semak Belukar (Shrub)",     "agb": 30.0,  "agc": 14.100, "nap": 0.40},
    {"code": 3, "acr": "PT", "name": "Pertanian (Agriculture)",   "agb": 10.0,  "agc": 4.700,  "nap": 0.00},
    {"code": 4, "acr": "T",  "name": "Lahan Terbuka / Terbangun", "agb": 2.5,   "agc": 1.175,  "nap": 0.00},
    {"code": 5, "acr": "A",  "name": "Badan Air (Water Body)",    "agb": 0.0,   "agc": 0.000,  "nap": 0.00},
]

CO2_TO_C_RATIO = 44.0 / 12.0


def _safe_float(val, default=0.0, min_val=0.0):
    """Parse finite float safely, rejecting NaN, Inf, and values below min_val."""
    if val is None:
        return default
    try:
        if isinstance(val, str):
            val = val.strip().replace(",", ".")
            if not val:
                return default
        num = float(val)
        if not math.isfinite(num):
            return default
        if min_val is not None and num < min_val:
            return min_val
        return num
    except (ValueError, TypeError):
        return default


def _sanitize_filename(name):
    """Sanitize layer names to prevent path traversal or invalid OS filename characters."""
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(name or "")).strip("._")
    return cleaned or "lulc_layer"


def _sanitize_spreadsheet_cell(val):
    """Prevent CSV/Excel formula injection (CWE-1236) on exported string values."""
    if isinstance(val, (int, float)):
        return val
    s = str(val) if val is not None else ""
    if s == "-":
        return s
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + s
    return s


def normalize_key(val):
    if val is None:
        return ""
    if isinstance(val, float):
        if not math.isfinite(val):
            return ""
        if val.is_integer():
            return str(int(val))
        return f"{val:.6g}"
    s = str(val).strip()
    if s.lower() in ("", "none", "null", "nan", "inf", "-inf"):
        return ""
    try:
        f = float(s)
        if not math.isfinite(f):
            return ""
        if f.is_integer():
            return str(int(f))
    except (ValueError, TypeError):
        pass
    return s


def match_universal_class(raw_val):
    key = normalize_key(raw_val)
    if not key:
        return None
    key_lower = key.lower()

    for entry in UNIVERSAL_LULC_CLASSES:
        if key == str(entry["code"]) or key == entry["klhk"]:
            return entry
        if key_lower == entry["acr"].lower():
            return entry
        if key_lower == entry["name"].lower():
            return entry

    fuzzy_map = [
        ("primer", 1), ("sekunder", 2), ("hutan", 2), ("forest", 2),
        ("mangrove", 4), ("rawa", 6), ("tanaman", 7), ("kebun", 8),
        ("plantation", 8), ("semak", 9), ("belukar", 9), ("shrub", 9),
        ("campur", 11), ("pertanian", 12), ("agriculture", 12),
        ("pemukiman", 14), ("permukiman", 14), ("settlement", 14),
        ("savanna", 15), ("rumput", 15), ("terbuka", 16), ("bare", 16),
        ("sawah", 17), ("paddy", 17), ("tambak", 18), ("air", 19),
        ("water", 19), ("tambang", 22), ("mining", 22), ("awan", 23),
    ]
    for kw, code_id in fuzzy_map:
        if kw in key_lower:
            for entry in UNIVERSAL_LULC_CLASSES:
                if entry["code"] == code_id:
                    return entry
    return None


class LULCCarbonEstimatorDialog(QDialog, FORM_CLASS):
    """Dialog loaded directly from lulc_carbon_estimator_dialog_base.ui (Qt5 & Qt6 ready)."""

    COL_CODE = 0
    COL_ACR = 1
    COL_NAME = 2
    COL_AGB = 3
    COL_AGC = 4
    COL_NAP = 5
    COL_SCAN_AREA = 6

    def __init__(self, iface=None, parent=None):
        super(LULCCarbonEstimatorDialog, self).__init__(parent)
        self.setupUi(self)
        self.iface = iface
        self._updating_table = False
        self._last_results = []
        self._last_totals = {}

        self._configure_tables()
        self._connect_signals()
        self._load_preset_classes(UNIVERSAL_LULC_CLASSES)
        self._on_input_mode_changed()

    def _cell_text(self, row, col):
        item = self.tbl_lookup.item(row, col)
        return item.text().strip() if item is not None else ""

    def _configure_tables(self):
        self.tbl_lookup.setSelectionBehavior(SELECT_ROWS)
        header = self.tbl_lookup.horizontalHeader()
        header.setSectionResizeMode(self.COL_CODE, RESIZE_TO_CONTENTS)
        header.setSectionResizeMode(self.COL_ACR, RESIZE_TO_CONTENTS)
        header.setSectionResizeMode(self.COL_NAME, RESIZE_STRETCH)
        header.setSectionResizeMode(self.COL_AGB, RESIZE_TO_CONTENTS)
        header.setSectionResizeMode(self.COL_AGC, RESIZE_TO_CONTENTS)
        header.setSectionResizeMode(self.COL_NAP, RESIZE_TO_CONTENTS)
        header.setSectionResizeMode(self.COL_SCAN_AREA, RESIZE_TO_CONTENTS)

        self.tbl_results.setEditTriggers(NO_EDIT_TRIGGERS)
        res_header = self.tbl_results.horizontalHeader()
        res_header.setSectionResizeMode(2, RESIZE_STRETCH)
        for col_idx in [0, 1, 3, 4, 5, 6, 7, 8, 9]:
            res_header.setSectionResizeMode(col_idx, RESIZE_TO_CONTENTS)

    def _connect_signals(self):
        self.rb_raster.toggled.connect(self._on_input_mode_changed)
        self.cmb_layer.layerChanged.connect(self._on_layer_changed)
        self.spn_cf.valueChanged.connect(self._on_cf_changed)

        self.btn_scan_layer.clicked.connect(self._scan_layer_classes)
        self.btn_load_preset.clicked.connect(self._on_load_preset_clicked)
        self.btn_add_row.clicked.connect(self._add_empty_row)
        self.btn_del_row.clicked.connect(self._remove_selected_rows)
        self.btn_import_csv.clicked.connect(self._import_lookup_table)
        self.btn_export_csv.clicked.connect(self._export_lookup_table)
        self.tbl_lookup.itemChanged.connect(self._on_lookup_item_changed)

        self.btn_browse_raster.clicked.connect(self._browse_raster_output)
        self.btn_export_result_csv.clicked.connect(self._export_results_csv)
        self.btn_export_result_xlsx.clicked.connect(self._export_results_xlsx)

        self.btn_calculate.clicked.connect(self._run_calculation)
        self.btn_close.clicked.connect(self.close)

    def _on_input_mode_changed(self):
        is_raster = self.rb_raster.isChecked()
        if is_raster:
            self.cmb_layer.setFilters(LAYER_FILTER_RASTER)
        else:
            self.cmb_layer.setFilters(LAYER_FILTER_POLYGON)

        self.lbl_band.setVisible(is_raster)
        self.spn_band.setVisible(is_raster)
        self.chk_ignore_nodata.setVisible(is_raster)

        self.lbl_field.setVisible(not is_raster)
        self.cmb_field.setVisible(not is_raster)
        self.chk_selected_only.setVisible(not is_raster)

        self._on_layer_changed(self.cmb_layer.currentLayer())

    def _on_layer_changed(self, layer):
        if layer is None:
            self.lbl_layer_info.setText("Info Layer: Tidak ada layer yang dipilih.")
            return

        crs = layer.crs()
        crs_desc = f"{crs.authid()} ({crs.description()})" if crs.isValid() else "CRS Tidak Diketahui"
        crs_type = "Geografis (Luas Ellipsoidal per Baris Lintang)" if crs.isGeographic() else "Terproyeksi (Luas Planar)"

        if isinstance(layer, QgsRasterLayer):
            self.spn_band.setMaximum(max(1, layer.bandCount()))
            self.lbl_layer_info.setText(
                f"Raster: {layer.name()} | CRS: {crs_desc} [{crs_type}] | "
                f"Ukuran: {layer.width()}x{layer.height()} px | "
                f"Resolusi: {layer.rasterUnitsPerPixelX():.6g} x {layer.rasterUnitsPerPixelY():.6g}"
            )
        elif isinstance(layer, QgsVectorLayer):
            self.cmb_field.setLayer(layer)
            self.lbl_layer_info.setText(
                f"Vektor: {layer.name()} | CRS: {crs_desc} [{crs_type}] | "
                f"Jumlah Fitur: {layer.featureCount()}"
            )

    def _browse_raster_output(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Simpan Output Raster Cadangan Karbon", "", "GeoTIFF (*.tif)"
        )
        if path:
            if not path.lower().endswith(".tif"):
                path += ".tif"
            self.txt_raster_out.setText(path)

    def _load_preset_classes(self, class_list, detected_areas=None):
        self._updating_table = True
        self.tbl_lookup.setRowCount(0)
        cf = self.spn_cf.value()

        for item in class_list:
            row = self.tbl_lookup.rowCount()
            self.tbl_lookup.insertRow(row)

            code_str = normalize_key(item.get("code", ""))
            acr_str = str(item.get("acr", ""))
            name_str = str(item.get("name", ""))
            agb_val = _safe_float(item.get("agb", 0.0), default=0.0, min_val=0.0)
            agc_raw = _safe_float(item.get("agc", agb_val * cf), default=agb_val * cf, min_val=0.0)
            agc_val = round(agb_val * cf, 4) if self.chk_auto_agc.isChecked() else agc_raw
            nap_val = _safe_float(item.get("nap", 0.0), default=0.0, min_val=0.0)
            area_val = detected_areas.get(code_str, 0.0) if detected_areas else 0.0

            self.tbl_lookup.setItem(row, self.COL_CODE, QTableWidgetItem(code_str))
            self.tbl_lookup.setItem(row, self.COL_ACR, QTableWidgetItem(acr_str))
            self.tbl_lookup.setItem(row, self.COL_NAME, QTableWidgetItem(name_str))
            self.tbl_lookup.setItem(row, self.COL_AGB, QTableWidgetItem(f"{agb_val:.3f}"))
            self.tbl_lookup.setItem(row, self.COL_AGC, QTableWidgetItem(f"{agc_val:.4f}"))
            self.tbl_lookup.setItem(row, self.COL_NAP, QTableWidgetItem(f"{nap_val:.3f}"))

            area_item = QTableWidgetItem(f"{area_val:,.2f}" if detected_areas is not None else "-")
            area_item.setFlags(area_item.flags() & ~ITEM_IS_EDITABLE)
            area_item.setTextAlignment(ALIGN_RIGHT | ALIGN_VCENTER)
            self.tbl_lookup.setItem(row, self.COL_SCAN_AREA, area_item)

        self._updating_table = False

    def _on_load_preset_clicked(self):
        if self.cmb_preset.currentIndex() == 0:
            self._load_preset_classes(UNIVERSAL_LULC_CLASSES)
        else:
            self._load_preset_classes(SIMPLE_5_CLASSES)

    def _add_empty_row(self):
        self._updating_table = True
        row = self.tbl_lookup.rowCount()
        self.tbl_lookup.insertRow(row)
        self.tbl_lookup.setItem(row, self.COL_CODE, QTableWidgetItem(str(row + 1)))
        self.tbl_lookup.setItem(row, self.COL_ACR, QTableWidgetItem("KLS"))
        self.tbl_lookup.setItem(row, self.COL_NAME, QTableWidgetItem("Kelas Kustom Baru"))
        self.tbl_lookup.setItem(row, self.COL_AGB, QTableWidgetItem("0.000"))
        self.tbl_lookup.setItem(row, self.COL_AGC, QTableWidgetItem("0.0000"))
        self.tbl_lookup.setItem(row, self.COL_NAP, QTableWidgetItem("0.000"))
        area_item = QTableWidgetItem("-")
        area_item.setFlags(area_item.flags() & ~ITEM_IS_EDITABLE)
        area_item.setTextAlignment(ALIGN_RIGHT | ALIGN_VCENTER)
        self.tbl_lookup.setItem(row, self.COL_SCAN_AREA, area_item)
        self._updating_table = False

    def _remove_selected_rows(self):
        selected = sorted({idx.row() for idx in self.tbl_lookup.selectedIndexes()}, reverse=True)
        for r in selected:
            self.tbl_lookup.removeRow(r)

    def _on_cf_changed(self):
        if not self.chk_auto_agc.isChecked():
            return
        self._updating_table = True
        cf = self.spn_cf.value()
        for r in range(self.tbl_lookup.rowCount()):
            agb = _safe_float(self._cell_text(r, self.COL_AGB), default=None, min_val=0.0)
            if agb is not None:
                agc_item = self.tbl_lookup.item(r, self.COL_AGC)
                if agc_item is None:
                    agc_item = QTableWidgetItem()
                    self.tbl_lookup.setItem(r, self.COL_AGC, agc_item)
                agc_item.setText(f"{agb * cf:.4f}")
        self._updating_table = False

    def _on_lookup_item_changed(self, item):
        if self._updating_table:
            return
        if item.column() == self.COL_AGB and self.chk_auto_agc.isChecked():
            self._updating_table = True
            agb = _safe_float(item.text(), default=None, min_val=0.0)
            if agb is not None:
                agc_item = self.tbl_lookup.item(item.row(), self.COL_AGC)
                if agc_item is None:
                    agc_item = QTableWidgetItem()
                    self.tbl_lookup.setItem(item.row(), self.COL_AGC, agc_item)
                agc_item.setText(f"{agb * self.spn_cf.value():.4f}")
            self._updating_table = False

    def _import_lookup_table(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Import Tabel Faktor Karbon", "", "CSV or JSON (*.csv *.json)"
        )
        if not path:
            return
        try:
            if os.path.getsize(path) > MAX_IMPORT_BYTES:
                raise ValueError("Ukuran file melebihi batas maksimal 5 MB.")

            rows = []
            if path.lower().endswith(".json"):
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if not isinstance(data, list):
                    raise ValueError("Format JSON tidak valid: root harus berupa daftar (array) objek kelas.")
                for item in data:
                    if not isinstance(item, dict):
                        continue
                    rows.append({
                        "code": normalize_key(item.get("code", "")),
                        "acr": str(item.get("acr", ""))[:32],
                        "name": str(item.get("name", ""))[:200],
                        "agb": _safe_float(item.get("agb", 0.0), default=0.0, min_val=0.0),
                        "agc": _safe_float(item.get("agc", 0.0), default=0.0, min_val=0.0),
                        "nap": _safe_float(item.get("nap", 0.0), default=0.0, min_val=0.0),
                    })
            else:
                with open(path, "r", encoding="utf-8-sig") as f:
                    reader = csv.DictReader(f)
                    if not reader.fieldnames:
                        raise ValueError("File CSV kosong atau tidak memiliki baris header.")
                    for r in reader:
                        rows.append({
                            "code": normalize_key(r.get("code") or r.get("Code") or r.get("Kode") or ""),
                            "acr": str(r.get("acr") or r.get("ACR") or "")[:32],
                            "name": str(r.get("name") or r.get("PL_NAME") or r.get("Name") or "")[:200],
                            "agb": _safe_float(r.get("agb") or r.get("Mean_AGB") or 0.0, default=0.0, min_val=0.0),
                            "agc": _safe_float(r.get("agc") or r.get("Mean_AGC") or 0.0, default=0.0, min_val=0.0),
                            "nap": _safe_float(r.get("nap") or r.get("NAP") or 0.0, default=0.0, min_val=0.0),
                        })
            if not rows:
                raise ValueError("Tidak ada baris kelas yang valid di dalam file.")
            self._load_preset_classes(rows)
            QMessageBox.information(self, "Import Berhasil", f"Berhasil memuat {len(rows)} kelas dari file.")
        except Exception as exc:
            QMessageBox.critical(self, "Gagal Import", str(exc))

    def _export_lookup_table(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Simpan Tabel Faktor Karbon", "lulc_carbon_lookup.csv", "CSV (*.csv);;JSON (*.json)"
        )
        if not path:
            return
        entries = self._read_lookup_entries()
        try:
            if path.lower().endswith(".json"):
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(entries, f, indent=2, ensure_ascii=False)
            else:
                with open(path, "w", newline="", encoding="utf-8-sig") as f:
                    writer = csv.writer(f)
                    writer.writerow(["code", "acr", "name", "agb", "agc", "nap"])
                    for e in entries:
                        writer.writerow([
                            _sanitize_spreadsheet_cell(e["code"]),
                            _sanitize_spreadsheet_cell(e["acr"]),
                            _sanitize_spreadsheet_cell(e["name"]),
                            e["agb"],
                            e["agc"],
                            e["nap"],
                        ])
            QMessageBox.information(self, "Tersimpan", f"Tabel faktor karbon disimpan ke:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Gagal Menyimpan", str(exc))

    def _read_lookup_entries(self):
        entries = []
        cf = self.spn_cf.value()
        for r in range(self.tbl_lookup.rowCount()):
            code_txt = normalize_key(self._cell_text(r, self.COL_CODE))
            if not code_txt:
                continue
            acr_txt = self._cell_text(r, self.COL_ACR)
            name_txt = self._cell_text(r, self.COL_NAME)
            agb_val = _safe_float(self._cell_text(r, self.COL_AGB), default=0.0, min_val=0.0)
            agc_val = _safe_float(self._cell_text(r, self.COL_AGC), default=agb_val * cf, min_val=0.0)
            nap_val = _safe_float(self._cell_text(r, self.COL_NAP), default=0.0, min_val=0.0)

            entries.append({
                "code": code_txt,
                "acr": acr_txt,
                "name": name_txt,
                "agb": agb_val,
                "agc": agc_val,
                "nap": nap_val,
            })
        return entries

    def _get_effective_raster_nodata(self, raster_layer, band, nodata_val):
        """Ambil nilai NoData asli raster (GDAL maupun QGIS provider) tanpa menganggap 0 sebagai NoData kecuali eksplisit."""
        if nodata_val is not None and math.isfinite(nodata_val):
            return float(nodata_val)
        dp = raster_layer.dataProvider()
        band_idx = self.spn_band.value()
        if dp and dp.sourceHasNoDataValue(band_idx):
            src_nd = dp.sourceNoDataValue(band_idx)
            if src_nd is not None and math.isfinite(src_nd):
                return float(src_nd)
        return None

    def _build_row_pixel_areas_ha(self, raster_layer, ds, ysize):
        """Hitung luas tiap piksel (ha) per baris lintang untuk CRS geografik (ellipsoidal) atau konstan untuk CRS terproyeksi."""
        gt = ds.GetGeoTransform()
        px_w = abs(gt[1])
        px_h = abs(gt[5])
        crs = raster_layer.crs()

        if crs.isValid() and crs.isGeographic():
            da = QgsDistanceArea()
            da.setSourceCrs(crs, QgsProject.instance().transformContext())
            da.setEllipsoid(QgsProject.instance().ellipsoid() or "WGS84")

            cx = gt[0] + (ds.RasterXSize * gt[1]) / 2.0
            row_indices = np.arange(ysize, dtype=np.float64)
            lat_top = gt[3] + row_indices * gt[5]
            lat_bot = lat_top + gt[5]
            lat_mid = (lat_top + lat_bot) / 2.0

            row_areas_ha = np.empty(ysize, dtype=np.float64)
            for idx in range(ysize):
                y_m = float(lat_mid[idx])
                w_m = da.measureLine(QgsPointXY(cx - px_w / 2.0, y_m), QgsPointXY(cx + px_w / 2.0, y_m))
                h_m = da.measureLine(QgsPointXY(cx, float(lat_top[idx])), QgsPointXY(cx, float(lat_bot[idx])))
                row_areas_ha[idx] = (w_m * h_m) / 10000.0
            return row_areas_ha

        return np.full(ysize, (px_w * px_h) / 10000.0, dtype=np.float64)

    def _scan_raster_areas(self, raster_layer):
        ds = gdal.Open(raster_layer.source(), gdal.GA_ReadOnly)
        if ds is None:
            raise RuntimeError("Gagal membuka dataset raster menggunakan GDAL.")

        try:
            band_idx = self.spn_band.value()
            band = ds.GetRasterBand(band_idx)
            if band is None:
                raise RuntimeError(f"Band {band_idx} tidak ditemukan pada raster.")

            nodata = self._get_effective_raster_nodata(raster_layer, band, band.GetNoDataValue())
            ignore_nodata = self.chk_ignore_nodata.isChecked()

            user_nodata_vals = set()
            dp = raster_layer.dataProvider()
            if ignore_nodata and dp:
                for nd_range in dp.userNoDataValues(band_idx):
                    if nd_range.min() == nd_range.max() and math.isfinite(nd_range.min()):
                        user_nodata_vals.add(float(nd_range.min()))

            xsize, ysize = band.XSize, band.YSize
            row_areas_ha = self._build_row_pixel_areas_ha(raster_layer, ds, ysize)
            is_geographic = raster_layer.crs().isValid() and raster_layer.crs().isGeographic()

            step_y = 512
            area_ha_map = {}
            total_steps = max(1, ((ysize + step_y - 1) // step_y))

            for step_i, y in enumerate(range(0, ysize, step_y), start=1):
                rows = min(step_y, ysize - y)
                arr = band.ReadAsArray(0, y, xsize, rows)
                if arr is None:
                    continue

                valid_mask = np.ones(arr.shape, dtype=bool)
                if np.issubdtype(arr.dtype, np.floating):
                    valid_mask &= np.isfinite(arr)

                if ignore_nodata:
                    if nodata is not None:
                        valid_mask &= ~np.isclose(arr, nodata, rtol=0.0, atol=1e-6)
                    for u_nd in user_nodata_vals:
                        valid_mask &= ~np.isclose(arr, u_nd, rtol=0.0, atol=1e-6)

                if not np.any(valid_mask):
                    self.progress_bar.setValue(int((step_i / total_steps) * 60))
                    continue

                if is_geographic:
                    for r_off in range(rows):
                        row_valid = valid_mask[r_off]
                        if not np.any(row_valid):
                            continue
                        px_ha = float(row_areas_ha[y + r_off])
                        vals, cnts = np.unique(arr[r_off][row_valid], return_counts=True)
                        for v, c in zip(vals, cnts):
                            k = normalize_key(v.item() if hasattr(v, "item") else v)
                            if k:
                                area_ha_map[k] = area_ha_map.get(k, 0.0) + (int(c) * px_ha)
                else:
                    px_ha = float(row_areas_ha[0])
                    vals, cnts = np.unique(arr[valid_mask], return_counts=True)
                    for v, c in zip(vals, cnts):
                        k = normalize_key(v.item() if hasattr(v, "item") else v)
                        if k:
                            area_ha_map[k] = area_ha_map.get(k, 0.0) + (int(c) * px_ha)

                self.progress_bar.setValue(int((step_i / total_steps) * 60))

            return area_ha_map
        finally:
            ds = None

    def _scan_vector_areas(self, vector_layer):
        field_name = self.cmb_field.currentField()
        if not field_name:
            raise ValueError("Silakan pilih kolom/field kelas penutup lahan terlebih dahulu.")

        da = QgsDistanceArea()
        da.setSourceCrs(vector_layer.crs(), QgsProject.instance().transformContext())
        da.setEllipsoid(QgsProject.instance().ellipsoid() or "WGS84")

        features = (
            vector_layer.getSelectedFeatures()
            if self.chk_selected_only.isChecked()
            else vector_layer.getFeatures()
        )
        total_feats = max(
            1,
            vector_layer.selectedFeatureCount()
            if self.chk_selected_only.isChecked()
            else vector_layer.featureCount(),
        )

        area_ha_map = {}
        for idx, feat in enumerate(features):
            geom = feat.geometry()
            if geom is None or geom.isEmpty():
                continue
            k = normalize_key(feat[field_name]) or "UNCLASSIFIED"
            area_ha_map[k] = area_ha_map.get(k, 0.0) + (da.measureArea(geom) / 10000.0)
            if idx % 200 == 0:
                self.progress_bar.setValue(int((idx / total_feats) * 60))
        return area_ha_map

    def _scan_layer_classes(self):
        layer = self.cmb_layer.currentLayer()
        if layer is None:
            QMessageBox.warning(self, "Layer Kosong", "Pilih layer Raster atau Vektor pada Tab 1 terlebih dahulu.")
            return
        try:
            self.progress_bar.setValue(5)
            area_map = (
                self._scan_raster_areas(layer)
                if isinstance(layer, QgsRasterLayer)
                else self._scan_vector_areas(layer)
            )
            if not area_map:
                QMessageBox.warning(self, "Data Kosong", "Tidak ditemukan kelas valid pada layer tersebut.")
                self.progress_bar.setValue(0)
                return

            def sort_key(k):
                try:
                    return (0, float(k))
                except ValueError:
                    return (1, k)

            matched_rows = []
            for k in sorted(area_map.keys(), key=sort_key):
                std = match_universal_class(k)
                if std:
                    matched_rows.append({
                        "code": k, "acr": std["acr"], "name": std["name"],
                        "agb": std["agb"], "agc": std["agc"], "nap": std["nap"],
                    })
                else:
                    matched_rows.append({
                        "code": k, "acr": f"KLS_{k}", "name": f"Kelas {k} (Isi Manual)",
                        "agb": 0.0, "agc": 0.0, "nap": 0.0,
                    })

            self._load_preset_classes(matched_rows, detected_areas=area_map)
            self.progress_bar.setValue(100)
            self.tabs.setCurrentIndex(1)
            QMessageBox.information(
                self, "Scan Selesai", f"Terdeteksi {len(matched_rows)} kelas unik dari '{layer.name()}'."
            )
        except Exception as exc:
            self.progress_bar.setValue(0)
            QMessageBox.critical(self, "Error Scan Layer", str(exc))

    def _run_calculation(self):
        layer = self.cmb_layer.currentLayer()
        if layer is None:
            QMessageBox.warning(self, "Layer Kosong", "Pilih layer Raster atau Vektor terlebih dahulu.")
            return

        lookup_entries = self._read_lookup_entries()
        if not lookup_entries:
            QMessageBox.warning(self, "Tabel Kosong", "Tabel kelas & faktor karbon masih kosong.")
            return

        lookup_dict = {e["code"]: e for e in lookup_entries}
        cf = self.spn_cf.value()
        include_bgb = self.chk_include_bgb.isChecked()
        include_co2e = self.chk_include_co2e.isChecked()

        try:
            self.progress_bar.setValue(10)
            area_map = (
                self._scan_raster_areas(layer)
                if isinstance(layer, QgsRasterLayer)
                else self._scan_vector_areas(layer)
            )
            self.progress_bar.setValue(70)

            results = []
            for code_key, area_ha in area_map.items():
                entry = lookup_dict.get(code_key)
                if entry is None:
                    std = match_universal_class(code_key)
                    if std:
                        entry = {
                            "code": code_key, "acr": std["acr"], "name": std["name"],
                            "agb": std["agb"],
                            "agc": std["agb"] * cf if self.chk_auto_agc.isChecked() else std["agc"],
                            "nap": std["nap"],
                        }
                    else:
                        entry = {
                            "code": code_key, "acr": "UNK", "name": f"Unmapped ({code_key})",
                            "agb": 0.0, "agc": 0.0, "nap": 0.0,
                        }

                tot_agb = area_ha * entry["agb"]
                tot_agc = area_ha * entry["agc"]
                tot_bgc = (tot_agb * entry["nap"] * cf) if include_bgb else 0.0
                tot_carbon = tot_agc + tot_bgc
                tot_co2e = (tot_carbon * CO2_TO_C_RATIO) if include_co2e else 0.0

                results.append({
                    "code": code_key, "acr": entry["acr"], "name": entry["name"],
                    "area_ha": area_ha, "mean_agb": entry["agb"], "mean_agc": entry["agc"],
                    "nap": entry["nap"], "tot_agb": tot_agb, "tot_agc": tot_agc,
                    "tot_bgc": tot_bgc, "tot_carbon": tot_carbon, "tot_co2e": tot_co2e,
                })

            def sort_key(r):
                try:
                    return (0, float(r["code"]))
                except ValueError:
                    return (1, r["code"])

            results.sort(key=sort_key)

            sum_area = sum(r["area_ha"] for r in results)
            sum_agb = sum(r["tot_agb"] for r in results)
            sum_agc = sum(r["tot_agc"] for r in results)
            sum_bgc = sum(r["tot_bgc"] for r in results)
            sum_carbon = sum(r["tot_carbon"] for r in results)
            sum_co2e = sum(r["tot_co2e"] for r in results)

            for r in results:
                r["area_pct"] = (r["area_ha"] / sum_area * 100.0) if sum_area > 0 else 0.0

            self._last_results = results
            self._last_totals = {
                "area_ha": sum_area, "tot_agb": sum_agb, "tot_agc": sum_agc,
                "tot_bgc": sum_bgc, "tot_carbon": sum_carbon, "tot_co2e": sum_co2e,
            }

            self._populate_results_tab()
            self.progress_bar.setValue(85)

            if self.chk_create_spatial.isChecked():
                if isinstance(layer, QgsRasterLayer):
                    self._create_carbon_raster(layer, results, include_bgb)
                else:
                    self._create_carbon_vector(layer, results, cf, include_bgb, include_co2e)

            self.progress_bar.setValue(100)
            self.tabs.setCurrentIndex(2)

            if self.iface:
                self.iface.messageBar().pushMessage(
                    "LULC Carbon Estimator",
                    f"Selesai! Total Luas: {sum_area:,.2f} ha | Total Karbon: {sum_carbon:,.2f} ton C",
                    level=MSG_LEVEL_SUCCESS,
                    duration=6,
                )
        except Exception as exc:
            self.progress_bar.setValue(0)
            QMessageBox.critical(self, "Error Penghitungan", str(exc))

    def _populate_results_tab(self):
        t = self._last_totals
        self.lbl_kpi_area.setText(f"Total Luas: {t['area_ha']:,.2f} ha")
        self.lbl_kpi_agb.setText(f"Total AGB: {t['tot_agb']:,.2f} ton")
        self.lbl_kpi_agc.setText(f"Total AGC: {t['tot_agc']:,.2f} ton C")
        self.lbl_kpi_bgc.setText(f"Total BGC: {t['tot_bgc']:,.2f} ton C")
        self.lbl_kpi_totc.setText(f"Total Karbon: {t['tot_carbon']:,.2f} ton C")
        self.lbl_kpi_co2e.setText(f"Ekuivalen CO₂: {t['tot_co2e']:,.2f} ton CO₂e")

        self.tbl_results.setRowCount(0)
        for r in self._last_results:
            row = self.tbl_results.rowCount()
            self.tbl_results.insertRow(row)
            vals = [
                r["code"], r["acr"], r["name"],
                f"{r['area_ha']:,.2f}", f"{r['area_pct']:.2f}%",
                f"{r['mean_agc']:,.3f}", f"{r['tot_agb']:,.2f}",
                f"{r['tot_agc']:,.2f}", f"{r['tot_bgc']:,.2f}", f"{r['tot_carbon']:,.2f}",
            ]
            for c_idx, val_str in enumerate(vals):
                item = QTableWidgetItem(val_str)
                if c_idx >= 3:
                    item.setTextAlignment(ALIGN_RIGHT | ALIGN_VCENTER)
                self.tbl_results.setItem(row, c_idx, item)

        tot_row = self.tbl_results.rowCount()
        self.tbl_results.insertRow(tot_row)
        bold_font = QFont()
        bold_font.setBold(True)
        tot_vals = [
            "-", "TOTAL", "Total Seluruh Kawasan",
            f"{t['area_ha']:,.2f}", "100.00%", "-",
            f"{t['tot_agb']:,.2f}", f"{t['tot_agc']:,.2f}",
            f"{t['tot_bgc']:,.2f}", f"{t['tot_carbon']:,.2f}",
        ]
        for c_idx, val_str in enumerate(tot_vals):
            item = QTableWidgetItem(val_str)
            item.setFont(bold_font)
            item.setBackground(QColor("#E2E8F0"))
            if c_idx >= 3:
                item.setTextAlignment(ALIGN_RIGHT | ALIGN_VCENTER)
            self.tbl_results.setItem(tot_row, c_idx, item)

    def _create_carbon_raster(self, raster_layer, results, include_bgb):
        ds = gdal.Open(raster_layer.source(), gdal.GA_ReadOnly)
        if ds is None:
            return
        try:
            band_idx = self.spn_band.value()
            band = ds.GetRasterBand(band_idx)
            if band is None:
                return
            nodata = self._get_effective_raster_nodata(raster_layer, band, band.GetNoDataValue())
            ignore_nodata = self.chk_ignore_nodata.isChecked()
            xsize, ysize = band.XSize, band.YSize

            user_nodata_vals = set()
            dp = raster_layer.dataProvider()
            if ignore_nodata and dp:
                for nd_range in dp.userNoDataValues(band_idx):
                    if nd_range.min() == nd_range.max() and math.isfinite(nd_range.min()):
                        user_nodata_vals.add(float(nd_range.min()))

            out_path = self.txt_raster_out.text().strip()
            if not out_path:
                tmp_dir = tempfile.mkdtemp(prefix="lulc_carbon_")
                safe_name = _sanitize_filename(raster_layer.name())
                out_path = os.path.join(tmp_dir, f"{safe_name}_carbon_ton_ha.tif")

            out_ds = gdal.GetDriverByName("GTiff").Create(
                out_path, xsize, ysize, 1, gdal.GDT_Float32, options=["COMPRESS=LZW", "TILED=YES"]
            )
            if out_ds is None:
                raise RuntimeError(f"Gagal membuat file output GeoTIFF di: {out_path}")

            out_ds.SetGeoTransform(ds.GetGeoTransform())
            out_ds.SetProjection(ds.GetProjection())
            out_band = out_ds.GetRasterBand(1)
            out_nodata = -9999.0
            out_band.SetNoDataValue(out_nodata)

            cf = self.spn_cf.value()
            code_to_c = {}
            for r in results:
                c_dens = r["mean_agc"] + (r["mean_agb"] * r["nap"] * cf if include_bgb else 0.0)
                try:
                    num_c = float(r["code"])
                    if math.isfinite(num_c):
                        code_to_c[num_c] = float(c_dens)
                except ValueError:
                    pass

            for y in range(0, ysize, 512):
                rows = min(512, ysize - y)
                arr = band.ReadAsArray(0, y, xsize, rows)
                if arr is None:
                    continue
                out_arr = np.full(arr.shape, out_nodata, dtype=np.float32)

                for num_code, c_val in code_to_c.items():
                    out_arr[np.isclose(arr, num_code, rtol=0.0, atol=1e-6)] = c_val

                if np.issubdtype(arr.dtype, np.floating):
                    out_arr[~np.isfinite(arr)] = out_nodata
                if ignore_nodata:
                    if nodata is not None:
                        out_arr[np.isclose(arr, nodata, rtol=0.0, atol=1e-6)] = out_nodata
                    for u_nd in user_nodata_vals:
                        out_arr[np.isclose(arr, u_nd, rtol=0.0, atol=1e-6)] = out_nodata

                out_band.WriteArray(out_arr, 0, y)

            out_band.FlushCache()
            out_ds = None
        finally:
            ds = None

        out_layer = QgsRasterLayer(out_path, f"{raster_layer.name()}_Carbon_ton_ha")
        if out_layer.isValid():
            out_dp = out_layer.dataProvider()
            if out_dp:
                out_dp.setNoDataValue(1, out_nodata)
                out_dp.setUseSourceNoDataValue(1, True)

            max_c = max(list(code_to_c.values()) + [1.0])
            shader = QgsRasterShader()
            ramp = QgsColorRampShader()
            ramp.setColorRampType(RAMP_INTERPOLATED)
            ramp.setColorRampItemList([
                QgsColorRampShader.ColorRampItem(0.0, QColor("#E0F2FE"), "0 ton C/ha (Badan Air / Non-Vegetasi)"),
                QgsColorRampShader.ColorRampItem(max_c * 0.5, QColor("#78C679"), f"{max_c * 0.5:.1f} ton C/ha"),
                QgsColorRampShader.ColorRampItem(max_c, QColor("#006837"), f"{max_c:.1f} ton C/ha"),
            ])
            shader.setRasterShaderFunction(ramp)
            out_layer.setRenderer(QgsSingleBandPseudoColorRenderer(out_layer.dataProvider(), 1, shader))
            QgsProject.instance().addMapLayer(out_layer)

    def _create_carbon_vector(self, vector_layer, results, cf, include_bgb, include_co2e):
        field_name = self.cmb_field.currentField()
        res_map = {r["code"]: r for r in results}

        geom_str = QgsWkbTypes.displayString(vector_layer.wkbType())
        crs_auth = vector_layer.crs().authid()
        uri = f"{geom_str}?crs={crs_auth}" if crs_auth else geom_str
        out_layer = QgsVectorLayer(uri, f"{vector_layer.name()}_CarbonStock", "memory")
        pr = out_layer.dataProvider()

        pr.addAttributes(list(vector_layer.fields()) + [
            QgsField("LULC_CODE", FIELD_TYPE_STRING),
            QgsField("LULC_ACR", FIELD_TYPE_STRING),
            QgsField("LULC_NAME", FIELD_TYPE_STRING),
            QgsField("AREA_HA", FIELD_TYPE_DOUBLE),
            QgsField("MEAN_AGB", FIELD_TYPE_DOUBLE),
            QgsField("MEAN_AGC", FIELD_TYPE_DOUBLE),
            QgsField("AGB_TON", FIELD_TYPE_DOUBLE),
            QgsField("AGC_TON", FIELD_TYPE_DOUBLE),
            QgsField("BGC_TON", FIELD_TYPE_DOUBLE),
            QgsField("TOT_C_TON", FIELD_TYPE_DOUBLE),
            QgsField("CO2E_TON", FIELD_TYPE_DOUBLE),
        ])
        out_layer.updateFields()

        da = QgsDistanceArea()
        da.setSourceCrs(vector_layer.crs(), QgsProject.instance().transformContext())
        da.setEllipsoid(QgsProject.instance().ellipsoid() or "WGS84")

        features = (
            vector_layer.getSelectedFeatures()
            if self.chk_selected_only.isChecked()
            else vector_layer.getFeatures()
        )
        out_feats = []
        for feat in features:
            geom = feat.geometry()
            if geom is None or geom.isEmpty():
                continue
            k = normalize_key(feat[field_name])
            info = res_map.get(k, {})
            area_ha = da.measureArea(geom) / 10000.0
            mean_agb = info.get("mean_agb", 0.0)
            mean_agc = info.get("mean_agc", 0.0)
            agb_ton = area_ha * mean_agb
            agc_ton = area_ha * mean_agc
            bgc_ton = (agb_ton * info.get("nap", 0.0) * cf) if include_bgb else 0.0
            tot_c_ton = agc_ton + bgc_ton
            co2e_ton = (tot_c_ton * CO2_TO_C_RATIO) if include_co2e else 0.0

            nf = QgsFeature(out_layer.fields())
            nf.setGeometry(geom)
            nf.setAttributes(feat.attributes() + [
                k, info.get("acr", ""), info.get("name", ""),
                round(area_ha, 4), round(mean_agb, 3), round(mean_agc, 4),
                round(agb_ton, 4), round(agc_ton, 4), round(bgc_ton, 4),
                round(tot_c_ton, 4), round(co2e_ton, 4),
            ])
            out_feats.append(nf)

        pr.addFeatures(out_feats)
        out_layer.updateExtents()
        try:
            ramp = QgsGradientColorRamp(QColor("#FFFFCC"), QColor("#006837"))
            renderer = QgsGraduatedSymbolRenderer.createRenderer(
                out_layer, "TOT_C_TON", 5, GRADUATED_QUANTILE,
                QgsSymbol.defaultSymbol(out_layer.geometryType()), ramp
            )
            out_layer.setRenderer(renderer)
        except Exception as exc:
            QgsMessageLog.logMessage(
                f"Simbologi otomatis tidak dapat diterapkan: {exc}",
                "LULC Carbon Estimator",
            )
        QgsProject.instance().addMapLayer(out_layer)

    def _export_results_csv(self):
        if not self._last_results:
            QMessageBox.warning(self, "Belum Ada Hasil", "Jalankan perhitungan terlebih dahulu.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Hasil Cadangan Karbon (CSV)", "hasil_cadangan_karbon_lulc.csv", "CSV (*.csv)"
        )
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                writer.writerow([
                    "Kode", "ACR", "Kelas_Penutup_Lahan", "Luas_ha", "Proporsi_Luas_pct",
                    "Mean_AGB_ton_ha", "Mean_AGC_ton_ha", "Total_AGB_ton",
                    "Total_AGC_tonC", "Total_BGC_tonC", "Total_Karbon_tonC", "Ekuivalen_CO2_ton"
                ])
                for r in self._last_results:
                    writer.writerow([
                        _sanitize_spreadsheet_cell(r["code"]),
                        _sanitize_spreadsheet_cell(r["acr"]),
                        _sanitize_spreadsheet_cell(r["name"]),
                        round(r["area_ha"], 4), round(r["area_pct"], 2),
                        round(r["mean_agb"], 3), round(r["mean_agc"], 4),
                        round(r["tot_agb"], 4), round(r["tot_agc"], 4),
                        round(r["tot_bgc"], 4), round(r["tot_carbon"], 4), round(r["tot_co2e"], 4),
                    ])
                t = self._last_totals
                writer.writerow([
                    "-", "TOTAL", "Total Seluruh Kawasan",
                    round(t["area_ha"], 4), 100.0, "-", "-",
                    round(t["tot_agb"], 4), round(t["tot_agc"], 4),
                    round(t["tot_bgc"], 4), round(t["tot_carbon"], 4), round(t["tot_co2e"], 4),
                ])
            QMessageBox.information(self, "Berhasil", f"Hasil berhasil diekspor ke:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Gagal Export CSV", str(exc))

    def _export_results_xlsx(self):
        if not self._last_results:
            QMessageBox.warning(self, "Belum Ada Hasil", "Jalankan perhitungan terlebih dahulu.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Hasil Cadangan Karbon (Excel)", "hasil_cadangan_karbon_lulc.xlsx", "Excel (*.xlsx)"
        )
        if not path:
            return
        try:
            import openpyxl
            from openpyxl.styles import Alignment, Font, PatternFill

            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Cadangan Karbon LULC"
            ws.append([
                "Kode", "ACR", "Kelas Penutup Lahan", "Luas (ha)", "Luas (%)",
                "Mean AGB (ton/ha)", "Mean AGC (ton/ha)", "Total AGB (ton)",
                "Total AGC (ton C)", "Total BGC (ton C)", "Total Karbon (ton C)", "Ekuivalen CO2 (ton)"
            ])
            hdr_fill = PatternFill(start_color="1B4332", end_color="1B4332", fill_type="solid")
            hdr_font = Font(color="FFFFFF", bold=True)
            for cell in ws[1]:
                cell.fill = hdr_fill
                cell.font = hdr_font
                cell.alignment = Alignment(horizontal="center")

            for r in self._last_results:
                ws.append([
                    _sanitize_spreadsheet_cell(r["code"]),
                    _sanitize_spreadsheet_cell(r["acr"]),
                    _sanitize_spreadsheet_cell(r["name"]),
                    round(r["area_ha"], 4), round(r["area_pct"], 2),
                    round(r["mean_agb"], 3), round(r["mean_agc"], 4),
                    round(r["tot_agb"], 4), round(r["tot_agc"], 4),
                    round(r["tot_bgc"], 4), round(r["tot_carbon"], 4), round(r["tot_co2e"], 4),
                ])
            t = self._last_totals
            ws.append([
                "-", "TOTAL", "Total Seluruh Kawasan",
                round(t["area_ha"], 4), 100.0, "-", "-",
                round(t["tot_agb"], 4), round(t["tot_agc"], 4),
                round(t["tot_bgc"], 4), round(t["tot_carbon"], 4), round(t["tot_co2e"], 4),
            ])
            for cell in ws[ws.max_row]:
                cell.font = Font(bold=True)
            wb.save(path)
            QMessageBox.information(self, "Berhasil", f"File Excel disimpan ke:\n{path}")
        except ImportError:
            QMessageBox.warning(self, "openpyxl Tidak Tersedia", "Gunakan 'Export Hasil ke CSV'.")
        except Exception as exc:
            QMessageBox.critical(self, "Gagal Export Excel", str(exc))