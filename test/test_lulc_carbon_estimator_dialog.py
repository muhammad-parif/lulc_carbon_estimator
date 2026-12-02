# coding=utf-8
"""Dialog test (Qt5 & Qt6 compatible).

.. note:: This program is free software; you can redistribute it and/or modify
     it under the terms of the GNU General Public License as published by
     the Free Software Foundation; either version 2 of the License, or
     (at your option) any later version.

"""

__author__ = 'payip28muhammad@apps.ipb.ac.id'
__date__ = '2026-12-02'
__copyright__ = 'Copyright 2026, Muhammad Parif'

import unittest

from lulc_carbon_estimator_dialog import LULCCarbonEstimatorDialog
from utilities import get_qgis_app

QGIS_APP = get_qgis_app()


class LULCCarbonEstimatorDialogTest(unittest.TestCase):
    """Test dialog initialization and controls."""

    def setUp(self):
        """Runs before each test."""
        self.dialog = LULCCarbonEstimatorDialog(None)

    def tearDown(self):
        """Runs after each test."""
        self.dialog.close()
        self.dialog = None

    def test_dialog_widgets_exist(self):
        """Test core UI widgets and default lookup table load properly."""
        self.assertIsNotNone(self.dialog.btn_calculate)
        self.assertIsNotNone(self.dialog.btn_close)
        self.assertEqual(self.dialog.tabs.count(), 3)
        self.assertEqual(self.dialog.tbl_lookup.rowCount(), 23)

    def test_dialog_close(self):
        """Test we can click Tutup (close) button."""
        self.dialog.show()
        self.dialog.btn_close.click()
        self.assertFalse(self.dialog.isVisible())


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(LULCCarbonEstimatorDialogTest)
    runner = unittest.TextTestRunner(verbosity=2)
    runner.run(suite)
