"""Lunar stability and timestep convergence in the full NASA-initialized system."""
import unittest

import numpy as np

from scripts.benchmark_physics import integrate, load_scenario
from solar_system_simulator.data.catalog import body_index


class MoonTests(unittest.TestCase):
    def test_lunar_orbit_remains_bound_and_converges(self):
        state = load_scenario().state
        earth, moon = body_index('Earth'), body_index('Moon')
        runs = [integrate(state, 90, dt) for dt in (3600., 1800., 900.)]
        relative = [run.positions[:, moon] - run.positions[:, earth] for run in runs]
        distances = np.linalg.norm(relative[0], axis=1)
        self.assertGreater(distances.min(), 3.4e8)
        self.assertLess(distances.max(), 4.3e8)
        coarse = np.linalg.norm(relative[0]-relative[2], axis=1).max()
        fine = np.linalg.norm(relative[1]-relative[2], axis=1).max()
        self.assertLess(coarse, 2e6)
        self.assertGreater(coarse/fine, 4.)
        self.assertLess(coarse/fine, 6.)
