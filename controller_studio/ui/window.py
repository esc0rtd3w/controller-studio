"""Main controller diagnostics window."""
from dataclasses import asdict
from datetime import datetime, timezone
import json
import time
from pathlib import Path
from PySide6.QtCore import Qt, QTimer, QSettings, QSignalBlocker
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QPushButton, QComboBox, QGroupBox, QTabWidget, QCheckBox, QDoubleSpinBox,
    QProgressBar, QTableWidget, QTableWidgetItem, QHeaderView, QPlainTextEdit,
    QFileDialog, QMessageBox, QLineEdit, QScrollArea, QColorDialog, QBoxLayout)
from .. import __version__
from ..catalog import Catalog
from ..device_details import describe_device
from .device_info import DeviceInfoPanel
from .calibration import CalibrationPanel
from ..visuals import APPEARANCES, detect_appearance
from ..models import Session, idle_summary, AXES
from ..backends.sdl import SDLBackend
from ..backends.hid import HIDWorker
from .widgets import StickPlot, PadView


def button(text, callback, primary=False):
    widget = QPushButton(text)
    widget.clicked.connect(callback)
    if primary:
        widget.setObjectName('primary')
    return widget


def label(text='', muted=False):
    widget = QLabel(text)
    widget.setWordWrap(True)
    if muted:
        widget.setObjectName('subtitle')
    return widget


def table(headers):
    widget = QTableWidget(0, len(headers))
    widget.setHorizontalHeaderLabels(headers)
    widget.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
    widget.verticalHeader().hide()
    widget.setEditTriggers(QTableWidget.NoEditTriggers)
    widget.setSelectionBehavior(QTableWidget.SelectRows)
    widget.setAlternatingRowColors(True)
    return widget


