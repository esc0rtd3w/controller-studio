"""Guided USB calibration with explicit device selection and permanent save."""
import time
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QWidget, QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                              QPushButton, QComboBox, QMessageBox, QGroupBox)
from ..backends.calibration import CalibrationWorker, PRODUCTS
from .live_sticks import LiveSticks


class CalibrationDialog(QDialog):
    def __init__(self, info, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Controller calibration')
        self.resize(760, 780)
        self.busy = False
        self.connected = False
        self.active = False
        self.changed = False
        self.closing = False
        layout = QVBoxLayout(self)
        title = QLabel('USB stick calibration')
        title.setObjectName('title')
        layout.addWidget(title)
        hint = QLabel('Select the physical controller below. Calibration changes its stick response in all applications. '
                      'Temporary changes can be discarded by powering the controller off; permanent save is a separate step.')
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.devices = QComboBox()
        layout.addWidget(self.devices)
        self.path = QLabel()
        self.path.setWordWrap(True)
        self.path.setTextFormat(Qt.PlainText)
        layout.addWidget(self.path)
        self.devices.currentIndexChanged.connect(self.show_identity)
        self.connect_button = QPushButton('Connect selected USB device')
        self.connect_button.clicked.connect(self.open_device)
        layout.addWidget(self.connect_button)
        actions = QHBoxLayout()
        self.center = QPushButton('Calibrate stick centers')
        self.center.clicked.connect(self.start_center)
        self.range = QPushButton('Calibrate stick range')
        self.range.clicked.connect(self.start_range)
        actions.addWidget(self.center)
        actions.addWidget(self.range)
        layout.addLayout(actions)
        self.live_sticks = LiveSticks()
        layout.addWidget(self.live_sticks)
        self.status = QLabel('Finding supported USB devices…')
        self.status.setWordWrap(True)
        self.status.setMinimumHeight(75)
        layout.addWidget(self.status)
        row = QHBoxLayout()
        self.finish = QPushButton('Finish range calibration')
        self.finish.clicked.connect(lambda: self.run_action('range_end', 'Applying temporary range calibration…'))
        self.save = QPushButton('Save permanently…')
        self.save.clicked.connect(self.save_permanently)
        row.addWidget(self.finish)
        row.addWidget(self.save)
        layout.addLayout(row)
        self.discard = QPushButton('Discard temporary calibration')
        self.discard.clicked.connect(lambda: self.run_action('reset', 'Resetting the controller to discard temporary calibration…'))
        layout.addWidget(self.discard)
        self.close_button = QPushButton('Close')
        self.close_button.clicked.connect(self.reject)
        layout.addWidget(self.close_button)
        self.info = info
        self.worker = CalibrationWorker(self)
        self.worker.result.connect(self.completed)
        self.worker.axes.connect(self.live_sticks.update_axes)
        self.worker.finished.connect(self.worker_finished)
        self.countdown = QTimer(self)
        self.countdown.setInterval(100)
        self.countdown.timeout.connect(self.update_controls)
        self.countdown.start()
        self.worker.start()
        self.run_action('scan', 'Finding supported USB devices…')

    def show_identity(self):
        item = self.devices.currentData()
        path = item.get('path', b'') if item else b''
        self.path.setText(path.decode(errors='replace') if isinstance(path, bytes) else str(path))
        self.update_controls()

    def update_controls(self):
        ready = not self.busy and not self.closing
        self.devices.setEnabled(ready and not self.connected)
        self.connect_button.setEnabled(ready and not self.connected and self.devices.currentData() is not None)
        self.center.setEnabled(ready and self.connected and not self.active)
        self.range.setEnabled(ready and self.connected and not self.active)
        remaining = max(0, getattr(self, 'range_after', 0) - time.monotonic())
        self.finish.setEnabled(ready and self.active and remaining == 0)
        self.finish.setText(f'Finish available in {remaining:.1f} s' if self.active and remaining else 'Finish range calibration')
        self.save.setEnabled(ready and self.connected and self.changed and not self.active)
        self.close_button.setEnabled(ready)
        self.discard.setEnabled(ready and self.connected and self.changed and not self.active)

    def run_action(self, action, message, payload=None):
        self.busy = True
        self.status.setText(message)
        self.update_controls()
        self.worker.command(action, payload)

    def open_device(self):
        self.run_action('open', 'Checking calibration reports and temporary mode…', self.devices.currentData())

    def start_center(self):
        if QMessageBox.question(self, 'Center calibration', 'Place the controller flat and release both sticks. Keep them untouched until calibration finishes. Ready?',
                                QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) == QMessageBox.Yes:
            self.run_action('center', 'Leave both sticks untouched. Sampling their resting centers…')

    def start_range(self):
        self.run_action('range_begin', 'Starting range calibration…')

    def save_permanently(self):
        if QMessageBox.warning(self, 'Save controller calibration',
                               'This writes the current calibration to the controller’s nonvolatile storage. '
                               'Verify both sticks in Quick test first. This app cannot restore the previous factory calibration. Save now?',
                               QMessageBox.Save | QMessageBox.Cancel, QMessageBox.Cancel) == QMessageBox.Save:
            self.run_action('save', 'Saving calibration. Keep the USB cable connected…')

    def completed(self, action, result):
        self.busy = False
        if not result['ok']:
            if action == 'close':
                QMessageBox.warning(self, 'Reset not confirmed', 'Power-cycle the controller to leave calibration mode and discard unsaved changes.')
            self.connected = self.active = self.changed = False
            message = 'Calibration stopped: ' + result['error'] + '\nPower-cycle the controller before retrying.'
            if action == 'save':
                message += ' The permanent-save result is uncertain; verify it after reconnection.'
            self.status.setText(message)
            self.update_controls()
            return
        value = result['value']
        if action == 'scan':
            for item in value:
                serial = item.get('serial_number') or 'serial not reported'
                self.devices.addItem(f"{PRODUCTS[item['product_id']]} · 054C:{item['product_id']:04X} · {serial}", item)
            matching = [i for i, item in enumerate(value) if item['product_id'] == self.info.get('product_id')]
            self.devices.setCurrentIndex(matching[0] if len(matching) == 1 else -1)
            self.status.setText('Choose the physical device and connect. If identical devices have no serial, unplug the others first.' if value else 'No supported Sony USB interface found. Use a USB data cable and close applications that hide or exclusively open the device.')
        elif action == 'open':
            self.connected = True
            self.status.setText(value + ' connected. Temporary calibration mode verified. Choose center or range calibration.')
        elif action == 'center':
            self.changed = True
            self.status.setText('Temporary center calibration applied. Check the live plots before saving permanently.')
        elif action == 'range_begin':
            self.active = True
            self.range_after = time.monotonic() + 10
            self.status.setText('Slowly rotate BOTH sticks around their full outer edges several times, in both directions. Do not press L3/R3. Then release them and finish. Finish becomes available after 10 seconds.')
            self.live_sticks.reset()
        elif action == 'range_end':
            self.active = False
            self.changed = True
            self.status.setText('Temporary range calibration applied. Check full travel and resting centers before saving permanently.')
        elif action == 'reset':
            self.connected = self.changed = False
            self.status.setText('Reset requested. Rescan in Quick test after the controller reconnects, then reopen calibration if needed.')
        elif action == 'save':
            self.changed = False
            self.status.setText('Save command completed and temporary mode restored. Reconnect and verify that the calibration persists.')
        self.update_controls()

    def reject(self):
        if self.busy or self.closing:
            return
        if self.active:
            if QMessageBox.question(self, 'Cancel range calibration', 'Cancel and reset the controller? This discards all unsaved calibration in this session.',
                                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                return
        self.closing = True
        self.status.setText('Closing calibration connection…')
        self.update_controls()
        self.worker.command('close')

    def worker_finished(self):
        super().reject()

    def closeEvent(self, event):
        event.ignore()
        self.reject()


class CalibrationPanel(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.dialog = None
        layout = QVBoxLayout(self)
        box = QGroupBox('Hardware stick calibration')
        body = QVBoxLayout(box)
        for text in (
            'USB PS4 DualShock 4 (054C:05C4 / 09CC) and PS5 DualSense (054C:0CE6).',
            'Calibrate resting centers and full stick range using the controller’s own calibration commands. Changes affect games and other applications.',
            'Start with temporary calibration. Keep this session open, switch to Quick test to inspect the result, then save permanently only when satisfied.',
            'Xbox, PS3, generic controllers, DualSense Edge and Bluetooth calibration are not supported by this verified hardware protocol.'):
            label = QLabel(text)
            label.setWordWrap(True)
            body.addWidget(label)
        self.launch = QPushButton('Open PS4 / PS5 USB calibration…')
        self.launch.clicked.connect(self.open_calibration)
        body.addWidget(self.launch)
        layout.addWidget(box)
        layout.addStretch()

    def open_calibration(self):
        if self.dialog:
            self.dialog.show()
            self.dialog.raise_()
            self.dialog.activateWindow()
            return
        device = self.window.device
        name = (device.name or '').lower() if device else ''
        recognized_name = 'dualsense' in name or 'dualshock 4' in name
        recognized_id = bool(device and device.vendor == 0x054c and device.product in PRODUCTS)
        if not device or device.bus != 'USB' or not (recognized_id or recognized_name):
            QMessageBox.information(self, 'Calibration unavailable', 'Select a USB PS4 DualShock 4 or PS5 DualSense first.')
            return
        self.window.stop_output()
        self.window.hid.command('close')
        for index in range(self.window.tabs.count()):
            if self.window.tabs.tabText(index) == 'HID inspector':
                self.window.tabs.setTabEnabled(index, False)
        for control in (self.window.low, self.window.high, self.window.led_button):
            control.setEnabled(False)
        self.dialog = CalibrationDialog(device.info(), self.window)
        self.dialog.finished.connect(self.closed)
        self.dialog.show()

    def closed(self):
        self.dialog.deleteLater()
        self.dialog = None
        for index in range(self.window.tabs.count()):
            self.window.tabs.setTabEnabled(index, True)
        for control in (self.window.low, self.window.high, self.window.led_button):
            control.setEnabled(self.window.device is not None)
        self.window.reset_measurements()
