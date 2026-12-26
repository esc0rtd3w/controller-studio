"""Read-only HID inventory and report inspection on a worker thread."""
import queue
import time
from PySide6.QtCore import QThread, Signal

class HIDWorker(QThread):
    inventory = Signal(object)
    packet = Signal(object)
    status = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.commands = queue.Queue()

    def run(self):
        try:
            import hid
        except ImportError:
            self.status.emit('HID inspector unavailable. Install hidapi and restart.')
            return
        handle = None
        source = {}
        latest = None
        count = 0
        published = time.monotonic()
        started = published
        while not self.isInterruptionRequested():
            try:
                action, payload = self.commands.get_nowait()
            except queue.Empty:
                action, payload = None, None
            try:
                if action == 'scan':
                    devices = hid.enumerate()
                    self.inventory.emit(devices)
                    self.status.emit(f'{len(devices)} HID interfaces found. Select a game controller interface.')
                elif action in ('open', 'close'):
                    if handle:
                        handle.close()
                        handle = None
                    latest, count = None, 0
                    if action == 'open':
                        candidate = hid.device()
                        try:
                            candidate.open_path(payload['path'])
                            candidate.set_nonblocking(True)
                        except Exception:
                            candidate.close()
                            raise
                        handle = candidate
                        source = {key: payload.get(key) for key in ('vendor_id','product_id','product_string','usage_page','usage','interface_number')}
                        started = time.monotonic()
                        self.status.emit('Reading input reports. No HID output or feature commands are sent.')
                    else:
                        self.status.emit('HID reader stopped.')
                if handle:
                    for _ in range(64):
                        report = handle.read(1024)
                        if not report:
                            break
                        latest = bytes(report)
                        count += 1
                    now = time.monotonic()
                    if latest is not None and now - published >= 0.05:
                        self.packet.emit({'data': latest, 'reports': count, 'seconds': now - started, 'device': source})
                        published = now
                        latest = None
            except Exception as error:
                self.status.emit(f'HID: {error}')
                if handle:
                    handle.close()
                    handle = None
            self.msleep(5)
        if handle:
            handle.close()

    def command(self, action, payload=None):
        self.commands.put((action, payload))
