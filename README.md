# Controller Studio

Version 1.0.0

A Python desktop application for USB game controller diagnostics, with a clean Qt interface inspired by the paired stick views in DualShock Calibration GUI.

![Controller Studio preview](docs/controller-studio.webp)

## Windows quick start

1. Install **64-bit Python 3.10 or newer** (Python 3.12 recommended).
2. Extract the entire project ZIP into a writable folder.
3. Run **Setup_Windows.cmd** once. Internet access is needed to install dependencies.
4. Run **Start_Controller_Studio.cmd**.
5. Connect a controller with a USB **data** cable and select it from the device list.

The scripts use CMD and Python, with no PowerShell. Dependencies are isolated in `.venv`. Once installed, the application runs offline. The first dependency download includes Qt and can be sizable.

## Linux / macOS

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run.py
```

Linux requires a graphical desktop and permissions for input/HID devices. The HID inspector may require a device-specific udev rule. The SDL backend and native GUI are cross-platform; physical device behavior depends on the installed OS drivers. Windows is the intended primary user environment.

## What it does

- Hotplug discovery and selection of multiple connected controllers.
- Standard gamepad inputs through SDL, plus **all raw axes, buttons and hats exposed by SDL** for generic controllers, adapters, flight sticks and wheels.
- Detailed controller artwork with live input highlights, paired stick plots, traces, 10× zoom and trigger bars.
- Selectable device-information panel beside the controller: model, manufacturer/vendor, VID/PID, connection, input counts, power, SDL GUID and available HID descriptors.
- A visual reference zone that does not filter or alter the measured inputs.
- Three-second resting-center measurements: average offset and peak-to-peak jitter.
- Circularity capture with angular coverage and mean radial error.
- Raw axis minimum/maximum and button coverage since the last reset.
- Per-GUID custom axis assignments, inversion and trigger range selection.
- Separate low/high motor pulses and LED color requests through SDL where supported.
- Hardware stick-center and range calibration for USB DualShock 4 and standard DualSense, with a separate permanent-save action.
- Read-only HID interface inventory and input-report inspection.
- JSON session exports and individual HID report exports.
- A project-maintained USB identity catalog expanded with the bundled community SDL mapping database.

## Using the views

**Quick test:** select the pad, move each stick, press its buttons, and squeeze the triggers. The controller drawing automatically changes between PS3/DualShock 3, PS4/DualShock 4, PS5/DualSense, Xbox 360, Xbox One, Xbox Series, Nintendo Switch Pro and generic families. Each has its own shell, stick placement, button labels and applicable center controls. Buttons, stick caps, bumpers and trigger bars respond to mapped input.

**Controller visual:** leave Automatic selected for device-ID detection with recognizable-name fallback. The hint identifies how the visual was chosen. Use the dropdown to override an ambiguous or virtual device; overrides are remembered per GUID. Selecting another connected device updates the drawing immediately, even while paused. The visual changes appearance only and does not alter input mappings or measurement data. Third-party and Edge/Elite controllers use their family's standard front layout, not an exact manufacturer-specific shell or rear-paddle rendering. Unknown generic controls still appear in Raw inputs; they are not guessed onto the drawing.

**Device information:** the card beside the controller follows the selected device, independently of visual overrides. Manufacturer/vendor is identified from the USB vendor ID, not read as a manufacturer string from the device. HID manufacturer, product, serial, interface, usage, release and path fields are shown when the operating system exposes them. Unknown values are shown explicitly. SDL instance IDs and GUIDs are not hardware serial numbers. These details are included in session exports.

**Resting center:** release both sticks and click the three-second measurement button. The app reports the distance of the mean position from zero and peak-to-peak variation on each axis. This measures the driver-reported center; the measurement itself does not compensate for it.

**Circularity:** enable the checkbox and slowly rotate each stick around its outer gate, completing several full turns. There are 72 angular sectors. Error appears only once every sector has a sample outside the inner 20% radius. Error is the mean absolute difference between each sector's maximum observed radius and the unit circle, expressed as a percentage. Gate shape, driver filtering and deliberate movement affect the result; there is no universal pass/fail threshold. Disabling capture preserves the result; enabling it again starts fresh.

**Raw inputs:** use this for unusual layouts and controls missing from the drawing. Axis values are normalized driver values, not raw ADC readings. Hats display SDL coordinates (positive Y up); stick plots use positive Y down. Buttons are zero-indexed.

**Axis mapping:** automatic layout is preferred for recognized gamepads. Otherwise disable it, move a control while watching Raw inputs, and assign the corresponding raw axis. Choose the correct trigger range and invert if needed. Unassigned controls display as unavailable. Assignments apply to the stick/trigger measurements, not to games or the controller firmware. Changing assignment resets measurements. Devices with the same GUID share assignments.

**Outputs:** each motor request lasts 700 ms at 50% strength. Stop, pause, device switching and application exit request motor stop. An accepted driver call is not proof that a physical motor moved. LED changes are temporary device output commands; the app does not read or restore the previous color. The visual starts with the artwork's default blue lightbar and follows LED commands made during the current session.

**Calibration:** supports genuine USB DualShock 4 (`054C:05C4`, `054C:09CC`) and standard DualSense (`054C:0CE6`). Select the controller, open Calibration, choose its physical HID interface, and connect. If identical controllers have no serial number, unplug the others first. Keep the USB cable connected throughout each operation. Close browser calibration tools or other applications holding exclusive HID access.

Center calibration samples both sticks at rest: place the controller flat and leave the sticks untouched until completion. For range calibration, slowly rotate both sticks around their complete outer edges several times in both directions, release them, then finish. The finish action becomes available after 10 seconds; elapsed time alone does not guarantee full movement coverage.

Calibration starts only after temporary mode is verified. The calibration window is modeless: keep it open and switch to Quick test to check the result. **Save permanently** explicitly writes the current calibration into controller storage. There is no factory-backup/restore function. **Discard temporary calibration** resets the controller; it may disconnect briefly and require Rescan. Closing an idle session leaves temporary changes active until the controller powers off. Cancelling an active range session resets it. An error closes the calibration connection; power-cycle before retrying. If a save fails, its outcome is uncertain and must be checked after reconnection.

Other models, DualSense Edge and Bluetooth remain available for diagnostics, but not hardware calibration. A known device ID cannot prove genuine hardware. Unsupported reports or unexpected responses stop the operation. The HID inspector and motor/LED actions are unavailable while a calibration session is open.

**HID inspector:** scan, choose the game controller interface, then read it. This independent inspection path is not automatically matched to the selected SDL controller. Composite devices can have multiple interfaces. The display shows the latest packet and a report count, throttled for readability. It does not decode unknown report layouts or send HID feature/output commands. Stop reading before switching the device to an application that requires exclusive access.

**Export:** saves the selected device, mapping, latest sample, observed ranges/buttons, circularity and resting-center results. Software sample count is not USB polling rate or end-to-end latency. Exports are manual; the app does not create recordings automatically.

## Compatibility boundaries

No single user-space application can guarantee every USB controller and every feature. This project provides broad SDL support plus generic raw input and HID inspection without treating a known VID/PID as a guarantee of protocol support.

| Controller type | Available path | Requirements / limits |
| --- | --- | --- |
| DualShock 4, DualSense, DualSense Edge | SDL mapped gamepad, raw inputs, driver-supported rumble/LED | USB data connection; firmware and drivers affect exposed controls |
| DualShock 3 / PS3 Navigation | SDL/OS joystick if exposed; HID inventory | Windows may need a compatible installed driver; no driver is bundled |
| Xbox 360 / One / Series, compatible third-party pads | SDL gamepad or joystick | Compatible OS driver; XInput interfaces may not appear in HID inventory |
| Nintendo, 8BitDo and other mapped gamepads | SDL mappings and raw input | Device mode affects identity and layout |
| Generic pads, adapters, wheels, flight sticks | All exposed raw axes/buttons/hats; custom stick/trigger axes | Standard gamepad drawing may be unavailable; wheel force-feedback is not implemented |
| HID-only device not recognized by SDL | Read-only interface inventory and hex reports | Input protocol is not decoded automatically |

Gyroscope/accelerometer units, touch coordinates, DualSense adaptive-trigger effects, audio haptics, and firmware updates are not implemented in this release. Hardware calibration is limited to the USB Sony models listed above. If a driver exposes additional controls as axes/buttons, those remain visible in Raw inputs. 

## Troubleshooting

- **No device:** try a known data cable, another USB port, the controller's Home button, and Rescan. Confirm the controller is visible to the OS first.
- **Duplicate pads or unexpected mappings:** Steam Input, DS4Windows and similar tools may expose virtual devices or hide the physical one. Select the intended instance or close the intermediary application for direct measurements.
- **Unknown pad:** use Raw inputs and assign axes manually. The catalog is an identity reference, not a connection allowlist.
- **HID open fails:** the driver, permissions or another application may prevent access. SDL input can still work independently.
- **Measurements paused after an input error:** reconnect/rescan, then clear Pause.
- **Rumble/LED unavailable:** unsupported output is reported by the GUI; input diagnostics remain available.
- **Linux Qt startup error:** install your distribution's Qt/XCB runtime dependencies or use a supported desktop session.

## Project organization

- `controller_studio/backends/` — SDL input/output and read-only HID transport.
- `controller_studio/models.py` — input snapshots and measurement calculations.
- `controller_studio/catalog.py` — identification data access.
- `controller_studio/ui/` — Qt window, plots, drawing and styling.
- `controller_studio/data/` — controller identities, SDL mappings and mapping license.
- `docs/` — source attribution and extension notes.

Application settings are stored through Qt's normal per-user settings facility (the user registry on Windows). 

This project is distributed under GPL-3.0-or-later; third-party data retains its accompanying license. See `LICENSE` and `docs/SOURCES.md`.

