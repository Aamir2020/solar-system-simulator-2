"""Pluto–Charon binary stability in the complete NASA-initialized system."""
import unittest

import numpy as np

from scripts.benchmark_physics import integrate, load_scenario
from solar_system_simulator.data.catalog import BODIES, PARENT_INDICES, body_index
from solar_system_simulator.physics.system import DEFAULT_DT


class CharonTests(unittest.TestCase):
    def test_binary_remains_bound_and_converges_at_supported_small_steps(self):
        state = load_scenario().state
        pluto, charon = body_index('Pluto'), body_index('Charon')
        self.assertEqual(BODIES[charon].horizons_id, 901)
        self.assertEqual(PARENT_INDICES[charon], pluto)
        runs = [integrate(state, 90, dt) for dt in (DEFAULT_DT, DEFAULT_DT/2, DEFAULT_DT/4)]
        relative = [run.positions[:, charon]-run.positions[:, pluto] for run in runs]
        distances = np.linalg.norm(relative[0], axis=1)
        self.assertGreater(distances.min(), 1.94e7)
        self.assertLess(distances.max(), 1.98e7)
        coarse = np.linalg.norm(relative[0]-relative[2], axis=1).max()
        fine = np.linalg.norm(relative[1]-relative[2], axis=1).max()
        self.assertLess(coarse, 1e6)
        self.assertGreater(coarse/fine, 4.)
        self.assertLess(coarse/fine, 6.)
        # Pluto moves around a shared center of mass outside its own surface.
        offset = distances * state.masses[charon]/(state.masses[pluto]+state.masses[charon])
        self.assertTrue(np.all(offset > BODIES[pluto].radius))
