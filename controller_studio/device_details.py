"""Human-readable device identity without opening another device handle."""
VENDORS = {
    0x0079: 'DragonRise', 0x045e: 'Microsoft', 0x046d: 'Logitech',
    0x054c: 'Sony', 0x057e: 'Nintendo', 0x0738: 'Mad Catz',
    0x0e6f: 'PDP', 0x0f0d: 'HORI', 0x146b: 'NACON',
    0x1532: 'Razer', 0x1bad: 'Harmonix', 0x20d6: 'PowerA',
    0x24c6: 'BDA / PowerA', 0x2dc8: '8BitDo', 0x3285: 'NACON',
    0x9886: 'Astro Gaming',
}


def describe_device(info, catalog, power=None):
    vendor, product = info.get('vendor_id'), info.get('product_id')
    entry = catalog.lookup(vendor, product)
    details = {
        'model': entry['name'] if entry else info.get('name') or 'Not reported',
        'manufacturer': VENDORS.get(vendor, 'Not identified'),
        'manufacturer_source': 'USB vendor ID lookup' if vendor in VENDORS else 'Unavailable',
        'device_name': info.get('name') or 'Not reported',
        'vendor_id': f'{vendor:04X}' if vendor is not None else 'Not reported',
        'product_id': f'{product:04X}' if product is not None else 'Not reported',
        'connection': info.get('connection') or 'Not reported',
        'instance_id': info.get('instance_id'),
        'guid': info.get('guid') or 'Not reported',
        'input_mode': 'Mapped gamepad' if info.get('mapped') else 'Generic joystick',
        'axes': info.get('axes', 0), 'buttons': info.get('buttons', 0),
        'hats': info.get('hats', 0), 'power': power or 'Not reported',
    }
    details.update(_hid_details(vendor, product))
    return details


def _hid_details(vendor, product):
    """Add non-invasive HID descriptors when the platform exposes them.

    SDL does not expose a serial, HID path, usage or firmware release in its
    joystick object. hidapi can enumerate those descriptors without opening an
    interface; failures are intentionally reported as unavailable.
    """
    if vendor is None or product is None:
        return {}
    try:
        import hid
        rows = hid.enumerate(vendor, product)
    except Exception:
        return {}
    if not rows:
        return {}
    row = next((item for item in rows if item.get('usage_page') == 1), rows[0])

    def text(value):
        if value in (None, '', b''):
            return 'Not reported'
        if isinstance(value, bytes):
            return value.decode(errors='replace')
        return str(value)

    usage_page = row.get('usage_page')
    usage = row.get('usage')
    usage_text = 'Not reported'
    if usage_page is not None and usage is not None:
        usage_text = f'{usage_page:04X}:{usage:04X}'
    release = row.get('release_number')
    return {
        'hid_manufacturer': text(row.get('manufacturer_string')),
        'hid_product': text(row.get('product_string')),
        'serial_number': text(row.get('serial_number')),
        'hid_interface': row.get('interface_number', 'Not reported'),
        'hid_usage': usage_text,
        'release_number': f'{release:04X}' if isinstance(release, int) else text(release),
        'hid_path': text(row.get('path')),
    }
