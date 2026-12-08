"""Opt-in real Qt/ModernGL integration smoke check (run under a desktop or Xvfb)."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep
import unittest
from unittest.mock import patch


@unittest.skipUnless(os.environ.get('ORBITAL_DESKTOP_TESTS') == '1',
                     'Set ORBITAL_DESKTOP_TESTS=1 on a host with Qt, ModernGL and a display')
class DesktopTests(unittest.TestCase):
    def test_window_render_resize_selection_and_single_step(self):
        from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QSettings, Qt
        from PySide6.QtGui import QColor, QFont, QImage, QMouseEvent, QPaintEngine, QPainter, QSurfaceFormat, QWheelEvent
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication
        from solar_system_simulator.ui.window import MainWindow
        from solar_system_simulator.theme import COLORS
        from solar_system_simulator.data.catalog import AU, BODIES
        from solar_system_simulator.physics.system import DEFAULT_DT
        from scripts.benchmark_physics import load_scenario
        from solar_system_simulator.data.horizons import HorizonsError
        def wait_until(predicate):
            deadline = monotonic() + 5
            while not predicate() and monotonic() < deadline:
                QTest.qWait(10)
                sleep(.005)  # Let the physics worker run even on slow software renderers.
            self.assertTrue(predicate(), 'Desktop state did not update before the timeout')
        with TemporaryDirectory() as directory:
            QSettings.setDefaultFormat(QSettings.Format.IniFormat)
            QSettings.setPath(QSettings.Format.IniFormat,QSettings.Scope.UserScope,directory)
            fmt=QSurfaceFormat()
            fmt.setVersion(3,3)
            fmt.setProfile(QSurfaceFormat.OpenGLContextProfile.CoreProfile)
            fmt.setSamples(4)
            QSurfaceFormat.setDefaultFormat(fmt)
            app=QApplication.instance() or QApplication([])
            window=MainWindow()
            try:
                window.show()
                QTest.qWait(500)
                self.assertEqual(window.windowTitle(), 'Solar System Simulator')
                self.assertFalse(window.windowIcon().isNull())
                self.assertIsNone(window.view.error)
                self.assertIsNotNone(window.view.ctx)
                self.assertIsNone(window.scenario)
                self.assertIsNone(window.view.snapshot)
                self.assertFalse(window.play_button.isEnabled())
                self.assertFalse(window.system_button.isEnabled())
                self.assertEqual(window.timestep.currentData(), DEFAULT_DT)
                self.assertEqual(window.runner.dt, DEFAULT_DT)
                self.assertEqual(window.speed.currentData(), 3600.)
                self.assertEqual(window.runner.rate, 3600.)
                self.assertFalse(window.slower_action.isEnabled())
                window.faster_action.trigger()
                self.assertEqual(window.runner.rate, 21600.)
                self.assertEqual(window.runner.dt, DEFAULT_DT)
                window.slower_action.trigger()
                self.assertEqual(window.runner.rate, 3600.)
                window._change_speed(-1)
                self.assertEqual(window.runner.rate, 3600.)
                window.speed.setCurrentIndex(window.speed.count()-1)
                self.assertFalse(window.faster_action.isEnabled())
                window._change_speed(1)
                self.assertEqual(window.speed.currentIndex(), window.speed.count()-1)
                window.speed.setCurrentIndex(0)
                window._toggle_play()
                window._step()
                window._restart()
                self.assertTrue(window.view.paused)
                self.assertIsNone(window.runner.latest())
                # Failed initial loading must not enable playback or supply fake state.
                with patch('solar_system_simulator.ui.window.HorizonsClient.load',
                           side_effect=HorizonsError('Test connection failure')), \
                     patch('solar_system_simulator.ui.window.QMessageBox.warning') as warning:
                    window.load_button.click()
                    wait_until(lambda: warning.called)
                self.assertIsNone(window.scenario)
                self.assertIsNone(window.runner.state)
                self.assertFalse(window.play_button.isEnabled())
                # The real loader path receives a fixture only inside this network-free test.
                scenario = load_scenario()
                with patch('solar_system_simulator.ui.window.HorizonsClient.load', return_value=scenario):
                    window.load_button.click()
                    wait_until(lambda: window.scenario is scenario)
                wait_until(lambda: window.view.snapshot is not None)
                self.assertEqual(window.view.snapshot.positions.shape, (len(BODIES), 3))
                self.assertGreater(abs(window.view.snapshot.positions[1, 2]), 1e6)
                window._update_inspector()
                self.assertEqual(window.metrics['Z · barycentric'].text(),
                                 f'{scenario.state.positions[0, 2]/AU:+,.6f} AU')
                import numpy as np
                from solar_system_simulator.data.catalog import body_index
                from solar_system_simulator.rendering.camera import Camera
                for moon_name, parent_name in (('Moon', 'Earth'), ('Charon', 'Pluto'),
                                              ('Io', 'Jupiter'), ('Europa', 'Jupiter'),
                                              ('Ganymede', 'Jupiter'), ('Callisto', 'Jupiter')):
                    moon, parent = body_index(moon_name), body_index(parent_name)
                    moon_item, parent_item = window.body_items[moon], window.body_items[parent]
                    self.assertIs(moon_item.parent(), parent_item)
                    parent_item.setExpanded(False)
                    window.search.setText(moon_name)
                    self.assertFalse(moon_item.isHidden())
                    self.assertFalse(parent_item.isHidden())
                    self.assertTrue(parent_item.isExpanded())
                    self.assertTrue(window.body_items[body_index('Mars')].isHidden())
                    window.body_list.setCurrentItem(moon_item)
                    self.assertEqual(window.view.selection, moon)
                    self.assertEqual(window.metrics['Parent'].text(), parent_name)
                    relative = scenario.state.positions[moon]-scenario.state.positions[parent]
                    velocity = scenario.state.velocities[moon]-scenario.state.velocities[parent]
                    self.assertEqual(window.metrics['Distance from parent'].text(),
                                     f'{np.linalg.norm(relative)/1000:,.0f} km')
                    self.assertEqual(window.metrics['Speed relative to parent'].text(),
                                     f'{np.linalg.norm(velocity)/1000:,.3f} km/s')
                    window.body_list.itemDoubleClicked.emit(moon_item, 0)
                    self.assertEqual(window.view.selection, moon)
                    window.search.setText(parent_name)
                    self.assertFalse(moon_item.isHidden())
                    for width, height in ((1200, 700), (400, 900)):
                        with patch.object(window.view, 'width', return_value=width), \
                             patch.object(window.view, 'height', return_value=height):
                            window.system_button.click()
                        self.assertEqual(window.view.selection, parent)
                        self.assertTrue(window.view.follow)
                        framed = Camera()
                        framed.center = window.view.camera.target_center.copy()
                        framed.span = window.view.camera.target_span
                        members = [parent] + [i for i, b in enumerate(BODIES) if b.parent == parent_name]
                        screen, depth = framed.project(window.view.positions[members], width, height)
                        self.assertTrue(np.all(depth > 0))
                        self.assertTrue(np.all(screen > 0))
                        self.assertTrue(np.all(screen < [width, height]))
                    # Picking a filtered-out body reveals it and its parent in the explorer.
                    window.search.setText('Mars')
                    window.view.focus_body(moon)
                    self.assertEqual(window.search.text(), '')
                    self.assertIs(window.body_list.currentItem(), moon_item)
                window.view.set_selection(None)
                window._select_from_view(None)
                self.assertIsNone(window.body_list.currentItem())
                self.assertFalse(window.system_button.isEnabled())
                self.assertTrue(all(metric.text() == '—' for metric in window.metrics.values()))
                window.body_list.setCurrentItem(window.body_items[0])
                self.assertEqual(window.metrics['Parent'].text(), '—')
                self.assertEqual(window.metrics['Speed relative to parent'].text(), '—')
                self.assertTrue(window.play_button.isEnabled())
                with patch('solar_system_simulator.ui.window.HorizonsClient.load',
                           side_effect=HorizonsError('Test reload failure')), \
                     patch('solar_system_simulator.ui.window.QMessageBox.warning') as warning:
                    window.load_button.click()
                    wait_until(lambda: warning.called)
                self.assertIs(window.scenario, scenario)
                self.assertTrue(window.play_button.isEnabled())
                self.assertIsNotNone(window.view.snapshot)
                self.assertTrue(window.view.frames > 0 or window.view.fps > 0)
                window.resize(1200,760)
                QTest.qWait(100)
                image=window.view.grabFramebuffer()
                self.assertFalse(image.isNull())
                rgba = image.convertToFormat(QImage.Format.Format_RGBA8888)
                self.assertEqual(min(bytes(rgba.constBits())[3::4]), 255,
                                 'Translucent scene effects must not make the Qt viewport transparent')
                output=Path(directory)/'viewport.png'
                self.assertTrue(image.save(str(output)))
                self.assertGreater(output.stat().st_size,1000)
                self.assertEqual(window.view.text_overlay.paint_engine_type, QPaintEngine.Type.Raster)
                self.assertEqual(window.view.text_overlay.geometry(), window.view.rect())
                self.assertTrue(window.view.text_overlay.testAttribute(
                    Qt.WidgetAttribute.WA_TransparentForMouseEvents))
                # Compare exported header glyphs with independent raster text on the GL scene.
                scene = window.view.grabFramebuffer()
                composed = window.view.capture_image()
                reference = scene.copy()
                reference.setDevicePixelRatio(composed.devicePixelRatio())
                reference.setDotsPerMeterX(composed.dotsPerMeterX())
                reference.setDotsPerMeterY(composed.dotsPerMeterY())
                painter = QPainter(reference)
                painter.setFont(QFont('Sans Serif', 9))
                painter.setPen(QColor(COLORS['muted']))
                painter.drawText(22, 30, 'SOLAR SYSTEM SIMULATOR')
                painter.end()
                ratio = composed.devicePixelRatio()
                header = QRect(round(20*ratio), round(14*ratio), round(280*ratio), round(20*ratio))
                self.assertEqual(composed.copy(header), reference.copy(header))
                self.assertNotEqual(composed.copy(header), scene.copy(header))
                # Exercise the hover callback that exposed the native None refcount crash.
                for i in range(1000):
                    point = QPointF(30 + i % 200, 50 + i % 150)
                    event = QMouseEvent(
                        QEvent.Type.MouseMove, point, point,
                        Qt.MouseButton.NoButton, Qt.MouseButton.NoButton,
                        Qt.KeyboardModifier.NoModifier,
                    )
                    app.sendEvent(window.view, event)
                QTest.qWait(50)
                self.assertIsNone(window.view.error)
                # At system scale, crowded inner names hide together, except the priority.
                window.view.camera.span = window.view.camera.target_span = 2000*AU
                window.view.set_selection(None)
                wait_until(lambda: window.view._visible_labels == {0})
                self.assertEqual(window.view._visible_labels, {0})
                window.body_list.setCurrentItem(window.body_items[3])
                self.assertEqual(window.view.selection,3)
                wait_until(lambda: window.view._visible_labels == {3})
                self.assertEqual(window.view._visible_labels, {3})
                window._focus_selection()
                self.assertTrue(window.view.follow)
                self.assertEqual(window.view.snapshot.elapsed,0)
                window._step()
                wait_until(lambda: window.view.snapshot.elapsed == DEFAULT_DT)
                self.assertEqual(window.view.snapshot.elapsed,DEFAULT_DT)
                window._restart()
                wait_until(lambda: window.view.snapshot.elapsed == 0)
                self.assertEqual(window.view.snapshot.elapsed,0)
                self.assertIsNone(window.view.error)
                # Play follows the selected planet without requiring the Follow button.
                window.view.set_follow(False)
                window.play_button.click()
                self.assertTrue(window.view.follow)
                self.assertTrue(window.follow_button.isChecked())
                wait_until(lambda: window.view.snapshot.elapsed > 0)
                self.assertGreater(window.view.snapshot.elapsed, 0)
                # Wheel and trackpad zoom must keep a moving, followed body centered.
                import numpy as np
                for pixels, angle in ((0, 120), (0, -120), (12, 0), (-12, 0)):
                    camera = window.view.camera
                    before_span = camera.span
                    before_center = camera.center.copy()
                    point = QPointF(80, 120)  # Deliberately away from the body.
                    wheel = QWheelEvent(
                        point, point, QPoint(0, pixels), QPoint(0, angle),
                        Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                        Qt.ScrollPhase.ScrollUpdate, False,
                    )
                    app.sendEvent(window.view, wheel)
                    self.assertEqual(camera.span, before_span)
                    np.testing.assert_array_equal(camera.center, before_center)
                    wait_until(lambda: camera.span != before_span)
                    screen = camera.to_screen(window.view.positions[3],
                                              window.view.width(), window.view.height())
                    np.testing.assert_allclose(screen,
                        [window.view.width()/2, window.view.height()/2], atol=1e-8)
                # Orbiting keeps a moving target selected; panning releases following.
                def drag(button, modifiers=Qt.KeyboardModifier.NoModifier):
                    start, end = QPointF(200, 180), QPointF(280, 220)
                    for kind, point, buttons in (
                        (QEvent.Type.MouseButtonPress, start, button),
                        (QEvent.Type.MouseMove, end, button),
                        (QEvent.Type.MouseButtonRelease, end, Qt.MouseButton.NoButton),
                    ):
                        event = QMouseEvent(kind, point, point, button, buttons, modifiers)
                        app.sendEvent(window.view, event)
                yaw = window.view.camera.yaw
                drag(Qt.MouseButton.LeftButton)
                self.assertNotEqual(window.view.camera.yaw, yaw)
                self.assertTrue(window.view.follow)
                QTest.qWait(30)
                np.testing.assert_array_equal(window.view.camera.center, window.view.positions[3])
                drag(Qt.MouseButton.MiddleButton)
                self.assertFalse(window.view.follow)
                window.view.preset('Top-down view')
                self.assertAlmostEqual(window.view.camera.pitch, np.pi/2)
                window.view.preset('3D view')
                self.assertLess(window.view.camera.pitch, np.pi/2)
                # Whole-system framing includes Pluto, including a narrow viewport.
                from solar_system_simulator.rendering.camera import Camera
                for width, height in ((1200, 700), (400, 900)):
                    with patch.object(window.view, 'width', return_value=width), \
                         patch.object(window.view, 'height', return_value=height):
                        window.view.preset('Whole system')
                    framed = Camera()
                    framed.center = window.view.camera.target_center.copy()
                    framed.span = window.view.camera.target_span
                    screen, depth = framed.project(window.view.positions, width, height)
                    self.assertTrue(np.all(depth > 0))
                    self.assertTrue(np.all(screen > 0))
                    self.assertTrue(np.all(screen < [width, height]))
                window.sky_slider.setValue(70)
                self.assertEqual(window.view.sky_brightness, .7)
                self.assertTrue(window.toggles['auto_exposure'].isChecked())
                window.exposure_slider.setValue(15)
                self.assertEqual(window.view.exposure_compensation, 1.5)
                self.assertIn('+1.5 EV', window.exposure_label.text())
                self.assertEqual(window.visibility_choice.currentData(), 'enhanced')
                self.assertFalse(window.view.effective_physical)
                window.visibility_choice.setCurrentIndex(
                    window.visibility_choice.findData('realistic'))
                self.assertEqual(window.view.visibility, 'realistic')
                self.assertTrue(window.view.effective_physical)
                self.assertFalse(window.toggles['physical'].isEnabled())
                window.visibility_choice.setCurrentIndex(
                    window.visibility_choice.findData('enhanced'))
                self.assertEqual(window.view.visibility, 'enhanced')
                self.assertFalse(window.view.effective_physical)
                self.assertTrue(window.toggles['physical'].isEnabled())
                self.assertIsNone(window.view.error)
                window.view.set_follow(False)
                window.body_list.setCurrentItem(window.body_items[4])
                self.assertEqual(window.view.selection, 4)
                self.assertTrue(window.view.follow)
                QTest.qWait(50)
                import numpy as np
                np.testing.assert_array_equal(window.view.camera.target_center, window.view.positions[4])
                # Viewport clicks also retarget following, and empty-space clicks release it.
                window.view.set_follow(False)
                window.view.set_selection(2)
                window._select_from_view(2)
                self.assertTrue(window.view.follow)
                window.view.set_selection(None)
                window._select_from_view(None)
                self.assertFalse(window.view.follow)
                window.play_button.click()
                window.speed.setCurrentIndex(window.speed.findData(21600.))
                self.assertEqual(window.runner.dt, DEFAULT_DT)
            finally:
                window.close()
                app.processEvents()
            self.assertFalse(window.runner.thread.is_alive())
            # Restore the stored rate into both the control and the actual worker.
            self.assertEqual(float(window.settings.value('simulation/playback_rate')), 21600.)
            reopened = MainWindow()
            try:
                self.assertEqual(reopened.speed.currentData(), 21600.)
                self.assertEqual(reopened.runner.rate, 21600.)
                self.assertEqual(reopened.runner.dt, DEFAULT_DT)
                self.assertTrue(reopened.view.paused)
                for invalid in ('invalid', -1, 12345):
                    reopened.settings.setValue('simulation/playback_rate', invalid)
                    reopened._restore_settings()
                    self.assertEqual(reopened.runner.rate, 3600.)
            finally:
                reopened.close()
