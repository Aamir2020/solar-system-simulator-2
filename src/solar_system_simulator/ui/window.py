from datetime import datetime
from importlib.resources import files
import json
from pathlib import Path
from queue import Empty, Queue
from threading import Event, Thread
from time import monotonic

import numpy as np
from PySide6.QtCore import QByteArray, QDate, QDateTime, QSettings, QSize, QStandardPaths, Qt, QTime, QTimer
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDateTimeEdit, QFileDialog, QFrame, QHBoxLayout, QLabel,
    QLineEdit, QTreeWidget, QTreeWidgetItem, QMainWindow, QMessageBox, QProgressBar,
    QPushButton, QScrollArea, QSlider, QSplitter, QVBoxLayout, QWidget,
)

from .. import APP_NAME
from ..data.catalog import AU, BODIES, DAY, PARENT_INDICES, PRIMARY_LIGHT_INDEX
from ..data.horizons import Cancelled, HorizonsClient, HorizonsError
from ..physics.runner import SimulationRunner
from ..physics.system import DEFAULT_DT
from ..rendering.viewport import Viewport
from .style import STYLE
from .icons import application_icon, body_icon


def label(text, name=None):
    widget = QLabel(text)
    if name:
        widget.setObjectName(name)
    widget.setWordWrap(True)
    return widget


