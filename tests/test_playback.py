"""Playback telemetry includes step waiting time and discards stale measurements."""
from types import SimpleNamespace
import unittest

from solar_system_simulator.physics.runner import PlaybackMeter
from solar_system_simulator.rendering.playback import format_rate, playback_status


class PlaybackTests(unittest.TestCase):
    def test_rate_includes_time_waiting_for_fractional_steps(self):
        meter = PlaybackMeter()
        meter.reset(0, 10.)
        # Six ten-minute steps per real second, even though each step takes milliseconds.
        for i in range(1, 6):
            self.assertEqual(meter.sample(i*600, 10+i/6), 0.)
        self.assertEqual(meter.sample(3600, 11.), 3600.)
        self.assertEqual(meter.sample(4200, 11.2), 3600.)
        self.assertEqual(meter.sample(5400, 12.), 1800.)

    def test_reset_excludes_pause_and_previous_speed(self):
        meter = PlaybackMeter()
        meter.reset(0, 0.)
        self.assertEqual(meter.sample(3600, 1.), 3600.)
        meter.reset(3600, 100.)
        self.assertEqual(meter.sample(4200, 100.1), 0.)
        self.assertEqual(meter.sample(7200, 101.), 3600.)

    def test_status_handles_warmup_stale_samples_and_capacity(self):
        snap = SimpleNamespace(published=10., achieved_rate=3600.)
        self.assertEqual(playback_status(snap, 3600., 9., 10.1), 'Actual 1 h/s · Target 1 h/s')
        self.assertIn('Below target', playback_status(snap, 86400., 9., 10.1))
        self.assertIn('Measuring', playback_status(snap, 3600., 11., 11.1))
        self.assertIn('Waiting for physics', playback_status(snap, 3600., 9., 13.))
        snap.achieved_rate = 0.
        self.assertIn('Measuring', playback_status(snap, 3600., 9., 10.1))
        self.assertIn('Measuring', playback_status(None, 3600., 9., 10.1))

    def test_rate_units_cover_available_speeds(self):
        for rate, expected in ((1, '1 s/s'), (120, '2 min/s'), (3600, '1 h/s'),
                               (86400, '1 d/s'), (365.25*86400, '1 yr/s')):
            self.assertEqual(format_rate(rate), expected)
