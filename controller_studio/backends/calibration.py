"""Sony USB stick calibration using the DualShock Tools feature protocol."""
import queue
import time
from PySide6.QtCore import QThread, Signal

PRODUCTS = {
    0x05c4: 'DualShock 4 (PS4)',
    0x09cc: 'DualShock 4 v2 (PS4)',
    0x0ce6: 'DualSense (PS5)',
}


def feature_lengths(descriptor):
    """Return report lengths including the report ID from HID global items."""
    data = bytes(descriptor)
    offset, size, count, report = 0, 0, 0, 0
    stack, bits = [], {}
    while offset < len(data):
        prefix = data[offset]
        offset += 1
        if prefix == 0xfe:
            if offset + 2 > len(data):
                raise ValueError('Truncated HID descriptor')
            length = data[offset]
            offset += 2 + length
            if offset > len(data):
                raise ValueError('Truncated HID descriptor')
            continue
        length = (0, 1, 2, 4)[prefix & 3]
        if offset + length > len(data):
            raise ValueError('Truncated HID descriptor')
        value = int.from_bytes(data[offset:offset + length], 'little')
        offset += length
        kind, tag = (prefix >> 2) & 3, prefix >> 4
        if kind == 1:
            if tag == 7:
                size = value
            elif tag == 8:
                report = value
            elif tag == 9:
                count = value
            elif tag == 10:
                stack.append((size, count, report))
            elif tag == 11:
                if not stack:
                    raise ValueError('Invalid HID global stack')
                size, count, report = stack.pop()
        elif kind == 0 and tag == 11:
            bits[report] = bits.get(report, 0) + size * count
    return {key: (value + 7) // 8 + 1 for key, value in bits.items()}


class CalibrationDevice:
    def __init__(self, info):
        import hid
        if info.get('vendor_id') != 0x054c or info.get('product_id') not in PRODUCTS:
            raise ValueError('Calibration is available only for supported Sony USB models.')
        if info.get('bus_type') != 1:
            raise ValueError('Calibration requires a directly connected USB controller.')
        self.ds4 = info['product_id'] in (0x05c4, 0x09cc)
        self.handle = hid.device()
        self.active = None
        self.changed = False
        try:
            self.handle.open_path(info['path'])
            self.handle.set_nonblocking(True)
            self.lengths = feature_lengths(self.handle.get_report_descriptor())
            required = {0x08: 4, 0x11: 3, 0x90: 4, 0x91: 4, 0x92: 4, 0xa0: 7} if self.ds4 else {0x80: 7, 0x81: 5, 0x82: 4, 0x83: 4}
            if any(key not in self.lengths or not minimum <= self.lengths[key] <= 1024 for key, minimum in required.items()):
                raise ValueError('The device does not expose the expected calibration reports.')
            self.require_temporary()
        except Exception:
            self.handle.close()
            raise

    def send(self, report, values):
        length = self.lengths[report]
        data = bytes([report, *values])
        if len(data) > length:
            raise ValueError('Unexpected feature report size')
        packet = data.ljust(length, b'\0')
        if self.handle.send_feature_report(packet) != len(packet):
            raise IOError('The controller did not accept the complete feature report.')

    def receive(self, report):
        data = bytes(self.handle.get_feature_report(report, self.lengths[report]))
        if len(data) != self.lengths[report] or data[0] != report:
            raise IOError(f'Incomplete or unexpected report 0x{report:02X}')
        return data

    def require_temporary(self):
        if self.ds4:
            self.send(0x08, [0xff, 0, 12])
            locked = self.receive(0x11)[1] == 1
        else:
            self.send(0x80, [3, 3])
            locked = self.receive(0x81)[1:5] == bytes.fromhex('03030201')
        if not locked:
            raise IOError('Temporary calibration mode could not be verified. Power-cycle the controller and reconnect before continuing.')

    def step(self, action, kind):
        report = 0x90 if self.ds4 else 0x82
        self.send(report, [action, 1, kind])
        if self.ds4:
            time.sleep(.2)
        response = 0x91 if self.ds4 else 0x83
        status = 2 if action == 2 else 1
        if self.receive(response)[:4] != bytes([response, 1, kind, status]):
            raise IOError('The controller rejected the calibration step.')
        if self.ds4 and self.receive(0x92)[:4] != bytes([0x92, 1, kind, 1 if action == 2 else 0xff]):
            raise IOError('The controller reported an unsuccessful calibration result.')

    def center(self):
        self.require_temporary()
        self.active = 'center'
        time.sleep(1.5)
        self.step(1, 1)
        for _ in range(5):
            time.sleep(.1)
            self.step(3, 1)
        self.step(2, 1)
        self.active = None
        self.changed = True

    def range_begin(self):
        self.require_temporary()
        self.active = 'range'
        self.step(1, 2)

    def range_end(self):
        if self.active != 'range':
            raise ValueError('Range calibration has not started.')
        self.step(2, 2)
        self.active = None
        self.changed = True

    def save(self):
        if self.active or not self.changed:
            raise ValueError('Complete a calibration before saving.')
        self.require_temporary()
        try:
            if self.ds4:
                self.send(0xa0, [10, 2, 0x3e, 0x71, 0x7f, 0x89])
            else:
                self.send(0x80, [3, 2, 101, 50, 64, 12])
                self.receive(0x81)
        finally:
            if self.ds4:
                self.send(0xa0, [10, 1, 0])
            else:
                self.send(0x80, [3, 1])
                self.receive(0x81)
        self.require_temporary()
        self.changed = False

    def reset(self):
        self.send(0xa0 if self.ds4 else 0x80, [4, 1, 0] if self.ds4 else [1, 1])
        self.active = None
        self.changed = False

    def close(self):
        self.handle.close()


class CalibrationWorker(QThread):
    result = Signal(str, object)
    axes = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.commands = queue.Queue()

    def command(self, action, payload=None):
        self.commands.put((action, payload))

    def run(self):
        device = None
        try:
            while True:
                try:
                    action, payload = self.commands.get(timeout=.02)
                except queue.Empty:
                    if device:
                        try:
                            latest = None
                            for _ in range(32):
                                packet = device.handle.read(64)
                                if not packet:
                                    break
                                if len(packet) == 64 and packet[0] == 1:
                                    latest = [(value - 127.5) / 127.5 for value in packet[1:5]]
                            if latest is not None:
                                self.axes.emit(latest)
                        except Exception as error:
                            device.close()
                            device = None
                            self.result.emit('input', {'ok': False, 'error': str(error)})
                    continue
                try:
                    if action == 'close':
                        if device and device.active:
                            device.reset()
                        break
                    if action == 'scan':
                        import hid
                        result = [d for d in hid.enumerate(0x054c, 0) if d.get('product_id') in PRODUCTS
                                  and d.get('bus_type') == 1 and d.get('usage_page') == 1 and d.get('usage') in (4, 5)]
                    elif action == 'open':
                        if device:
                            device.close()
                            device = None
                        device = CalibrationDevice(payload)
                        result = PRODUCTS[payload['product_id']]
                    else:
                        if not device:
                            raise ValueError('Connect a calibration device first.')
                        getattr(device, action)()
                        if action == 'reset':
                            device.close()
                            device = None
                        result = True
                    self.result.emit(action, {'ok': True, 'value': result})
                except Exception as error:
                    if device:
                        device.close()
                        device = None
                    self.result.emit(action, {'ok': False, 'error': str(error)})
                    if action == 'close':
                        break
        finally:
            if device:
                device.close()
