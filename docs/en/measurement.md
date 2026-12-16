# Measurement and results

[![en](https://img.shields.io/badge/lang-en-red.svg)](https://ohara-lab-su.github.io/wi5000/en/measurement.html) [![ja](https://img.shields.io/badge/lang-ja-yellow.svg)](https://ohara-lab-su.github.io/wi5000/ja/measurement.html)

[![GitHub](https://img.shields.io/badge/GitHub-ohara--lab--su%2Fwi5000-181717?logo=github)](https://github.com/ohara-lab-su/wi5000/) [![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Documentation-222222?logo=githubpages&logoColor=white)](https://ohara-lab-su.github.io/wi5000/en/) [![Ohara Lab](https://img.shields.io/badge/Ohara%20Lab-Home-4B5563?logo=homeassistant&logoColor=white)](https://ohara-lab-su.github.io/index.en.html)

## Run one inspection

Complete [controller setup](setup.md) and run this example from the repository root. Each invocation issues one trigger.

```python
from pathlib import Path

from x_logger import XLogger

from wi5000 import WI5000Ctrl
from wi5000.config import Config

config = Config("example/config_wi5000.yml")
logger = XLogger(log_level=config.LOGGER_LEVEL, logger_name=config.CLIENT_LOGGER_NAME)
wi = WI5000Ctrl(config=config, logger=logger)
try:
    result = wi.meas(Path("example/local/results"))
    logger.info(f"Inspection passed = {result['result']}")
    images = wi.get_last_measurement()["images"]
finally:
    wi.close()
```

`meas()` starts the FTP receiver, enters run mode if needed and applies the settings. After trigger acceptance it waits for an image set with matching timestamp, counter and decision, plus any enabled text outputs. The default shared timeout is 60 seconds.

## Change inspection settings

This example starts another inspection. Switching programs discards unsaved changes. Replace the example values after checking the controller's tools, items, units and tolerances.

```python
wi.set_meas_defaults(program=(1, 2), condition=1, delay_ms=10)
try:
    result = wi.meas(Path("example/local/results"), delay_ms=0, limits=[(1, 8087, -0.01, 0.01)])
finally:
    wi.close()
```

| Argument | Meaning |
|---|---|
| `program` | (SD card 1–2, program 0–999). Switches only when different |
| `condition` | Execution condition 0–99. Selects which tools run |
| `delay_ms` | Capture delay 0–999 ms. No readback |
| `limits` | List of (tool, item ID, lower, upper). Item 8087 is mean height H. Changes are read back |

Each explicit argument takes precedence over the corresponding `set_meas_defaults()` value, followed by the current controller setting. Here 0 ms applies to this run and 10 ms remains the default. Calling `set_meas_defaults()` without arguments clears Python defaults. Controller settings are not restored automatically. When switching to another program, specify its tolerances or pass `limits=[]` to skip writing limits.

The head reference distance is 18 mm. The Z range is ±0.7 mm in standard mode and ±0.35 mm in high-speed mode. WI-001, WI-004 and WI-010 have square fields of view with sides of 1, 4 and 10 mm respectively. Check actual spacing during installation. Configure the reference plane, measurement region, detection surface, thresholds and tools contributing to the overall decision on the WI. H is height relative to the reference plane. Z uses the head reference distance as its origin.

## Decision, activity and completion

| Question | What to read |
|---|---|
| Did the part pass? | `result["result"]` maps OK in the image names to True and NG to False. Conflicting decisions raise an exception |
| Is a result pending? | Use `wi.is_busy()`. Read hardware signals with `wi.get_measurement_status()` |
| What confirmed completion? | `result["completion"]` is `image_pair` for the default selection and `images` otherwise. With a connected `cip`, the controller must also be running with both busy signals off, adding the suffix `_and_idle` |
| Where are the values? | `measurements` holds measurements, `judgments` numeric decisions, `hardware` counters and `metadata` timestamps and similar information |

## Read values by column name

`meas()` returns strings in `result["fields"]` under the names in the
[format configuration](format.md). The example includes no tool values, so
`measurements` can be empty even when `hardware` contains the cumulative
counts and `metadata` contains the timestamp.

```python
for name, value in result.get("fields", {}).items():
    logger.info(f"{name} = {value}")
if result.get("parse_error"):
    logger.warning(f"{result['parse_error']} {result['result_lines']}")
```

`get_measurement_results()` reads the original saved record. Changing
`format.json` does not add `fields` to earlier records.

## Querying a pending measurement

`is_busy()` returns `True` while `meas()` on the same controller waits for a
result after TG acceptance. It clears on receipt of the first complete Ethernet
record, before image matching, saving and inspection checks finish. With Ethernet
text disabled it waits for the configured images and any required FTP result.
Failures also clear the flag. Use the return value of `meas()` to confirm success
and the inspection decision.

Pass a local `WI5000Ctrl` or a synchronous `DeviceProxy` to `WI5000ThreadCtrl`.
Both `meas.py` examples start one measurement and log changes in the pending
state on the main thread. The server runs the measurement on a dedicated worker
and answers status queries through separate RPCs. On the client, the future
returns the measurement dictionary after image and record transfer completes.

Running `example/local/is_busy.py` separately creates a new instance and returns
`False`. With gRPC, another client connected to the same server can query it.

Use this example in place of `result = wi.meas(save_dir)` to trigger once.
Reuse the same `wi`, `logger` and `save_dir`. A short wait may pass between polls.

```python
from time import sleep

from wi5000 import WI5000ThreadCtrl

worker = WI5000ThreadCtrl(wi, logger=logger)
try:
    future = worker.meas(save_dir)
    while not future.done():
        logger.debug(f"Busy = {worker.is_busy()}")
        sleep(0.01)
    result = future.result()
finally:
    worker.shutdown()
```

After `shutdown()`, the controller still holds the result. For direct access,
call `wi.close()` when finished. With gRPC, use `wi.close_channel()`.

## Retrieve results from the same inspection

The dictionary returned by `meas()` describes the saved inspection. Continue with `wi` and `result` from the example above. The following calls issue no triggers.

```python
paths = wi.get_images(result=result)
last = wi.get_last_measurement()
if last["measurement_number"] != result["measurement_number"]:
    raise RuntimeError("A newer inspection is available")
for name, image in last["images"].items():
    logger.info(f"{name} {image.shape} {image.dtype}")
    logger.info(f"Saved at {result['image_paths'][name]}")
```

`last` contains `measurement_number`, `result`, `measurements` and `images`. Another client can replace the latest snapshot by measuring again. To retrieve a specific run over gRPC, pass the timestamped server directory name as `run=`. The measurement number is a controller counter and is separate from the directory name.

## Reopen a saved inspection

`python3 example/local/get_measurement_results.py` reads the latest `example/local/results/<timestamp>/measurement.json` and checks all BMP paths. The viewer does not convert pixel values to physical heights.

Both `meas.py` scripts call their local `plot_measurement()` function after measurement. They use `wi.get_last_measurement()` to obtain the last inspection number, decision, measurements and `images`, a dictionary of NumPy arrays keyed by type and capture index. BMPs are decoded at measurement time. No result is available before a measurement, during acquisition, after a failed transfer from the instrument or after restart. Image retrieval uses NumPy and Pillow. Plotting uses Matplotlib.

If the latest run has no JSON file, the reader does not substitute an older result. Check `run.log` and `example/local/meas.log` for TG acceptance, transfers and exceptions. An uncertain response does not cause an automatic retry. Calling `meas()` again starts a new inspection.

See manual 96M16364, sections 4-3, 4-6, 4-72, 6-3, 6-18, 9-7–9-12, 10-2 and 10-5.
