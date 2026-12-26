# Extending controller support

Keep device recognition, transport and UI behavior independent.

## Device identities

`controller_studio/data/devices.json` contains a profile identifier, display name, family, numeric vendor ID and numeric product ID. Add an identity without claiming that its protocol or all outputs are implemented. SDL remains free to open unknown controllers.

## Mappings

The bundled `gamecontrollerdb.txt` is loaded by SDL at startup through `SDL_GAMECONTROLLERCONFIG_FILE`. Update it from SDL_GameControllerDB together with its license, or set that environment variable externally to an alternate database. Mappings are platform-specific. The UI's axis assignments only affect local measurement views and are saved by SDL GUID; they do not create SDL button mappings.

## Backends

`SDLBackend` owns device lifetime and hotplug updates on the GUI thread. Device selection uses instance IDs, not enumeration indices. `Device.sample()` returns a `Snapshot`; generic joystick data remains available independently of mapped gamepad data. Input is sampled by an 8 ms Qt timer and rendered approximately every 32 ms. Those intervals are scheduling targets, not measured USB report intervals.

`HIDWorker` owns its HID handle on its worker thread. Commands cross a queue; inventory, status and packets return through Qt signals. Reads are nonblocking and bounded. Unknown HID bytes remain uninterpreted. A future protocol-specific backend should match the exact device and transport, validate report ID and length before decoding, and expose unsupported capabilities explicitly.

Do not derive device identity by matching only a friendly name. SDL GUIDs use different formats for some devices; the catalog decoder only handles the bus/VID/PID layout for USB and Bluetooth. XInput or virtual GUIDs can legitimately have no reported vendor/product.

## Measurement integrity

Reference-zone and zoom controls affect drawing only. Custom assignment/inversion affects the measurement view; raw input remains original. A mapping change or selected-device change clears accumulated measurements. Circularity is a per-sector peak-radius metric, and missing sectors prevent a final error value. It is not a calibration operation.

## Controller visuals

`visuals.py` selects a family by catalog identity, then a recognizable controller-name hint. Unknown or ambiguous names use the generic view. `ui/controller_view.py` draws the family shell and mapped input overlays. A per-GUID override in the GUI changes appearance only. Device selection refreshes appearance even while sampling is paused. Accessory identities without a matching shell use generic visuals.

Artwork lives in `data/controllers/*.svg`; `layouts.json` maps standard SDL button indices, stick caps and triggers to SVG element IDs or normalized regions. Preserve SVG IDs when editing artwork. Overlay bounds are transformed into the root viewBox. Templates and overlays are cached on first use and require no network access. Each family must supply two stick references and two trigger references.

`device_details.py` formats identity fields independently of the visual family. Vendor labels are USB VID lookups; avoid describing these as device-reported manufacturer strings.

## Calibration transport

`backends/calibration.py` owns a separate HID connection on `CalibrationWorker`. Only enumerated USB Sony VID/PID pairs in `PRODUCTS` are accepted. Feature report lengths come from the descriptor; replies must have the expected ID, size and status. Calibration requires verified temporary mode. Permanent save is a distinct action after a completed center/range operation. Protocol errors invalidate the connection and prevent further writes. Do not extend the allowlist without validating the model-specific sequence and replies.
