"""Compact, selectable identity card beside the live controller."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGroupBox, QGridLayout, QLabel


class DeviceInfoPanel(QGroupBox):
    def __init__(self):
        super().__init__('Device information')
        # Keep the card compact. A single tall form makes the neighboring
        # controller artwork expand with the device-detail count and get
        # clipped in a maximized dashboard. Two label/value pairs per row keep
        # all reported fields visible without changing the visual's scale.
        form = QGridLayout(self)
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(5)
        form.setColumnStretch(1, 1)
        form.setColumnStretch(3, 1)
        self.values = {}
        fields = (
                ('model', 'Model'), ('manufacturer', 'Manufacturer / vendor'),
                ('device_name', 'Device name'), ('ids', 'Vendor ID : Product ID'),
                ('hid_manufacturer', 'HID manufacturer'), ('hid_product', 'HID product'),
                ('serial_number', 'Serial number'), ('release_number', 'HID release'),
                ('connection', 'Connection'), ('instance_id', 'Device instance'),
                ('hid_interface', 'HID interface'), ('hid_usage', 'HID usage'),
                ('inputs', 'Inputs'), ('input_mode', 'Input mode'),
                ('power', 'Power'), ('led_color', 'LED color'), ('guid', 'GUID'), ('hid_path', 'HID path'))
        for row, offset in enumerate(range(0, len(fields), 2)):
            for column, (key, title) in enumerate(fields[offset:offset + 2]):
                base = column * 2
                name = QLabel(title)
                name.setObjectName('deviceFieldName')
                value = QLabel('—')
                value.setTextFormat(Qt.PlainText)
                value.setWordWrap(True)
                value.setTextInteractionFlags(Qt.TextSelectableByMouse)
                self.values[key] = value
                form.addWidget(name, row, base)
                form.addWidget(value, row, base + 1)
        self.values['manufacturer'].setToolTip('Manufacturer/vendor identified from the USB vendor ID. This is not a device-reported manufacturer string.')
        self.values['instance_id'].setToolTip('SDL instance identifier for this connection; not a hardware serial number.')
        self.values['guid'].setToolTip('SDL device/mapping identifier; not a unique hardware serial number.')
        self.values['hid_path'].setToolTip('Read-only path reported by hidapi. It may be unavailable or change when the device is reconnected.')

    def set_details(self, details):
        if details is None:
            for value in self.values.values():
                value.setText('—')
            self.values['model'].setText('No controller connected')
            return
        values = dict(details)
        values['ids'] = f"{details['vendor_id']} : {details['product_id']}"
        values['inputs'] = f"{details['axes']} axes · {details['buttons']} buttons · {details['hats']} hats"
        for key, label in self.values.items():
            value = values.get(key)
            label.setText(str(value) if value is not None else 'Not reported')

    def set_power(self, power):
        self.values['power'].setText(power or 'Not reported')

    def set_led_color(self, color):
        self.values['led_color'].setText(color or 'Not set')
