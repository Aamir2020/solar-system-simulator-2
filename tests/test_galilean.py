"""Resolve short moon orbits without prescribing their motion or changing the solver."""
import unittest

import numpy as np

from scripts.benchmark_physics import integrate, load_scenario
from solar_system_simulator.data.catalog import BODIES, PARENT_INDICES, body_index
from solar_system_simulator.physics.system import DEFAULT_DT, G


class GalileanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.state = load_scenario().state
        cls.jupiter = body_index('Jupiter')
        cls.moons = [body_index(name) for name in ('Io', 'Europa', 'Ganymede', 'Callisto')]

    def test_nasa_vectors_are_bound_to_jupiter_with_expected_periods(self):
        for index, target in zip(self.moons, (501, 502, 503, 504)):
            with self.subTest(body=BODIES[index].name):
                self.assertEqual(BODIES[index].horizons_id, target)
                self.assertEqual(PARENT_INDICES[index], self.jupiter)
                r = np.linalg.norm(self.state.positions[index]-self.state.positions[self.jupiter])
                v = np.linalg.norm(self.state.velocities[index]-self.state.velocities[self.jupiter])
                mu = G*(self.state.masses[index]+self.state.masses[self.jupiter])
                specific_energy = .5*v*v-mu/r
                self.assertLess(specific_energy, 0)
                semimajor = -mu/(2*specific_energy)
                period_days = 2*np.pi*np.sqrt(semimajor**3/mu)/86400
                self.assertAlmostEqual(period_days/BODIES[index].rotation_days, 1., delta=.02)

    def test_monthly_parent_relative_position_converges(self):
        runs = [integrate(self.state, 30, dt) for dt in (DEFAULT_DT, DEFAULT_DT/2, DEFAULT_DT/4)]
        relative = [run.positions[:, self.moons]-run.positions[:, self.jupiter, None] for run in runs]
        coarse = np.linalg.norm(relative[0]-relative[2], axis=2).max(axis=0)
        fine = np.linalg.norm(relative[1]-relative[2], axis=2).max(axis=0)
        for i, index in enumerate(self.moons):
            with self.subTest(body=BODIES[index].name):
                self.assertLess(coarse[i], 1e7)  # At most 10,000 km after 30 days.
                self.assertGreater(coarse[i]/fine[i], 4.)
                self.assertLess(coarse[i]/fine[i], 6.)

    def test_three_year_orbits_remain_bound_and_conserve_invariants(self):
        run = integrate(self.state, 3*365, DEFAULT_DT)
        radii = np.linalg.norm(run.positions[:, self.moons]-run.positions[:, self.jupiter, None], axis=2)
        for i, distance_km in enumerate((421800, 671100, 1070400, 1882700)):
            with self.subTest(body=BODIES[self.moons[i]].name):
                self.assertGreater(radii[:, i].min(), .95*distance_km*1000)
                self.assertLess(radii[:, i].max(), 1.05*distance_km*1000)
        self.assertLess(run.diagnostics['max_sampled_relative_energy_error'], 1e-8)
        self.assertLess(run.diagnostics['max_sampled_scaled_momentum_error'], 1e-12)
        self.assertLess(run.diagnostics['max_sampled_relative_angular_momentum_error'], 1e-12)
