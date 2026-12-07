"""Full-system convergence and conservation on genuine NASA initial vectors."""
import unittest
from itertools import pairwise

from scripts.benchmark_physics import benchmark, load_scenario
from solar_system_simulator.data.catalog import AU, BODIES, body_index
from solar_system_simulator.physics.system import DEFAULT_DT


class SolarSystemAccuracyTests(unittest.TestCase):
    def test_pluto_nasa_state_is_distant_and_inclined(self):
        import numpy as np
        state = self.scenario.state
        index, sun = body_index('Pluto'), body_index('Sun')
        position = state.positions[index]-state.positions[sun]
        velocity = state.velocities[index]-state.velocities[sun]
        distance = np.linalg.norm(position)/AU
        self.assertGreater(distance, 29.)
        self.assertLess(distance, 50.)
        momentum = np.cross(position, velocity)
        inclination = np.degrees(np.arccos(momentum[2]/np.linalg.norm(momentum)))
        self.assertGreater(inclination, 16.)
        self.assertLess(inclination, 18.)
        self.assertEqual(BODIES[index].horizons_id, 999)

    def test_ceres_nasa_state_is_in_the_main_belt(self):
        import numpy as np
        state = self.scenario.state
        index = body_index('Ceres')
        distance = np.linalg.norm(state.positions[index]-state.positions[body_index('Sun')])/AU
        self.assertGreater(distance, 2.5)
        self.assertLess(distance, 3.1)
        self.assertGreater(abs(state.positions[index, 2]), .1*AU)
        self.assertEqual(BODIES[index].horizons_id, 2000001)

    @classmethod
    def setUpClass(cls):
        cls.scenario = load_scenario()
        # Io's short period makes orbital phase the limiting error; compare over
        # 90 days before large accumulated phase errors obscure convergence order.
        cls.report = benchmark(cls.scenario, days=90)

    def test_nasa_initial_state_retains_inclined_orbits(self):
        state = self.scenario.state
        self.assertEqual(state.positions.shape, (len(BODIES), 3))
        self.assertEqual(state.velocities.shape, (len(BODIES), 3))
        self.assertGreater(abs(state.positions[1, 2]), .01*AU)
        self.assertGreater(abs(state.velocities[1, 2]), 100.)

    def test_full_system_position_errors_show_second_order_convergence(self):
        trials = self.report['timesteps']
        reference_dt = self.report['reference']['dt_seconds']
        for coarse, fine in pairwise(trials):
            observed = (coarse['max_sampled_heliocentric_position_error_km'] /
                        fine['max_sampled_heliocentric_position_error_km'])
            expected = ((coarse['dt_seconds']**2 - reference_dt**2) /
                        (fine['dt_seconds']**2 - reference_dt**2))
            self.assertLess(abs(observed/expected - 1), .15)

    def test_default_limits_position_and_energy_error_over_ninety_days(self):
        default = next(row for row in self.report['timesteps'] if row['dt_seconds'] == DEFAULT_DT)
        self.assertLess(default['max_sampled_heliocentric_position_error_km'], 30000.)
        self.assertLess(default['max_sampled_relative_energy_error'], 1e-8)
        reference_difference = self.report['reference_check']
        self.assertLess(reference_difference['max_sampled_heliocentric_position_error_km'],
                        .3*default['max_sampled_heliocentric_position_error_km'])

    def test_full_system_momentum_and_angular_momentum_are_conserved(self):
        for trial in self.report['timesteps']:
            with self.subTest(dt=trial['dt_seconds']):
                self.assertLess(trial['max_sampled_scaled_momentum_error'], 1e-12)
                self.assertLess(trial['max_sampled_relative_angular_momentum_error'], 1e-12)
                self.assertLess(trial['max_sampled_relative_energy_error'], 1e-5)