def fill_table(widget, rows):
    widget.setRowCount(len(rows))
    for r, row in enumerate(rows):
        for c, text in enumerate(row):
            value = str(text)
            item = widget.item(r,c)
            if item is None:
                widget.setItem(r,c,QTableWidgetItem(value))
            elif item.text() != value:
                item.setText(value)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f'Controller Studio {__version__}')
        self.resize(1180, 860)
        self.setMinimumSize(850,650)
        self.settings = QSettings('ControllerStudio','ControllerStudio')
        self.catalog = Catalog()
        self.backend = SDLBackend()
        self.selected = None
        self.state = None
        self.session = Session()
        self.idle_samples = [[], []]
        self.idle_result = None
        self.idle_until = 0
        self.started = time.monotonic()
        self.last_refresh = 0
        self.hid_rows = []
        self.latest_hid = None
        self._loading = False
        self._build()
        self.hid = HIDWorker(self)
        self.hid.inventory.connect(self.hid_inventory)
        self.hid.packet.connect(self.hid_packet)
        self.hid.status.connect(self.hid_status.setText)
        self.hid.start()
        self.refresh_devices()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(8)
        geometry = self.settings.value('geometry')
        if geometry:
            self.restoreGeometry(geometry)

    @property
    def device(self):
        return self.backend.devices.get(self.selected)

    def _build(self):
        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(18,12,18,8)
        heading = QLabel('Controller Studio')
        heading.setObjectName('title')
        layout.addWidget(heading)
        layout.addWidget(label('USB gamepad diagnostics  /  Live input · Stick analysis · Device inspection',True))
        row = QHBoxLayout()
        self.selector = QComboBox()
        self.selector.setMinimumWidth(350)
        self.selector.currentIndexChanged.connect(self.select_device)
        row.addWidget(self.selector,1)
        row.addWidget(button('Rescan',self.rescan))
        self.export_button = button('Export report…',self.export_report,True)
        row.addWidget(self.export_button)
        layout.addLayout(row)
        self.info = label('Connect a controller using a USB data cable.',True)
        self.info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.info)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs,1)
        self.build_dashboard()
        self.calibration_panel = CalibrationPanel(self)
        self.tabs.addTab(self.calibration_panel, 'Calibration')
        self.build_raw()
        self.build_mapping()
        self.build_hid()
        self.build_catalog()
        self.setCentralWidget(root)
        self.statusBar().showMessage('Ready')

    def build_dashboard(self):
        area = QScrollArea()
        area.setWidgetResizable(True)
        page = QWidget()
        page.setObjectName('dashboard')
        outer = QVBoxLayout(page)
        controls = QHBoxLayout()
        self.pause = QCheckBox('Pause')
        self.pause.toggled.connect(self.pause_changed)
        self.trace = QCheckBox('Show trace')
        self.trace.setChecked(True)
        self.zoom = QCheckBox('10× zoom')
        self.circle = QCheckBox('Circularity')
        self.circle.toggled.connect(self.circularity_changed)
        self.deadzone = QDoubleSpinBox()
        self.deadzone.setRange(0,30)
        self.deadzone.setSuffix(' %')
        self.deadzone.setValue(5)
        self.deadzone.setToolTip('Visual reference only. Input values are not filtered.')
        for control in (self.pause,self.trace,self.zoom,self.circle,label('Zone'),self.deadzone):
            controls.addWidget(control)
        controls.addStretch()
        outer.addLayout(controls)
        pair = QHBoxLayout()
        self.plots, self.coordinates, self.metrics = [], [], []
        for title in ('Left stick','Right stick'):
            box = QGroupBox(title)
            v = QVBoxLayout(box)
            plot = StickPlot()
            v.addWidget(plot,1)
            coords = label('X —     Y —')
            coords.setAlignment(Qt.AlignCenter)
            v.addWidget(coords)
            stats = label('Enable circularity and rotate around the full outer edge.',True)
            stats.setAlignment(Qt.AlignCenter)
            v.addWidget(stats)
            self.plots.append(plot)
            self.coordinates.append(coords)
            self.metrics.append(stats)
            pair.addWidget(box)
        outer.addLayout(pair, 1)
        commands = QHBoxLayout()
        self.idle_button = button('Measure resting center · 3 seconds',self.measure_idle,True)
        commands.addWidget(self.idle_button)
        commands.addWidget(button('Reset measurements',self.reset_measurements))
        self.idle_label = label('Release both sticks before measuring.',True)
        commands.addWidget(self.idle_label,1)
        outer.addLayout(commands)
        bottom = QHBoxLayout()
        self.dashboard_bottom = bottom
        box = QGroupBox('Live gamepad')
        v = QVBoxLayout(box)
        visual_row = QHBoxLayout()
        visual_row.addWidget(label('Controller visual'))
        self.visual_selector = QComboBox()
        self.visual_selector.addItem('Automatic', 'auto')
        for key, appearance in APPEARANCES.items():
            self.visual_selector.addItem(appearance.title, key)
        self.visual_selector.currentIndexChanged.connect(self.visual_changed)
        visual_row.addWidget(self.visual_selector, 1)
        v.addLayout(visual_row)
        self.visual_hint = label('', True)
        v.addWidget(self.visual_hint)
        self.pad_view = PadView()
        v.addWidget(self.pad_view, 1)
        bottom.addWidget(box, 2)
        sidebar = QWidget()
        sidebar_layout = QBoxLayout(QBoxLayout.TopToBottom, sidebar)
        self.dashboard_sidebar = sidebar_layout
        sidebar_layout.setContentsMargins(0, 0, 0, 0)
        self.device_info = DeviceInfoPanel()
        sidebar_layout.addWidget(self.device_info)
        outputs = QGroupBox('Triggers and outputs')
        v = QVBoxLayout(outputs)
        self.triggers = []
        for title in ('Left trigger','Right trigger'):
            v.addWidget(label(title))
            bar = QProgressBar()
            bar.setRange(0,1000)
            bar.setFormat('—')
            self.triggers.append(bar)
            v.addWidget(bar)
        row = QHBoxLayout()
        self.low = button('Low motor',lambda:self.rumble(.5,0))
        self.high = button('High motor',lambda:self.rumble(0,.5))
        self.stop_button = button('Stop',self.stop_output)
        for b in (self.low,self.high,self.stop_button):
            row.addWidget(b)
        v.addLayout(row)
        self.led_button = button('LED color…',self.change_led)
        v.addWidget(self.led_button)
        v.addWidget(label('Motor pulses last 0.7 seconds. Output support depends on the device and driver.',True))
        sidebar_layout.addWidget(outputs)
        
        bottom.addWidget(sidebar, 2)
        outer.addLayout(bottom, 2)
        outer.addWidget(label('Measurements use driver-reported values. USB report rate and end-to-end latency are not inferred from GUI sampling.',True))
        area.setWidget(page)
        self.tabs.addTab(area,'Quick test')

    def build_raw(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.addWidget(label('All axes, buttons and hats exposed by the operating system, including controls outside the standard gamepad layout.',True))
        self.raw_axes = table(['Axis','Current','Minimum','Maximum'])
        self.raw_buttons = table(['Button','State','Seen pressed'])
        row = QHBoxLayout()
        row.addWidget(self.raw_axes)
        row.addWidget(self.raw_buttons)
        v.addLayout(row,1)
        self.hats = label('Hats: —')
        v.addWidget(self.hats)
        self.raw_info = QPlainTextEdit()
        self.raw_info.setReadOnly(True)
        self.raw_info.setMaximumHeight(170)
        v.addWidget(self.raw_info)
        self.tabs.addTab(page,'Raw inputs')

    def build_mapping(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.addWidget(label('Axis assignment',False))
        v.addWidget(label('Use the SDL layout for recognized pads. For other devices, select the raw axis for each stick or trigger. Saved per device GUID. Raw inputs remain unchanged.',True))
        self.auto = QCheckBox('Use automatic SDL gamepad mapping')
        self.auto.setChecked(True)
        self.auto.toggled.connect(self.mapping_changed)
        v.addWidget(self.auto)
        grid = QGridLayout()
        for col,title in enumerate(('Control','Raw axis','Invert','Trigger range')):
            grid.addWidget(label(title),0,col)
        self.axis_selectors, self.inversions, self.trigger_modes = [], [], []
        for i,title in enumerate(AXES):
            grid.addWidget(label(title),i+1,0)
            combo = QComboBox()
            combo.addItem('Unassigned',-1)
            combo.currentIndexChanged.connect(self.mapping_changed)
            self.axis_selectors.append(combo)
            grid.addWidget(combo,i+1,1)
            invert = QCheckBox()
            invert.toggled.connect(self.mapping_changed)
            self.inversions.append(invert)
            grid.addWidget(invert,i+1,2)
            if i>=4:
                mode = QComboBox()
                mode.addItems(['−1 to +1','0 to +1'])
                mode.currentIndexChanged.connect(self.mapping_changed)
                self.trigger_modes.append(mode)
                grid.addWidget(mode,i+1,3)
        v.addLayout(grid)
        v.addWidget(label('Button positions in the controller drawing use SDL mappings only. Unmapped devices retain every raw button in Raw inputs. Shared trigger axes cannot represent two simultaneous independent triggers.',True))
        v.addStretch()
        self.tabs.addTab(page,'Axis mapping')

    def build_hid(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.addWidget(label('Inspect HID interfaces that may not appear as gamepads. This reader displays bytes without assuming an unknown device protocol.',True))
        row = QHBoxLayout()
        row.addWidget(button('Scan HID interfaces',lambda:self.hid.command('scan')))
        row.addWidget(button('Read selected interface',self.open_hid))
        row.addWidget(button('Stop reading',lambda:self.hid.command('close')))
        row.addWidget(button('Save latest report…',self.save_hid))
        row.addStretch()
        v.addLayout(row)
        self.hid_table = table(['Device','VID:PID','Usage page / usage','Interface'])
        self.hid_table.setSelectionMode(QTableWidget.SingleSelection)
        v.addWidget(self.hid_table,1)
        self.hid_status = label('Choose Scan to list HID interfaces. Xbox XInput interfaces may not appear here.',True)
        v.addWidget(self.hid_status)
        self.hid_bytes = QPlainTextEdit()
        self.hid_bytes.setReadOnly(True)
        self.hid_bytes.setPlaceholderText('Input report bytes appear here after selecting and opening a controller interface.')
        v.addWidget(self.hid_bytes,1)
        v.addWidget(label('If the interface cannot open, another application or the OS driver may own it. A HID listing does not mean its inputs are decoded.',True))
        self.tabs.addTab(page,'HID inspector')

    def build_catalog(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.addWidget(label(f'{len(self.catalog.entries)} USB device identities · SDL mappings handle input layouts independently.',True))
        search = QLineEdit()
        search.setPlaceholderText('Filter by name, family, vendor or product ID…')
        v.addWidget(search)
        self.catalog_table = table(['Controller','Family','VID','PID'])
        v.addWidget(self.catalog_table,1)
        search.textChanged.connect(self.filter_catalog)
        self.filter_catalog('')
        v.addWidget(label('An ID match identifies a known entry; it is not a hardware verification or a guarantee of every feature. Unknown gamepads can still work through SDL.',True))
        self.tabs.addTab(page,'Device catalog')

    def filter_catalog(self,text):
        rows = [[r['name'],r['family'],f"{r['vendor_id']:04X}",f"{r['product_id']:04X}"] for r in self.catalog.entries]
        fill_table(self.catalog_table,[r for r in rows if text.casefold() in ' '.join(r).casefold()])

    def rescan(self):
        self.backend.pump()
        self.backend.scan()
        self.refresh_devices()
        if self.backend.errors:
            self.statusBar().showMessage(self.backend.errors[-1])

    def refresh_devices(self):
        selected = self.selected
        with QSignalBlocker(self.selector):
            self.selector.clear()
            for instance,device in self.backend.devices.items():
                self.selector.addItem(f'{device.name}  ·  #{instance}',instance)
            if self.selector.count() == 0:
                self.selector.addItem('No game controller detected',None)
            index = self.selector.findData(selected) if selected is not None else -1
            self.selector.setCurrentIndex(max(0,index))
        if self.selector.currentData() != self.selected or self.state is None:
            self.select_device()

    def select_device(self,*args):
        if self.device:
            self.device.stop()
        self.selected = self.selector.currentData()
        self.state = None
        self.reset_measurements()
        self.load_mapping()
        device = self.device
        self.export_button.setEnabled(device is not None)
        for control in (self.low,self.high,self.stop_button,self.led_button,self.idle_button):
            control.setEnabled(device is not None)
        if device:
            info = device.info()
            identity = self.catalog.lookup(device.vendor,device.product)
            vidpid = f'{device.vendor:04X}:{device.product:04X}' if device.vendor and device.product else 'VID:PID not reported'
            self.info.setText(f"{identity['name'] if identity else device.name}  |  {vidpid}  |  {device.bus or 'Connection not reported'}  |  {'Mapped gamepad' if device.pad else 'Generic joystick'}  |  {info['axes']} axes · {info['buttons']} buttons · {info['hats']} hats")
            self.raw_info.setPlainText(json.dumps(info,indent=2))
            self.device_info.set_details(describe_device(info, self.catalog, device.joystick.get_power_level()))
        else:
            self.info.setText('No gamepad detected. Connect a USB data cable, press its Home button, then Rescan. HID inspector can list other interfaces.')
            self.raw_info.clear()
            self.device_info.set_details(None)
        self.clear_live()
        saved_visual = self.settings.value(f'visual/{device.guid}', 'auto') if device else 'auto'
        with QSignalBlocker(self.visual_selector):
            self.visual_selector.setCurrentIndex(max(0, self.visual_selector.findData(saved_visual)))
        # SDL does not report the controller's current lightbar state. Do not
        # reuse a stale color from an earlier session: a controller may have
        # power-cycled back to its hardware default in the meantime.
        self.pad_view.set_led_color(None)
        self.device_info.set_led_color('Default blue (not queried)' if device else None)
        self.update_visual()

    def visual_changed(self, *args):
        if self.device:
            self.settings.setValue(f'visual/{self.device.guid}', self.visual_selector.currentData())
        self.update_visual()

    def update_visual(self):
        override = self.visual_selector.currentData()
        device = self.device
        if override != 'auto':
            key, reason = override, 'Manual visual override'
        elif device:
            key, reason = detect_appearance(device.vendor, device.product, device.name, self.catalog)
        else:
            key, reason = 'generic', 'Connect a controller for automatic selection'
        self.pad_view.set_appearance(key)
        self.visual_hint.setText(f'{APPEARANCES[key].title} · {reason}')

    def load_mapping(self):
        self._loading = True
        device = self.device
        try:
            saved = json.loads(self.settings.value(f'mapping/{device.guid}','{}')) if device else {}
        except (ValueError,TypeError):
            saved = {}
        self.auto.setChecked(saved.get('auto',bool(device and device.pad)))
        count = device.joystick.get_numaxes() if device else 0
        for i,combo in enumerate(self.axis_selectors):
            combo.clear()
            combo.addItem('Unassigned',-1)
            for index in range(count):
                combo.addItem(f'Axis {index}',index)
            axis = saved.get('axes',[-1]*6)[i]
            combo.setCurrentIndex(max(0,combo.findData(axis)))
            self.inversions[i].setChecked(saved.get('invert',[False]*6)[i])
        for i,combo in enumerate(self.trigger_modes):
            combo.setCurrentIndex(saved.get('trigger_modes',[0,0])[i])
        self._loading = False
        self.mapping_enabled()

    def mapping_data(self):
        return {'auto':self.auto.isChecked(),'axes':[c.currentData() for c in self.axis_selectors],
                'invert':[c.isChecked() for c in self.inversions],
                'trigger_modes':[c.currentIndex() for c in self.trigger_modes]}

    def mapping_enabled(self):
        enabled = not self.auto.isChecked()
        for c in self.axis_selectors+self.inversions+self.trigger_modes:
            c.setEnabled(enabled)

    def mapping_changed(self,*args):
        if self._loading:
            return
        self.mapping_enabled()
        if self.device:
            self.settings.setValue(f'mapping/{self.device.guid}',json.dumps(self.mapping_data()))
        self.reset_measurements()

    def display_axes(self,state):
        if self.auto.isChecked():
            return state.standard_axes[:] if state.standard_axes else [None]*6
        result = []
        for i,combo in enumerate(self.axis_selectors):
            axis = combo.currentData()
            value = state.axes[axis] if axis is not None and 0<=axis<len(state.axes) else None
            if value is not None:
                if i>=4:
                    if self.trigger_modes[i-4].currentIndex()==0:
                        value = (value+1)/2
                    value = max(0,min(1,value))
                    if self.inversions[i].isChecked():
                        value = 1-value
                elif self.inversions[i].isChecked():
                    value = -value
            result.append(value)
        return result

    def clear_live(self):
        for plot,coords in zip(self.plots,self.coordinates):
            plot.set_point(None)
            coords.setText('X —     Y —')
        self.pad_view.set_state([],[])
        for bar in self.triggers:
            bar.setValue(0)
            bar.setFormat('—')
        fill_table(self.raw_axes,[])
        fill_table(self.raw_buttons,[])
        self.hats.setText('Hats: —')

    def tick(self):
        try:
            if self.backend.pump():
                self.refresh_devices()
            if not self.device or self.pause.isChecked():
                return
            self.state = self.device.sample()
            axes = self.display_axes(self.state)
            self.session.add(self.state)
            now = time.monotonic()
            for i in range(2):
                point = axes[i*2:i*2+2]
                if all(v is not None for v in point):
                    if self.circle.isChecked():
                        self.session.sticks[i].add(*point)
                    if self.idle_until:
                        self.idle_samples[i].append(tuple(point))
            if self.idle_until:
                if now>=self.idle_until:
                    self.idle_until = 0
                    self.idle_result = [idle_summary(s) for s in self.idle_samples]
                    parts = [f"{'Left' if i==0 else 'Right'}: offset {r['center_offset_percent']:.2f}%, jitter X/Y {r['peak_to_peak_x_percent']:.2f}/{r['peak_to_peak_y_percent']:.2f}%" if r else f"{'Left' if i==0 else 'Right'}: unassigned" for i,r in enumerate(self.idle_result)]
                    self.idle_label.setText(' · '.join(parts))
                    self.idle_button.setEnabled(True)
                else:
                    self.idle_label.setText(f'Keep sticks released… {self.idle_until-now:.1f} s')
            if now-self.last_refresh>=.032:
                self.render(axes)
                self.last_refresh = now
        except Exception as error:
            self.pause.setChecked(True)
            self.statusBar().showMessage(f'Input paused: {error}. Rescan or reconnect the device.')

    def render(self,axes):
        self.device_info.set_power(self.state.power)
        for i,(plot,coords,stats) in enumerate(zip(self.plots,self.coordinates,self.metrics)):
            plot.zoom = 10 if self.zoom.isChecked() else 1
            plot.deadzone = self.deadzone.value()/100
            plot.show_trace = self.trace.isChecked()
            point = axes[i*2:i*2+2]
            if any(v is None for v in point):
                plot.set_point(None)
                coords.setText('Assign axes in Axis mapping')
            else:
                plot.set_point(tuple(point))
                coords.setText(f'X {point[0]:+.5f}     Y {point[1]:+.5f}')
            result = self.session.sticks[i].summary()
            if any(v is not None for v in self.session.sticks[i].peaks):
                error = result['mean_radial_error_percent']
                stats.setText(f"Coverage {result['coverage_percent']:.0f}%  ·  " + (f'Mean radial error {error:.2f}%' if error is not None else 'Complete a full edge rotation'))
            else:
                stats.setText('Enable circularity and rotate around the full outer edge.')
        for i,bar in enumerate(self.triggers):
            value = axes[i+4]
            bar.setValue(round(value*1000) if value is not None else 0)
            bar.setFormat(f'{value*100:.1f}%' if value is not None else 'Unassigned')
        self.pad_view.set_state(self.state.standard_buttons,self.state.standard_axes)
        fill_table(self.raw_axes,[[i,f'{value:+.5f}',f'{self.session.minimum[i]:+.5f}',f'{self.session.maximum[i]:+.5f}'] for i,value in enumerate(self.state.axes)])
        fill_table(self.raw_buttons,[[i,'PRESSED' if down else 'Released','Yes' if i in self.session.pressed else '—'] for i,down in enumerate(self.state.buttons)])
        self.hats.setText('Hats: '+('  ·  '.join(f'{i}: X {x:+d}, Y {y:+d}' for i,(x,y) in enumerate(self.state.hats)) or 'None exposed'))
        self.statusBar().showMessage(f'Live  ·  {self.session.samples:,} software samples  ·  Power: {self.state.power}  ·  {len(self.session.pressed)}/{len(self.state.buttons)} raw buttons observed')

    def reset_measurements(self):
        self.session = Session()
        self.started = time.monotonic()
        self.idle_result = None
        self.idle_until = 0
        self.idle_samples = [[],[]]
        if hasattr(self,'plots'):
            for plot in self.plots:
                plot.clear()
            for stats in self.metrics:
                stats.setText('Enable circularity and rotate around the full outer edge.')
            self.idle_label.setText('Release both sticks before measuring.')
            self.idle_button.setEnabled(self.device is not None)

    def circularity_changed(self,enabled):
        if enabled:
            from ..models import StickMetrics
            self.session.sticks = [StickMetrics(),StickMetrics()]
            for plot in self.plots:
                plot.clear()

    def pause_changed(self,paused):
        if paused:
            self.stop_output()
            self.idle_until = 0
            self.idle_button.setEnabled(self.device is not None)
            self.idle_label.setText('Paused. Resting-center capture cancelled.' if self.idle_result is None else 'Paused. Previous center result retained in export.')
            self.statusBar().showMessage('Measurements paused')

    def measure_idle(self):
        if not self.device:
            return
        self.pause.setChecked(False)
        self.idle_samples = [[],[]]
        self.idle_result = None
        self.idle_until = time.monotonic()+3
        self.idle_button.setEnabled(False)

    def rumble(self,low,high):
        if self.calibration_panel.dialog:
            return
        if self.device:
            try:
                ok = self.device.rumble(low,high)
                # pygame versions differ: some return True, others return
                # None after a successful output call. Only an explicit False
                # means the driver rejected the command.
                if ok is False:
                    QMessageBox.information(self,'Rumble unavailable','The driver did not accept rumble for this device.')
            except Exception as error:
                QMessageBox.warning(self,'Rumble unavailable',str(error))

    def stop_output(self):
        if self.device:
            self.device.stop()

    def change_led(self):
        if self.calibration_panel.dialog:
            return
        if not self.device:
            return
        color = QColorDialog.getColor(parent=self,title='Controller LED color')
        if color.isValid():
            try:
                ok = (self.device.pad or self.device.joystick).set_led((color.red(), color.green(), color.blue()))
                if not ok:
                    QMessageBox.information(self,'LED unavailable','The driver did not accept LED control for this device.')
                else:
                    self.pad_view.set_led_color(color)
                    self.device_info.set_led_color(color.name())
            except Exception as error:
                QMessageBox.warning(self,'LED unavailable',str(error))

    def export_report(self):
        if not self.device:
            return
        path,_ = QFileDialog.getSaveFileName(self,'Export controller report','controller-report.json','JSON (*.json)')
        if path:
            report = {'application':'Controller Studio','version':__version__,
                      'created_utc':datetime.now(timezone.utc).isoformat(),
                      'controller_visual':self.pad_view.appearance,
                      'device_details':describe_device(self.device.info(), self.catalog, self.state.power if self.state else None),
                      'device':self.device.info(),'axis_assignment':self.mapping_data(),
                      'elapsed_seconds':time.monotonic()-self.started,'software_samples':self.session.samples,
                      'latest_input':asdict(self.state) if self.state else None,
                      'axis_minimum':self.session.minimum,'axis_maximum':self.session.maximum,
                      'raw_buttons_observed':sorted(self.session.pressed),
                      'circularity':[s.summary() for s in self.session.sticks],
                      'resting_center':self.idle_result,
                      'measurement_notes':['Driver-reported values; hardware calibration is available separately in the Calibration tab.',
                          'Circularity: mean absolute peak-radius error over 72 sectors; null until full coverage.',
                          'Software sample count is not USB report rate or input latency.']}
            self.write_json(path,report)

    def write_json(self,path,data):
        try:
            Path(path).write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
            self.statusBar().showMessage(f'Saved {Path(path).name}',6000)
        except OSError as error:
            QMessageBox.warning(self,'Unable to save',str(error))

    def hid_inventory(self,rows):
        self.hid_rows = rows
        fill_table(self.hid_table,[[r.get('product_string') or r.get('manufacturer_string') or 'Unnamed HID interface',
             f"{r['vendor_id']:04X}:{r['product_id']:04X}",
             f"{r.get('usage_page',0):04X} / {r.get('usage',0):04X}",r.get('interface_number','—')] for r in rows])

    def open_hid(self):
        index = self.hid_table.currentRow()
        if index<0:
            QMessageBox.information(self,'Select an interface','Scan, then select a controller HID interface first.')
            return
        self.latest_hid = None
        self.hid_bytes.clear()
        self.hid.command('open',self.hid_rows[index].copy())

    def hid_packet(self,packet):
        self.latest_hid = packet
        data = packet['data']
        source = packet.get('device',{})
        name = source.get('product_string') or 'HID interface'
        text = f"{name}\n{len(data)} bytes · {packet['reports']} reports read · {packet['seconds']:.1f} seconds\n\n"
        text += '\n'.join(f'{i:04X}  '+data[i:i+16].hex(' ').upper() for i in range(0,len(data),16))
        self.hid_bytes.setPlainText(text)

    def save_hid(self):
        if self.latest_hid is None:
            QMessageBox.information(self,'No report','Read a controller interface first.')
            return
        path,_ = QFileDialog.getSaveFileName(self,'Save HID report','hid-report.json','JSON (*.json)')
        if path:
            self.write_json(path,{'device':self.latest_hid.get('device',{}),
                                  'report_hex':self.latest_hid['data'].hex(),
                                  'reports_read':self.latest_hid['reports'],
                                  'seconds':self.latest_hid['seconds']})

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self, 'dashboard_bottom'):
            for plot in self.plots:
                plot.setMinimumHeight(180 if self.height() >= 900 else 140)
            self.dashboard_bottom.setDirection(QBoxLayout.TopToBottom if self.width() < 1000 else QBoxLayout.LeftToRight)
            self.dashboard_sidebar.setDirection(QBoxLayout.LeftToRight if self.width() >= 1280 else QBoxLayout.TopToBottom)

    def closeEvent(self,event):
        if self.calibration_panel.dialog:
            dialog = self.calibration_panel.dialog
            dialog.raise_()
            dialog.reject()
            event.ignore()
            return
        self.timer.stop()
        self.hid.requestInterruption()
        if not self.hid.wait(1500):
            self.statusBar().showMessage('Waiting for the HID driver to finish…')
            self.timer.start(8)
            event.ignore()
            QTimer.singleShot(500,self.close)
            return
        self.settings.setValue('geometry',self.saveGeometry())
        self.backend.close()
        event.accept()
