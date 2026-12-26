"""Identification hints, independent of input protocol support."""
import json
import re
from pathlib import Path
DATA = Path(__file__).parent / 'data'


def _family_for_name(name):
    """Return a visual family only when the mapped name is unambiguous."""
    text = re.sub(r'[^a-z0-9]+', ' ', name.casefold()).strip()
    aliases = (
        ('ps5', ('dualsense', 'ps5', 'playstation 5')),
        ('ps4', ('dualshock 4', 'dualshock4', 'ps4', 'playstation 4')),
        ('ps3', ('dualshock 3', 'dualshock3', 'sixaxis', 'ps3', 'playstation 3')),
        ('xbox_series', ('xbox series', 'series x s')),
        ('xbox_one', ('xbox one', 'xbox elite')),
        ('xbox_360', ('xbox 360', 'xbox360')),
        ('switch', ('switch pro', 'nintendo pro controller', 'joy con', 'joy con')),
    )
    for family, names in aliases:
        if any(re.search(r'\b' + re.escape(alias) + r'\b', text) for alias in names):
            return family
    return 'generic'


def _load_sdl_usb_identities(existing):
    """Add distinct USB IDs represented by the bundled SDL mappings."""
    path = DATA / 'gamecontrollerdb.txt'
    if not path.exists():
        return []

    discovered = {}
    for line in path.read_text(encoding='utf-8', errors='replace').splitlines():
        if not line or line.startswith('#'):
            continue
        fields = line.split(',', 2)
        if len(fields) < 2:
            continue
        vendor, product, bus = guid_identity(fields[0])
        if bus != 'USB' or not vendor or not product:
            continue
        key = (vendor, product)
        if key in existing or key in discovered:
            continue
        name = fields[1].strip() or f'USB game controller {vendor:04X}:{product:04X}'
        discovered[key] = {
            'profile': f'sdl_usb_{vendor:04x}_{product:04x}',
            'name': name,
            'family': _family_for_name(name),
            'vendor_id': vendor,
            'product_id': product,
        }
    return [discovered[key] for key in sorted(discovered)]


class Catalog:
    def __init__(self):
        self.entries = json.loads((DATA / 'devices.json').read_text(encoding='utf-8'))
        known = {(row['vendor_id'], row['product_id']) for row in self.entries}
        self.entries.extend(_load_sdl_usb_identities(known))
        self.index = {(row['vendor_id'], row['product_id']): row for row in self.entries}

    def lookup(self, vendor, product):
        return self.index.get((vendor, product))


def guid_identity(guid):
    """Decode only SDL's bus/VID/PID GUID layout, not name-based legacy GUIDs."""
    try:
        raw = bytes.fromhex(guid)
        if len(raw) != 16 or raw[6:8] != b'\0\0' or raw[10:12] != b'\0\0':
            return None, None, None
        bus = int.from_bytes(raw[0:2], 'little')
        if bus not in (3, 5):
            return None, None, None
        vendor = int.from_bytes(raw[4:6], 'little')
        product = int.from_bytes(raw[8:10], 'little')
        return (vendor or None, product or None, {3: 'USB', 5: 'Bluetooth'}[bus])
    except ValueError:
        return None, None, None
