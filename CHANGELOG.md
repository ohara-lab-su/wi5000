# Changelog

[![en](https://img.shields.io/badge/lang-en-red.svg)](CHANGELOG.md) [![ja](https://img.shields.io/badge/lang-ja-yellow.svg)](CHANGELOG.ja.md)

[![GitHub](https://img.shields.io/badge/GitHub-kengo--nakada%2Fwi5000-181717?logo=github)](https://github.com/kengo-nakada/wi5000/) [![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Documentation-222222?logo=githubpages&logoColor=white)](https://kengo-nakada.github.io/wi5000/en/) [![Ohara Lab](https://img.shields.io/badge/Ohara%20Lab-Home-4B5563?logo=homeassistant&logoColor=white)](https://ohara-lab-su.github.io/index.en.html)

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
