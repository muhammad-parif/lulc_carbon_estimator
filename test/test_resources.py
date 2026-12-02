# coding=utf-8
"""Resources test.

.. note:: This program is free software; you can redistribute it and/or modify
     it under the terms of the GNU General Public License as published by
     the Free Software Foundation; either version 2 of the License, or
     (at your option) any later version.

"""

__author__ = 'payip28muhammad@apps.ipb.ac.id'
__date__ = '2026-12-02'
__copyright__ = 'Copyright 2026, Muhammad Parif'

import os
import unittest

from qgis.PyQt.QtGui import QIcon


class LULCCarbonEstimatorResourcesTest(unittest.TestCase):
    """Test plugin icon asset exists and loads."""

    def test_icon_png(self):
        """Test plugin icon.png loads properly."""
        plugin_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
        icon_path = os.path.join(plugin_dir, "icon.png")
        self.assertTrue(os.path.isfile(icon_path))
        icon = QIcon(icon_path)
        self.assertFalse(icon.isNull())


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(LULCCarbonEstimatorResourcesTest)
    runner = unittest.TextTestRunner(verbosity=2)
    runner.run(suite)
