"""Controller appearance selection, independent of input mappings."""
from dataclasses import dataclass
import re

@dataclass(frozen=True)
class Appearance:
    title: str
    face: tuple[str, str, str, str]
    sticks: tuple[tuple[int, int], tuple[int, int]]
    dpad: tuple[int, int]
    shell: str
    dark: bool = True

APPEARANCES = {
    'generic': Appearance('Generic gamepad', ('S','E','W','N'), ((205,225),(395,225)), (150,145), '#dce4ee', False),
    'ps3': Appearance('PS3 · DualShock 3', ('×','○','□','△'), ((215,220),(385,220)), (145,145), '#30343b'),
    'ps4': Appearance('PS4 · DualShock 4', ('×','○','□','△'), ((205,225),(395,225)), (145,150), '#313942'),
    'ps5': Appearance('PS5 · DualSense', ('×','○','□','△'), ((210,225),(390,225)), (145,150), '#f0f1f4', False),
    'xbox_360': Appearance('Xbox 360', ('A','B','X','Y'), ((155,145),(395,225)), (220,210), '#e3e5e2', False),
    'xbox_one': Appearance('Xbox One', ('A','B','X','Y'), ((155,145),(395,225)), (220,210), '#34383c'),
    'xbox_series': Appearance('Xbox Series X|S', ('A','B','X','Y'), ((155,145),(395,225)), (220,210), '#292e34'),
    'switch': Appearance('Nintendo Switch Pro', ('B','A','Y','X'), ((155,145),(395,225)), (220,210), '#42484e'),
}


def detect_appearance(vendor, product, name, catalog):
    """Prefer catalog identity. Names are only fallback appearance hints."""
    entry = catalog.lookup(vendor, product)
    if entry:
        # Navigation, Access, receivers and accessories do not have these shells.
        if vendor == 0x054c and product in (0x042f, 0x0e5f, 0x0ba0, 0x05c5):
            return 'generic', 'Accessory identity; generic view'
        family = entry['family']
        if family in APPEARANCES:
            return family, 'Device ID family'
        return 'generic', 'Device ID has no matching visual'
    text = re.sub(r'[^a-z0-9]+', ' ', name.lower()).strip()
    aliases = (
        ('ps5', ('dualsense', 'ps5', 'playstation 5')),
        ('ps4', ('dualshock 4', 'dualshock4', 'ps4', 'playstation 4')),
        ('ps3', ('dualshock 3', 'dualshock3', 'sixaxis', 'ps3', 'playstation 3')),
        ('xbox_series', ('xbox series',)),
        ('xbox_one', ('xbox one', 'xbox elite')),
        ('xbox_360', ('xbox 360', 'xbox360')),
        ('switch', ('switch pro', 'nintendo pro controller')),
    )
    for key, names in aliases:
        if any(re.search(r'\b'+re.escape(alias)+r'\b', text) for alias in names):
            return key, 'Controller name hint'
    return 'generic', 'Unknown or ambiguous model'
