# -*- coding: utf-8 -*-
"""
/***************************************************************************
 LULCCarbonEstimator
                                 A QGIS plugin
 Estimates Above-Ground Biomass (AGB) and Above-Ground Carbon (AGC) stock
 from Land Use/Land Cover (LULC) raster and vector data based on
 SNI 7645:2010 and Tosiani (2015).
                             -------------------
        begin                : 2026-12-02
        copyright            : (C) 2026 by Muhammad Parif
        email                : payip28muhammad@apps.ipb.ac.id
 ***************************************************************************/
"""

import os.path
import re
from qgis.core import QgsSettings
from qgis.PyQt.QtCore import QCoreApplication, QLocale, QTranslator
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction

from .lulc_carbon_estimator_dialog import LULCCarbonEstimatorDialog


class LULCCarbonEstimator:
    """QGIS Plugin Implementation (Qt5 & Qt6 Compatible)."""

    def __init__(self, iface):
        self.iface = iface
        self.plugin_dir = os.path.dirname(__file__)
        raw_locale = QgsSettings().value("locale/userLocale") or QLocale().name() or "en"
        safe_locale = re.sub(r"[^a-zA-Z_]", "", str(raw_locale))[:2].lower()
        locale_path = os.path.join(self.plugin_dir, "i18n", f"{safe_locale}.qm")

        self.translator = None
        if safe_locale and os.path.isfile(locale_path):
            self.translator = QTranslator()
            if self.translator.load(locale_path):
                QCoreApplication.installTranslator(self.translator)

        self.actions = []
        self.menu = self.tr("&LULC Carbon Stock Estimator")
        self.dlg = None

    def tr(self, message):
        return QCoreApplication.translate("LULCCarbonEstimator", message)

    def add_action(
        self,
        icon_path,
        text,
        callback,
        enabled_flag=True,
        add_to_menu=True,
        add_to_toolbar=True,
        status_tip=None,
        whats_this=None,
        parent=None,
    ):
        icon = QIcon(icon_path)
        action = QAction(icon, text, parent)
        action.triggered.connect(callback)
        action.setEnabled(enabled_flag)

        if status_tip is not None:
            action.setStatusTip(status_tip)
        if whats_this is not None:
            action.setWhatsThis(whats_this)

        if add_to_toolbar:
            self.iface.addToolBarIcon(action)
        if add_to_menu:
            self.iface.addPluginToMenu(self.menu, action)

        self.actions.append(action)
        return action

    def initGui(self):
        icon_path = os.path.join(self.plugin_dir, "icon.png")
        self.add_action(
            icon_path,
            text=self.tr("LULC Carbon Stock Estimator"),
            callback=self.run,
            status_tip=self.tr("Estimate AGB and AGC stocks from LULC raster or vector data"),
            parent=self.iface.mainWindow(),
        )

    def unload(self):
        for action in self.actions:
            self.iface.removePluginMenu(self.tr("&LULC Carbon Stock Estimator"), action)
            self.iface.removeToolBarIcon(action)
        if self.translator is not None:
            QCoreApplication.removeTranslator(self.translator)
            self.translator = None

    def run(self):
        if self.dlg is None:
            self.dlg = LULCCarbonEstimatorDialog(iface=self.iface, parent=self.iface.mainWindow())
        self.dlg.show()
        self.dlg.raise_()
        self.dlg.activateWindow()
