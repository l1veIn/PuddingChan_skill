from pathlib import Path
import importlib.util
import numpy as np
import unittest

spec=importlib.util.spec_from_file_location("compare_native",Path(__file__).parents[1]/"scripts/compare_native.py")
audit=importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class TestFragments(unittest.TestCase):
    def test_distance_not_just_size(self):
        alpha=np.zeros((500,500),np.uint8)
        alpha[200:300,200:250]=255
        alpha[251,252:255]=255
        alpha[250,296:299]=255
        saved=alpha.copy()
        self.assertEqual(audit.distant_fragments(alpha),[
            {"pixels":3,"first_xy":[296,250],"distance":47.0}])
        np.testing.assert_array_equal(saved,alpha)
        self.assertFalse(audit.distant_fragments(np.zeros_like(alpha)))
