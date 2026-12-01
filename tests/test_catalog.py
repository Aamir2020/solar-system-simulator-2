"""Data-driven body catalog and renderer-capacity invariants."""
import unittest

import numpy as np

from solar_system_simulator.data.catalog import (
    BODIES,
    BODY_INDEX,
    BODY_TEXTURE_NAMES,
    PARENT_INDICES,
    PHOTOMETRIC_REFERENCE_INDEX,
    PRIMARY_LIGHT_INDEX,
)
from solar_system_simulator.rendering.renderer import (
    MAX_SHADOW_OCCLUDERS,
    select_shadow_occluders,
)


class CatalogTests(unittest.TestCase):
    def test_catalog_owns_physics_nasa_relationship_and_render_metadata(self):
        self.assertEqual(len(BODY_INDEX), len(BODIES))
        self.assertTrue(BODIES[PRIMARY_LIGHT_INDEX].emissive)
        self.assertTrue(BODIES[PHOTOMETRIC_REFERENCE_INDEX].photometric_reference)
        self.assertGreaterEqual(MAX_SHADOW_OCCLUDERS, 32)
        for index, body in enumerate(BODIES):
            with self.subTest(body=body.name):
                self.assertGreater(body.horizons_id, 0)
                self.assertGreater(body.mass, 0)
                self.assertGreater(body.radius, 0)
                self.assertGreater(abs(body.rotation_days), 0)
                self.assertIn(body.texture, BODY_TEXTURE_NAMES)
                parent = PARENT_INDICES[index]
                self.assertEqual(None if parent is None else BODIES[parent].name, body.parent)
                if body.rings is not None:
                    self.assertLess(body.rings.inner_radius, body.rings.outer_radius)
                    self.assertIn(body.rings.texture, BODY_TEXTURE_NAMES)

    def test_shadow_selection_scales_past_the_original_eight_body_limit(self):
        count = 24
        centers = np.column_stack((np.arange(count, dtype=float),
                                   np.zeros((count, 2))))
        radii = np.linspace(1., 3., count)
        emissive = np.zeros(count, dtype=bool)
        emissive[0] = True
        selected = select_shadow_occluders(
            1, centers, radii, emissive, limit=16)
        self.assertEqual(len(selected), 16)
        self.assertNotIn(0, selected)
        self.assertNotIn(1, selected)
        with_target = select_shadow_occluders(
            1, centers, radii, emissive, include_target=True, limit=16)
        self.assertIn(1, with_target)


if __name__ == '__main__':
    unittest.main()
