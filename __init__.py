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


def classFactory(iface):
    """Load LULCCarbonEstimator class from file lulc_carbon_estimator."""
    from .lulc_carbon_estimator import LULCCarbonEstimator
    return LULCCarbonEstimator(iface)