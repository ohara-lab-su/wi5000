# Changelog

[![en](https://img.shields.io/badge/lang-en-red.svg)](CHANGELOG.md) [![ja](https://img.shields.io/badge/lang-ja-yellow.svg)](CHANGELOG.ja.md)

[![GitHub](https://img.shields.io/badge/GitHub-ohara--lab--su%2Fwi5000-181717?logo=github)](https://github.com/ohara-lab-su/wi5000/) [![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Documentation-222222?logo=githubpages&logoColor=white)](https://ohara-lab-su.github.io/wi5000/en/) [![Ohara Lab](https://img.shields.io/badge/Ohara%20Lab-Home-4B5563?logo=homeassistant&logoColor=white)](https://ohara-lab-su.github.io/index.en.html)

## v0.2.6 (2026-12-24)

- bugfix
  <!-- modified by K.NAKADA (kengo.nakada@gmail.com,kengo.nakada@mat.shimane-u.ac.jp) -->

## v0.2.5 (2026-12-24)

- bugfix
  <!-- modified by K.NAKADA (kengo.nakada@gmail.com,kengo.nakada@mat.shimane-u.ac.jp) -->

## v0.2.4 (2026-12-22)

- Exposed the installed distribution version through the package
  `__version__` and `version.py`'s `version()`. Manage the version in
  pyproject.toml.
  <!-- modified by Kengo NAKADA (kengo.nakada@gmail.com) -->

## v0.2.3

- Moved the synchronous client from `client.py` to `sync_client.py`.
  If you imported the old module directly, use the existing public import
  `from wi5000.server_grpc import WI5000GrpcClient`.
- `is_busy(cip=True)` reads hardware signals on the host controlling the
  instrument in both local and remote use. Omit the argument to check whether
  a result is pending. Use `cip=True` for remote signal checks and pass a
  connected CIPDriver only for direct access.
- Status and measurement-start operations bind directly to the public
  `WI5000Ctrl` methods. Measurement exclusion, results, destination
  handling, and transfers retain their behavior.
- The gRPC examples leave channel management to the transport.
- Added `AsyncWI5000GrpcClient`. With `async_mode=True`, use the same
  `config=`, image reconstruction, client-side saving and run selection as
  the synchronous client. Await device operations to receive results.
- Run `python -m wi5000.install-pyi` with your IDE's Python after installation
  to update [DeviceProxy Factory completion](docs/en/setup.md) for both
  synchronous and asynchronous calls using `WI5000Ctrl` or `wi5000`.
- The `grpc` and `examples` extras now require `device-proxy-factory>=0.0.2`.
  Base dependencies, the synchronous default, measurements and transfers
  are unchanged.

## v0.2.2

### Changed

- The gRPC samples and [connection example](docs/en/setup.md) now import
  `wi5000.server_grpc` to register the device and use
  `device_proxy_factory.DeviceProxy` to create the client. The previous import
  remains available. The registered name `"WI5000Ctrl"`, alias `"wi5000"`,
  synchronous default and measurement calls are unchanged.
- Added `device-proxy-factory` to the `grpc` and `examples` extras.
  The base installation has the same dependencies as before.

## v0.2.1

### Added

- Use WI labels or custom names in output order in `ethernet.fields` and
  `ftp.fields` in `format.json`. Use `null` to skip a column. Existing qualified
  keys still work.
- `meas()` saves strings from the selected source in `result["fields"]`.
  Local and gRPC examples display the measurement number and named values
  after measurement and when reopening a saved record.

### Changed

- A timestamp (`日時`) spanning six columns from year to second now counts
  as one item. The example maps 12 columns to seven items. It stores cumulative
  inspection, OK and NG counts as integers in `hardware`. If the WI sends the
  overall judgment, insert `総合判定` at its position in the list.
- The [format guide](docs/en/format.md) shows how to copy `image_names` from
  automatic WI filenames and when the image set is complete. Image identifiers
  must match the WI filenames.

## v0.2.0

### Added

- Pass a local `WI5000Ctrl` or synchronous `DeviceProxy` to `WI5000ThreadCtrl`
  to check status during measurement. Its `meas()` returns a `Future` that
  delivers the result or exception. A worker rejects overlapping measurements.
- Use `example/local/get_mode.py` to check the mode without triggering.
  Running either controller module directly performs one measurement.

### Changed

- With no arguments, `is_busy()` reports whether `meas()` on the same instance
  is waiting for a result after TG acceptance. It clears when the Ethernet
  record arrives, even if image saving continues. Use `get_measurement_status()`
  for hardware signals.
- The gRPC server connects to the instrument at startup, runs measurements on
  a dedicated worker and waits for it to finish before disconnecting on shutdown.
  Start the server with `python3 example/run_server.py`.
- The default dependencies now include `pycomm3`, `PyYAML` and `xlogger-py`.
  The existing `[config]` and `[status]` extras remain available.
- The sample `format.json` defines eight Ethernet columns. Match the number
  and order of fields to the actual controller output.

### Fixed

- Control commands such as `get_mode()` connect automatically on first use.
  The connection remains open after measurement. Call `close()` locally or
  `close_channel()` on a synchronous proxy when finished.
- Column count, CSV syntax and type errors in TCP or FTP records no longer
  prevent image saving. The selected record and reason are retained in
  `result_lines` and `parse_error`. Ethernet timeouts report the incomplete
  byte count and expected terminator.

## v0.1.1

### Documentation

- Simplified the README installation instructions to `pip install wi5000`. The setup guide lists which computer needs each additional package for gRPC, direct connection examples, status queries and image display.
- Added a README example that checks the connection with `get_mode()` without triggering a capture. The example for retrieving the last measurement now passes the local server's IP address and port directly to `DeviceProxy`.
- Updated the measurement guide and the direct connection example instructions to run the examples with the installed package without setting `PYTHONPATH`.

## v0.1.0

### Added

- The synchronous `DeviceProxy` exposes the public operations of `WI5000Ctrl`. Measurement records and images stream to a matching timestamped directory on the client. Retry a transfer with `get_measurement_results(save_dir, run=directory_name)`.
- `get_last_measurement()` returns the latest measurement number, decision, measured values and NumPy image arrays from memory. Other clients can retrieve the same snapshot while the server retains it.
- Select image types and capture indices with `image_names` in `format.json`. The `result["image_paths"]` mapping associates each image name with its saved path.
- Added YAML settings through `Config`, type stubs for the synchronous client and factory, and the `config`, `images` and `grpc` extras. The server logs to the console and a daily rotating `server.log`.

### Migrating from v0.0.0

- Direct connection scripts and `format.json` moved to `example/local/`. The same script names under `example/` now use gRPC. Direct IP arguments remain available. Passing `config=` gives the entire configuration precedence over direct arguments.
- `get_images()` returns a tuple of paths in configured order. Check `image_names` before unpacking exactly two paths. Omitting it retains the HEIGHT, CONTRAST order. Existing saved records remain readable.
- The measurement examples now plot immediately. The old offline `plot.py` has been replaced by `example/plot_measurement.py`, which displays the last images from a running server. After a restart, use the saved record and BMP files.

## v0.0.0

### Added

- `WI5000Ctrl.meas()` prepares receivers, applies settings, issues a trigger, matches the image pair and saves the result. `set_meas_defaults()` sets defaults for subsequent inspections.
- `get_judgment_limits()` and `set_judgment_limits()` read and write item tolerances and verify changes by reading them back.
- FTP result files and Ethernet text records have separate column mappings. Each run saves the selected values and the output configuration.
- Added status queries, offline result display, operation tracing with XLogger and bilingual guides and API documentation.
- Run `plot.py` directly to view saved images with the inspection number, decision and available measurements. Each class now logs directly to XLogger.

### Migration notes

- In `WI5000Ctrl`, replace `host` with `wi_ip` and `local_ip` with `receiver_ip`. The driver's argument names remain unchanged.
- The controller's `get_mode()` now returns `"SETUP_MODE"` or `"RUN_MODE"` in place of integers 0 and 1. Pass the same names to `set_mode()`.
- Read the inspection decision from `result["result"]`. Loading a legacy `verdict` converts it in memory and leaves the saved file intact.
- `get_images()` handles incoming image pairs and previously saved images. Pass `result=` for saved images.
- The examples now share one INFO logger with all delegated classes. Read saved results through the instance method `wi.get_measurement_results(save_dir)`. Direct class calls are no longer supported.

[Getting started](README.md)
