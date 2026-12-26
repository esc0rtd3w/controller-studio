# Sources and attribution

## USB identity catalog

`controller_studio/data/devices.json` contains the project's curated hardware identities. At startup, the catalog also adds distinct USB VID/PID pairs represented by the bundled SDL mapping database. These records are identification hints only; they do not claim protocol support or hardware authenticity.

## SDL GameControllerDB

https://github.com/mdqinc/SDL_GameControllerDB

Bundled snapshot retrieved 2026-11-12: 2,283 mapping records across supported platforms, not a count of distinct hardware models. Mappings remain under the upstream zlib license included at `controller_studio/data/SDL_GameControllerDB-LICENSE.txt`.

Snapshot SHA-256: `a2299ef257b68c62b9fcce39fc59b5fb3a5a7068214f766a96c21595b55a11c3`.

## Runtime libraries

- pygame-ce / SDL: https://pyga.me/ and https://github.com/libsdl-org/SDL — gamepad mappings, generic joystick input and supported outputs.
- PySide6 / Qt: https://doc.qt.io/qtforpython-6/ — native desktop GUI.
- cython-hidapi: https://github.com/trezor/cython-hidapi — HID enumeration and read-only report access.

Dependencies are installed separately from their upstream packages, which retain their own licenses.

## Interface reference

https://dualshock-tools.github.io/
https://github.com/dualshock-tools/dualshock-tools.github.io

The paired stick presentation informed the interface. Controller artwork is attributed separately below. The calibration protocol adaptation is described below. Stick plots use Qt vector primitives; controller artwork is attributed below.


## Controller artwork

https://github.com/AL2009man/Gamepad-Asset-Pack

Controller templates are adapted from Al Lopez’s Gamepad Asset Pack, commit `a6d1113b0b3b2438bbbcb08a33f9a25eb2391d7c`. The upstream MIT license and copyright notice are included at `controller_studio/data/controllers/LICENSE.txt`. Controller brands and logos belong to their respective owners; upstream notes that some artwork is based on official graphics.

The DualShock 4 v2, DualSense, Xbox 360 White, Xbox One Black, Xbox Series Black and Switch Pro templates use their corresponding Controller Asset Pack SVGs. The DualShock 3 template uses the Connection Icon Pack silhouette, with added control details. Embedded reference images and editor metadata were removed. Live overlays and movable stick caps are supplied by Controller Studio. The generic template is original to this application.

Exact upstream asset paths are recorded in `controller_studio/data/controllers/sources.json`.


## Hardware calibration

https://github.com/dualshock-tools/dualshock-tools.github.io

The DS4 and standard DualSense calibration sequences in `backends/calibration.py` are adapted from `js/controllers/ds4-controller.js`, `ds5-controller.js`, `base-controller.js` and `js/controller-manager.js`, commit `f957fccbd37ae508e2c5f7fbf272f26811a131ed`. The MIT license and upstream copyright are preserved in `controller_studio/data/DualShock-Tools-LICENSE.txt`.

The Python implementation derives feature-report sizes from each device's HID descriptor, validates responses, performs HID operations on a dedicated thread, and separates temporary calibration from permanent save. It does not include the website's analytics, firmware updater, or unrelated device commands.