def button(text, callback, tooltip=None):
    widget = QPushButton(text)
    widget.clicked.connect(callback)
    if tooltip:
        widget.setToolTip(tooltip)
    return widget


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(application_icon())
        self.setMinimumSize(980, 660)
        self.resize(1440, 900)
        self.setStyleSheet(STYLE)
        self.settings = QSettings('Aamir2020', 'SolarSystemSimulator2')
        self.scenario = None
        self.runner = SimulationRunner()
        self.view = Viewport()
        self.loading_thread = None
        self.load_cancel = Event()
        self.load_messages = Queue()
        self.load_token = 0
        self.last_inspector = 0
        self.setCentralWidget(self._build())
        self._menus()
        self.view.selected.connect(self._select_from_view)
        self.view.followed.connect(self._follow_changed)
        self.view.graphics_error.connect(self._graphics_error)
        self.body_list.setCurrentItem(self.body_items[PRIMARY_LIGHT_INDEX])
        self._restore_settings()
        self._configure()
        self._show_source()
        self._set_data_controls(False)
        self.statusBar().showMessage('Choose an initial date and load NASA data to begin.')
        self.timer = QTimer(self)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self._tick)
        self.timer.start()

    def _build(self):
        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(0,0,0,0)
        layout.setSpacing(0)
        header = QWidget()
        header.setObjectName('header')
        row = QHBoxLayout(header)
        row.setContentsMargins(24,18,24,18)
        icon_label = QLabel()
        icon_label.setPixmap(self.windowIcon().pixmap(QSize(40,40)))
        icon_label.setFixedSize(44,44)
        icon_label.setAccessibleName('Solar System Simulator icon')
        row.addWidget(icon_label)
        title = label(APP_NAME, 'brand')
        title.setWordWrap(False)
        row.addWidget(title)
        row.addStretch()
        self.pause_badge = label('● PAUSED', 'eyebrow')
        row.addWidget(self.pause_badge)
        row.addSpacing(18)
        row.addWidget(button('Help  ?', self._help))
        layout.addWidget(header)
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.addWidget(self._body_panel())
        self.splitter.addWidget(self.view)
        self.inspector = self._inspector_panel()
        self.splitter.addWidget(self.inspector)
        self.splitter.setStretchFactor(1,1)
        self.splitter.setSizes([205,940,285])
        layout.addWidget(self.splitter,1)
        layout.addWidget(self._transport())
        return root

    def _body_panel(self):
        panel = QFrame()
        panel.setObjectName('panel')
        panel.setMinimumWidth(160)
        panel.setMaximumWidth(270)
        column = QVBoxLayout(panel)
        column.setContentsMargins(16,22,16,18)
        column.addWidget(label('EXPLORER', 'eyebrow'))
        self.search = QLineEdit()
        self.search.setPlaceholderText('Find a body…')
        self.search.setAccessibleName('Search celestial bodies')
        self.search.textChanged.connect(self._filter_bodies)
        column.addWidget(self.search)
        self.body_list = QTreeWidget()
        self.body_list.setHeaderHidden(True)
        self.body_list.setIndentation(16)
        self.body_list.setExpandsOnDoubleClick(False)
        self.body_list.setAccessibleName('Celestial bodies')
        self.body_list.setIconSize(QSize(32,32))
        self.body_items = []
        for index, body in enumerate(BODIES):
            item = QTreeWidgetItem([body.name])
            item.setIcon(0, body_icon(body))
            item.setData(0, Qt.ItemDataRole.UserRole, index)
            item.setToolTip(0, f'{body.category.title()}' + (f' · Orbits {body.parent}' if body.parent else ''))
            self.body_items.append(item)
        for index, body in enumerate(BODIES):
            parent = PARENT_INDICES[index]
            if body.category == 'moon' and parent is not None:
                self.body_items[parent].addChild(self.body_items[index])
            else:
                self.body_list.addTopLevelItem(self.body_items[index])
        self.body_list.expandAll()
        self.body_list.currentItemChanged.connect(self._select_from_list)
        self.body_list.itemDoubleClicked.connect(
            lambda item, _: self.view.focus_body(item.data(0, Qt.ItemDataRole.UserRole)))
        column.addWidget(self.body_list,1)
        column.addWidget(label('CAMERA', 'eyebrow'))
        self.camera_choice = QComboBox()
        self.camera_choice.addItems(['Inner system','Outer system','Whole system','Selected',
                                     'Top-down view','3D view'])
        self.camera_choice.activated.connect(lambda _: self.view.preset(self.camera_choice.currentText()))
        self.camera_choice.setAccessibleName('Camera preset')
        column.addWidget(self.camera_choice)
        self.follow_button = button('Follow selected', self._toggle_follow,
                                    'Keep the camera centered on the selected body (F)')
        self.follow_button.setCheckable(True)
        column.addWidget(self.follow_button)
        self.system_button = button('View system', self.view.focus_system,
                                    'Frame the selected planet and its moons; a moon opens its parent system')
        column.addWidget(self.system_button)
        column.addWidget(button('Reset camera  H', lambda: self.view.preset('Inner system')))
        column.addSpacing(14)
        column.addWidget(label('Scroll to zoom · Drag to orbit\nShift-drag or middle drag to pan\nDouble click to follow', 'muted'))
        return panel

    def _inspector_panel(self):
        panel = QFrame()
        panel.setObjectName('panel')
        panel.setMinimumWidth(235)
        panel.setMaximumWidth(340)
        outer = QVBoxLayout(panel)
        outer.setContentsMargins(0,0,0,0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        column = QVBoxLayout(inner)
        column.setContentsMargins(22,22,22,18)
        column.setSpacing(12)
        column.addWidget(label('BODY INSPECTOR', 'eyebrow'))
        self.body_name = label(BODIES[PRIMARY_LIGHT_INDEX].name, 'title')
        column.addWidget(self.body_name)
        self.metrics = {}
        for key in ('Mass','Radius','Parent','Distance from parent','Speed relative to parent',
                    'Speed · barycentric','Distance from Sun',
                    'X · barycentric','Y · barycentric','Z · barycentric'):
            column.addWidget(label(key.upper(), 'eyebrow'))
            metric = label('—','metric')
            self.metrics[key] = metric
            column.addWidget(metric)
        column.addWidget(button('Focus on body', self._focus_selection))
        column.addSpacing(18)
        column.addWidget(label('DISPLAY', 'eyebrow'))
        self.toggles = {}
        for title, attribute in [('Body labels','labels'),('Orbit trails','trails'),
                                  ('Star skybox','stars'),('Lighting, clouds & rings','effects'),
                                  ('Physical body radii','physical'),
                                  ('Auto exposure','auto_exposure')]:
            check = QCheckBox(title)
            check.setChecked(getattr(self.view,attribute))
            check.toggled.connect(lambda value, attr=attribute: setattr(self.view,attr,value))
            self.toggles[attribute] = check
            column.addWidget(check)
        column.addWidget(label('Object visibility', 'muted'))
        self.visibility_choice = QComboBox()
        self.visibility_choice.addItem('Enhanced', 'enhanced')
        self.visibility_choice.addItem('Realistic', 'realistic')
        self.visibility_choice.setAccessibleName('Object visibility mode')
        self.visibility_choice.currentIndexChanged.connect(self._visibility_changed)
        column.addWidget(self.visibility_choice)
        column.addWidget(label('Sky brightness', 'muted'))
        self.sky_slider = QSlider(Qt.Orientation.Horizontal)
        self.sky_slider.setRange(0,100)
        self.sky_slider.setValue(round(self.view.sky_brightness*100))
        self.sky_slider.setAccessibleName('Sky brightness')
        self.sky_slider.valueChanged.connect(lambda value: setattr(self.view, 'sky_brightness', value/100))
        column.addWidget(self.sky_slider)
        self.exposure_label = label('Exposure compensation (+0.0 EV)', 'muted')
        column.addWidget(self.exposure_label)
        self.exposure_slider = QSlider(Qt.Orientation.Horizontal)
        self.exposure_slider.setRange(-30, 30)
        self.exposure_slider.setValue(0)
        self.exposure_slider.setAccessibleName('Exposure compensation')
        self.exposure_slider.setToolTip('Adjust camera exposure from -3 to +3 stops.')
        self.exposure_slider.valueChanged.connect(self._exposure_changed)
        column.addWidget(self.exposure_slider)
        column.addWidget(label('Trail history at 1 AU', 'muted'))
        self.trail_slider = QSlider(Qt.Orientation.Horizontal)
        self.trail_slider.setRange(50,1500)
        self.trail_slider.setValue(800)
        self.trail_slider.setAccessibleName('Trail history length')
        self.trail_slider.setToolTip('Outer orbits retain more history, up to 1,500 samples. Trails stop after one revolution.')
        self.trail_slider.valueChanged.connect(lambda value: setattr(self.view,'trail_length',value))
        column.addWidget(self.trail_slider)
        column.addWidget(button('Save screenshot…', self._screenshot))
        column.addSpacing(12)
        column.addWidget(label('REFERENCE FRAME', 'eyebrow'))
        column.addWidget(label('ICRF / ecliptic J2000\nSolar-system barycenter\n3D physics & view · SI units', 'muted'))
        column.addStretch()
        scroll.setWidget(inner)
        outer.addWidget(scroll)
        return panel

    def _transport(self):
        panel = QFrame()
        panel.setObjectName('transport')
        column = QVBoxLayout(panel)
        column.setContentsMargins(20,14,20,14)
        controls = QHBoxLayout()
        self.play_button = button('▶  Play', self._toggle_play, 'Pause/play (Space)')
        self.play_button.setObjectName('primary')
        controls.addWidget(self.play_button)
        self.step_button = button('Step', self._step, 'Advance one integration timestep (N)')
        self.restart_button = button('Restart', self._restart, 'Return to the loaded initial conditions (R)')
        controls.addWidget(self.step_button)
        controls.addWidget(self.restart_button)
        controls.addSpacing(12)
        controls.addWidget(label('SPEED', 'eyebrow'))
        self.speed = QComboBox()
        for text, days in [('1 hour / sec',1/24),('6 hours / sec',.25),('12 hours / sec',.5),
                           ('1 day / sec',1),('10 days / sec',10),('30 days / sec',30),
                           ('100 days / sec',100),('1 year / sec',365.25),('10 years / sec',3652.5)]:
            self.speed.addItem(text, days*DAY)
        self.speed.setCurrentIndex(0)
        self.speed.currentIndexChanged.connect(self._configure)
        self.speed.setAccessibleName('Playback speed')
        self.speed.setToolTip('Simulated time per real second. Use 1 hour / sec to watch moons. '
                              'Ctrl+[ slows down; Ctrl+] speeds up. The physics step stays unchanged.')
        controls.addWidget(self.speed)
        controls.addWidget(label('STEP', 'eyebrow'))
        self.timestep = QComboBox()
        for text, seconds in [('2.5 minutes',150),('5 minutes',300),('10 minutes',600)]:
            self.timestep.addItem(text,seconds)
        self.timestep.setCurrentIndex(self.timestep.findData(DEFAULT_DT))
        self.timestep.currentIndexChanged.connect(self._configure)
        self.timestep.setToolTip('10 minutes is the default for the fast Jovian moons. '
                                 'Smaller steps reduce orbital error. Independent of playback speed.')
        self.timestep.setAccessibleName('Integration timestep')
        controls.addWidget(self.timestep)
        controls.addStretch()
        self.sim_date = label('No NASA data loaded','metric')
        controls.addWidget(self.sim_date)
        column.addLayout(controls)
        row = QHBoxLayout()
        row.addWidget(label('INITIAL DATE · TDB', 'eyebrow'))
        self.date = QDateTimeEdit()
        # This is a TDB calendar input, not a conversion from local/UTC clock time.
        self.date.setDisplayFormat('yyyy-MM-dd HH:mm:ss')
        self.date.setCalendarPopup(True)
        self.date.setDateTime(QDateTime(QDate(2026,1,1),QTime(0,0,0)))
        self.date.setMinimumDateTime(QDateTime(QDate(1900,1,1),QTime(0,0,0)))
        self.date.setMaximumDateTime(QDateTime(QDate(2100,12,31),QTime(23,59,59)))
        self.date.setToolTip('TDB calendar date. No local timezone or UTC conversion is applied.')
        row.addWidget(self.date)
        self.nasa_logo = QSvgWidget()
        self.nasa_logo.load(QByteArray(files('solar_system_simulator').joinpath(
            'assets/nasa-logo.svg').read_bytes()))
        self.nasa_logo.setFixedSize(42, 36)
        self.nasa_logo.setAccessibleName('NASA')
        self.nasa_logo.setToolTip('NASA/JPL Horizons · source of initial positions and velocities')
        row.addWidget(self.nasa_logo)
        self.load_button = button('Load NASA', self._load_nasa)
        row.addWidget(self.load_button)
        self.cancel_button = button('Cancel', self._cancel_load)
        self.cancel_button.setVisible(False)
        row.addWidget(self.cancel_button)
        self.progress = QProgressBar()
        self.progress.setRange(0, len(BODIES))
        self.progress.setTextVisible(False)
        self.progress.setMaximumWidth(85)
        self.progress.hide()
        row.addWidget(self.progress)
        row.addStretch()
        self.source_label = label('', 'source')
        self.source_label.setMaximumWidth(400)
        row.addWidget(self.source_label)
        column.addLayout(row)
        return panel

    def _menus(self):
        def action(menu, title, shortcut, callback, checkable=False):
            item = QAction(title,self)
            if shortcut:
                item.setShortcut(QKeySequence(shortcut))
            item.setCheckable(checkable)
            item.triggered.connect(callback)
            menu.addAction(item)
            return item
        simulation = self.menuBar().addMenu('Simulation')
        action(simulation,'Play / pause','Space',self._toggle_play)
        action(simulation,'Single step','N',self._step)
        action(simulation,'Restart','R',self._restart)
        self.slower_action = action(simulation,'Slower playback','Ctrl+[',lambda: self._change_speed(-1))
        self.faster_action = action(simulation,'Faster playback','Ctrl+]',lambda: self._change_speed(1))
        action(simulation,'Save screenshot…','Ctrl+S',self._screenshot)
        action(simulation,'Quit','Ctrl+Q',self.close)
        view = self.menuBar().addMenu('View')
        action(view,'Home camera','H',lambda: self.view.preset('Inner system'))
        action(view,'Top-down view','T',lambda: self.view.preset('Top-down view'))
        action(view,'3D view','V',lambda: self.view.preset('3D view'))
        action(view,'Follow selection','F',self._toggle_follow)
        action(view,'Fullscreen','F11',self._fullscreen)
        item = action(view,'Show inspector','I',self._toggle_inspector,True)
        item.setChecked(True)
        self.inspector_action = item
        help_menu = self.menuBar().addMenu('Help')
        action(help_menu,'Controls and scientific limits','F1',self._help)

    def _restore_settings(self):
        try:
            rate = float(self.settings.value('simulation/playback_rate', 3600.))
        except (ValueError, TypeError):
            rate = 3600.
        index = self.speed.findData(rate)
        self.speed.setCurrentIndex(index if index >= 0 else 0)
        for name, check in self.toggles.items():
            value = self.settings.value(f'display/{name}', check.isChecked(), type=bool)
            check.setChecked(value)
        self.trail_slider.setValue(self.settings.value('display/trail_length',800,type=int))
        self.sky_slider.setValue(self.settings.value('display/sky_brightness',45,type=int))
        self.exposure_slider.setValue(
            self.settings.value('display/exposure_compensation', 0, type=int))
        visibility = self.settings.value('display/visibility', 'enhanced')
        index = self.visibility_choice.findData(visibility)
        self.visibility_choice.setCurrentIndex(max(index, 0))
        self._visibility_changed()
        geometry = self.settings.value('window/geometry')
        if geometry is not None:
            self.restoreGeometry(geometry)

    def _filter_bodies(self, text):
        query = text.strip().casefold()
        visible = {i for i, body in enumerate(BODIES) if query in body.name.casefold()}
        # A parent match includes its moons; a moon match retains its parent as context.
        matches = set(visible)
        for i in range(len(BODIES)):
            ancestor = self.body_items[i].parent()
            while ancestor is not None:
                parent = ancestor.data(0, Qt.ItemDataRole.UserRole)
                if parent in matches:
                    visible.add(i)
                if i in matches:
                    visible.add(parent)
                ancestor = ancestor.parent()
        for i, item in enumerate(self.body_items):
            item.setHidden(i not in visible)
            if query and i in visible:
                item.setExpanded(True)

    def _visibility_changed(self):
        self.view.visibility = self.visibility_choice.currentData() or 'enhanced'
        physical = self.toggles['physical']
        realistic = self.view.visibility == 'realistic'
        physical.setEnabled(not realistic)
        physical.setToolTip('Realistic visibility always uses physical radii.' if realistic else '')
        self.view.update()

    def _exposure_changed(self, value):
        self.view.exposure_compensation = value/10
        self.exposure_label.setText(f'Exposure compensation ({value/10:+.1f} EV)')
        self.view.update()

    def _select_from_list(self, item, previous=None):
        if item is not None:
            index = item.data(0, Qt.ItemDataRole.UserRole)
            self.view.set_selection(index)
            self.view.set_follow(True)
            self._update_inspector()

    def _select_from_view(self, index):
        self.body_list.blockSignals(True)
        item = None if index is None else self.body_items[index]
        if item is not None:
            if item.isHidden():
                self.search.clear()
            ancestor = item.parent()
            while ancestor is not None:
                ancestor.setExpanded(True)
                ancestor = ancestor.parent()
        self.body_list.setCurrentItem(item)
        if item is None:
            self.body_list.clearSelection()
        else:
            self.body_list.scrollToItem(item)
        self.body_list.blockSignals(False)
        self.view.set_follow(index is not None)
        self._update_inspector()

    def _follow_changed(self, enabled):
        self.follow_button.setChecked(enabled)
        self.follow_button.setText('Following selected' if enabled else 'Follow selected')

    def _toggle_follow(self):
        if self.scenario is not None:
            self.view.set_follow(not self.view.follow)

    def _focus_selection(self):
        if self.view.selection is not None:
            self.view.focus_body(self.view.selection)

    def _change_speed(self, direction):
        self.speed.setCurrentIndex(max(0, min(self.speed.count()-1,
                                             self.speed.currentIndex()+direction)))

    def _configure(self):
        self.runner.configure(rate=float(self.speed.currentData()), dt=float(self.timestep.currentData()))
        self.view.playback_target = float(self.speed.currentData())
        self.view.playback_since = monotonic()
        self.slower_action.setEnabled(self.speed.currentIndex() > 0)
        self.faster_action.setEnabled(self.speed.currentIndex() < self.speed.count()-1)

    def _set_data_controls(self, enabled):
        for control in (self.play_button, self.step_button, self.restart_button):
            control.setEnabled(enabled)

    def _set_paused(self, paused):
        paused = paused or self.scenario is None
        self.runner.configure(paused=paused)
        self.view.paused = paused
        self.view.playback_since = monotonic()
        if not paused:
            self.view.set_follow(self.view.selection is not None)
        self.play_button.setText('▶  Play' if paused else 'Ⅱ  Pause')
        self.pause_badge.setText('● PAUSED' if paused else '● RUNNING')

    def _toggle_play(self):
        self._set_paused(not self.view.paused)

    def _step(self):
        self._set_paused(True)
        self.runner.single_step()

    def _restart(self):
        if self.scenario is None:
            return
        self._set_paused(True)
        self.runner.reset(self.scenario.state)
        self.statusBar().showMessage('Restarted at the loaded initial epoch.')

    def _replace_scenario(self, scenario):
        self._set_paused(True)
        self.scenario = scenario
        self.runner.reset(scenario.state)
        self._set_data_controls(True)
        self.view.set_follow(False)
        self.view.preset('Inner system')
        self._show_source()

    def _show_source(self):
        if self.scenario is None:
            self.source_label.setText('NASA/JPL Horizons · awaiting data')
            self.source_label.setToolTip('Load initial positions and velocities from NASA.')
            return
        self.source_label.setText(self.scenario.source)
        self.source_label.setToolTip(self.scenario.source + '\nInitial epoch: ' + self.scenario.epoch + ' TDB')

    def _load_nasa(self):
        if self.loading_thread and self.loading_thread.is_alive():
            self.statusBar().showMessage('Waiting for the previous NASA request to finish cancelling…')
            return
        self._set_paused(True)
        self.load_cancel = Event()
        self.load_token += 1
        token, cancel, messages = self.load_token, self.load_cancel, self.load_messages
        epoch = self.date.dateTime().toString('yyyy-MM-ddTHH:mm:ss')
        cache = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.CacheLocation)) / 'horizons'
        def work():
            try:
                result = HorizonsClient(cache).load(epoch,
                    progress=lambda n,text: messages.put((token,'progress',(n,text))), cancel=cancel)
                messages.put((token,'loaded',result))
            except (HorizonsError, OSError, ValueError) as exc:
                messages.put((token,'cancelled' if isinstance(exc,Cancelled) else 'error',str(exc)))
        self.loading_thread = Thread(target=work,name='nasa-horizons-loader',daemon=True)
        self.load_button.setEnabled(False)
        self.cancel_button.show()
        self.progress.show()
        self.progress.setValue(0)
        self.loading_thread.start()

    def _cancel_load(self):
        if self.loading_thread and self.loading_thread.is_alive():
            self.load_cancel.set()
            self.statusBar().showMessage('Cancelling NASA loading; the current request may need its timeout to finish.')
        self.load_token += 1
        self._loading_finished()

    def _loading_finished(self):
        self.load_button.setEnabled(True)
        self.cancel_button.hide()
        self.progress.hide()

    def _tick(self):
        snapshot = self.runner.latest()
        if snapshot is not None:
            self.view.accept_snapshot(snapshot)
            self.sim_date.setText(self.scenario.date_at(snapshot.elapsed))
        try:
            error = self.runner.errors.get_nowait()
            self._set_paused(True)
            self.statusBar().showMessage(error)
        except Empty:
            pass
        while True:
            try:
                token,kind,value = self.load_messages.get_nowait()
            except Empty:
                break
            if token != self.load_token:
                continue
            if kind == 'progress':
                self.progress.setValue(value[0])
                self.statusBar().showMessage(value[1])
            elif kind == 'loaded':
                self._loading_finished()
                self._replace_scenario(value)
                self.statusBar().showMessage('NASA initial conditions loaded. Press Play to integrate locally.')
            else:
                self._loading_finished()
                self.statusBar().showMessage(value)
                if kind == 'error':
                    detail = ('The loaded NASA scenario is retained.' if self.scenario is not None
                              else 'No simulation data is loaded.')
                    QMessageBox.warning(self,'NASA loading failed', value+'\n\n'+detail+' Retry when the connection is available.')
        if monotonic()-self.last_inspector > .15:
            self._update_inspector()
            self.last_inspector = monotonic()
        self.view.update()

    def _update_inspector(self):
        index = self.view.selection
        snapshot = self.view.snapshot
        self.system_button.setEnabled(index is not None and snapshot is not None)
        self.follow_button.setEnabled(index is not None and self.scenario is not None)
        for metric in self.metrics.values():
            metric.setText('—')
        if index is None:
            self.body_name.setText('Select a body')
            return
        body = BODIES[index]
        self.body_name.setText(body.name)
        self.metrics['Mass'].setText(f'{body.mass:.4g} kg')
        self.metrics['Radius'].setText(f'{body.radius/1000:,.0f} km')
        parent = PARENT_INDICES[index]
        self.metrics['Parent'].setText(body.parent or '—')
        if snapshot is not None:
            position = snapshot.positions[index]
            if parent is not None:
                distance = np.linalg.norm(position-snapshot.positions[parent])/1000
                speed = np.linalg.norm(snapshot.velocities[index]-snapshot.velocities[parent])/1000
                self.metrics['Distance from parent'].setText(f'{distance:,.0f} km')
                self.metrics['Speed relative to parent'].setText(f'{speed:,.3f} km/s')
            values = {'Speed · barycentric': f'{np.linalg.norm(snapshot.velocities[index])/1000:,.3f} km/s',
                      'Distance from Sun': f'{np.linalg.norm(position-snapshot.positions[PRIMARY_LIGHT_INDEX])/AU:,.5f} AU',
                      'X · barycentric': f'{position[0]/AU:+,.6f} AU',
                      'Y · barycentric': f'{position[1]/AU:+,.6f} AU',
                      'Z · barycentric': f'{position[2]/AU:+,.6f} AU'}
            for key,value in values.items():
                self.metrics[key].setText(value)

    def _graphics_error(self, message):
        self._set_paused(True)
        self.statusBar().showMessage(message)

    def _fullscreen(self):
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def _toggle_inspector(self, checked):
        self.inspector.setVisible(checked)

    def _screenshot(self):
        if self.scenario is None or self.view.error or self.view.ctx is None:
            QMessageBox.warning(self,'Screenshot unavailable','Load NASA data in a working viewport first.')
            return
        path,_ = QFileDialog.getSaveFileName(self,'Save simulation screenshot',
                    f'solar-system-simulator-{datetime.now():%Y%m%d-%H%M%S}.png','PNG images (*.png)')
        if not path:
            return
        if not path.lower().endswith('.png'):
            path += '.png'
        if not self.view.capture_image().save(path):
            QMessageBox.warning(self,'Screenshot failed','The image could not be saved.')
            return
        try:
            metadata = {'source':self.scenario.source,'initial_epoch_tdb':self.scenario.epoch,
                        'simulation_seconds':self.view.snapshot.elapsed if self.view.snapshot else 0,
                        'frame':self.scenario.frame,
                        'visibility_mode':self.view.visibility,
                        'auto_exposure':self.view.auto_exposure,
                        'exposure_ev':self.view.exposure_compensation,
                        'exposure_multiplier':self.view.exposure,
                        'exaggerated_radii':not self.view.effective_physical,
                        'camera': {'target_m':self.view.camera.center.tolist(),
                                   'eye_m':self.view.camera.eye.tolist(),
                                   'span_m':self.view.camera.span,
                                   'yaw_radians':self.view.camera.yaw,
                                   'pitch_radians':self.view.camera.pitch,
                                   'field_of_view_radians':self.view.camera.fov}}
            Path(path).with_suffix('.json').write_text(json.dumps(metadata,indent=2)+'\n')
        except OSError:
            self.statusBar().showMessage(f'Screenshot saved to {path}; metadata could not be written.')
            return
        self.statusBar().showMessage(f'Screenshot and provenance saved to {path}')

    def _help(self):
        QMessageBox.information(self,APP_NAME + ' · Controls & model',
            'NAVIGATION\nScroll: zoom · Drag: orbit\nShift-drag / middle or right drag: pan\n'
            'Click: inspect · Double click: focus and follow\n'
            'Explorer: moons are grouped under their parents. View system frames and follows '
            'the parent and its moons. The inspector includes parent-relative distance and speed.\n'
            'H: home · T: top-down · V: 3D view\nF: follow · I: inspector · F11: fullscreen\n\n'
            'SIMULATION\nSpace: play/pause · N: one step · R: restart\nCtrl+S: screenshot · F1: help\n\n'
            'Ctrl+[: slower playback · Ctrl+]: faster playback\n'
            'Speed is simulated time per real second. Start with 1 hour / sec to watch moons.\n\n'
            'The viewport compares actual and target speed. Below target means playback '
            'is running slower than requested; the physics step stays unchanged.\n\n'
            'SCIENCE\nNewtonian pairwise gravity and kick–drift–kick leapfrog. '
            'Three-dimensional physics and perspective rendering; '
            'includes the Moon, Ceres, Pluto, Charon, and Jupiter’s four Galilean moons; '
            'no collisions, tidal forces, planetary oblateness or relativity. Body textures rotate from elapsed '
            'simulation time using sidereal periods. '
            'The default timestep is ten minutes; smaller steps reduce error for the fast moons. '
            'Tidal locking is not enforced.\n\n'
            'NASA initializes the state; subsequent motion is integrated locally. '
            'Dates are TDB calendar dates, not your local clock. Masses are local constants. '
            'Trails show simulated history. Enhanced visibility keeps dim planets discoverable; '
            'Realistic visibility removes the brightness floor and uses physical radii.\n\n'
            'Auto exposure dims the sky near the Sun and brightens dark views. The exposure '
            'slider adds or removes photographic stops in either automatic or manual mode.\n\n'
            'Bodies cast finite-Sun umbra and penumbra shadows. Saturn and its rings '
            'cast shadows on each other. These effects are visual only.\n\n'
            'IMAGE CREDITS\nPlanet, Sun, Earth cloud/night, Saturn ring and Milky Way sky maps: '
            'Solar System Scope / INOVE. Unmodified source images, CC BY 4.0. '
            'https://www.solarsystemscope.com/textures/\n'
            'https://creativecommons.org/licenses/by/4.0/\n'
            'Maps include enhanced colors and filled unmapped regions. '
            'Ceres: NASA/JPL-Caltech/UCLA/MPS/DLR/IDA, Dawn mosaic via USGS. '
            'Pluto: NASA/JHUAPL/SwRI, New Horizons color map. '
            'Charon: NASA/JHUAPL/SwRI, grayscale New Horizons mosaic via USGS. '
            'Io, Europa, Ganymede and Callisto: NASA/JPL/USGS, Galileo and Voyager mosaics. '
            'Ceres, Pluto, and Charon retain dark unmapped regions. '
            'Body axes and initial texture phases are illustrative. The sky is a visual backdrop, '
            'not a calibrated star-chart overlay.\n\n'
            'High playback rates may be limited by available compute. The numerical timestep '
            'does not change automatically. Arbitrary reverse playback is not implemented.')

    def closeEvent(self, event):
        self.timer.stop()
        self.load_cancel.set()
        self.runner.close()
        for name,check in self.toggles.items():
            self.settings.setValue(f'display/{name}',check.isChecked())
        self.settings.setValue('display/trail_length',self.trail_slider.value())
        self.settings.setValue('display/sky_brightness',self.sky_slider.value())
        self.settings.setValue('display/exposure_compensation', self.exposure_slider.value())
        self.settings.setValue('display/visibility',self.view.visibility)
        self.settings.setValue('simulation/playback_rate', float(self.speed.currentData()))
        self.settings.setValue('window/geometry',self.saveGeometry())
        super().closeEvent(event)
