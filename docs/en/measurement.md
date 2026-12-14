# Measurement and results

[![en](https://img.shields.io/badge/lang-en-red.svg)](https://kengo-nakada.github.io/wi5000/en/measurement.html) [![ja](https://img.shields.io/badge/lang-ja-yellow.svg)](https://kengo-nakada.github.io/wi5000/ja/measurement.html)

[![GitHub](https://img.shields.io/badge/GitHub-kengo--nakada%2Fwi5000-181717?logo=github)](https://github.com/kengo-nakada/wi5000/) [![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Documentation-222222?logo=githubpages&logoColor=white)](https://kengo-nakada.github.io/wi5000/en/) [![Ohara Lab](https://img.shields.io/badge/Ohara%20Lab-Home-4B5563?logo=homeassistant&logoColor=white)](https://ohara-lab-su.github.io/index.en.html)

## Run one inspection

Complete [controller setup](setup.md) and run this example from the repository root. Each invocation issues one trigger.

```python
from pathlib import Path

from x_logger import XLogger

from wi5000 import WI5000Ctrl

logger = XLogger(log_level="info", logger_name="wi5000_client")
wi = WI5000Ctrl(
    wi_ip="192.168.10.20",
    receiver_ip="192.168.10.30",
    receiver_port=2121,
    receiver_user="wi",
    receiver_password="",
    format_file=Path("example/format.json"),
    logger=logger,
)
result = wi.meas(Path("example/results"))
logger.info(f"Inspection passed = {result['result']}")
height, contrast = wi.get_images(result=result)
```

`meas()` starts the FTP receiver, enters run mode if needed and applies the settings. After trigger acceptance it waits for an image pair with matching timestamp, counter and decision, plus any enabled text outputs. The default shared timeout is 60 seconds.

## Change inspection settings

This example starts another inspection. Switching programs discards unsaved changes. Replace the example values after checking the controller's tools, items, units and tolerances.

```python
wi.set_meas_defaults(program=(1, 2), condition=1, delay_ms=10)
result = wi.meas(Path("example/results"), delay_ms=0, limits=[(1, 8087, -0.01, 0.01)])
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
| Is the controller busy now? | `wi.is_busy()` includes exposure or processing, including command processing |
| What confirmed completion? | `result["completion"]` normally contains `image_pair`. With a connected `cip`, the controller must also be running with both busy signals off, yielding `image_pair_and_idle` |
| Where are the values? | `measurements` holds measurements, `judgments` numeric decisions, `hardware` counters and `metadata` timestamps and similar information |

## Reopen a saved inspection

`PYTHONPATH=src python3 example/get_measurement_results.py` reads the latest `example/results/<timestamp>/measurement.json` and both BMPs. It creates `preview.png` if absent. The viewer does not convert pixel values to physical heights.

Run `PYTHONPATH=src python3 example/plot.py` for the plot alone. It shows the height and contrast images with the inspection number, decision and any recorded measurements. With Agg, it prints the preview path without opening a window. Existing previews are preserved.

If the latest run has no JSON file, the reader does not substitute an older result. Check `run.log` and `example/meas.log` for TG acceptance, transfers and exceptions. An uncertain response does not cause an automatic retry. Calling `meas()` again starts a new inspection.

See manual 96M16364, sections 4-3, 4-6, 4-72, 6-3, 6-18, 9-7–9-12, 10-2 and 10-5.
