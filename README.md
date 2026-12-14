# wi5000 v0.0.0

[![en](https://img.shields.io/badge/lang-en-red.svg)](README.md) [![ja](https://img.shields.io/badge/lang-ja-yellow.svg)](README.ja.md)

[![GitHub](https://img.shields.io/badge/GitHub-kengo--nakada%2Fwi5000-181717?logo=github)](https://github.com/kengo-nakada/wi5000/) [![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Documentation-222222?logo=githubpages&logoColor=white)](https://kengo-nakada.github.io/wi5000/en/) [![Ohara Lab](https://img.shields.io/badge/Ohara%20Lab-Home-4B5563?logo=homeassistant&logoColor=white)](https://ohara-lab-su.github.io/index.en.html)

Control a KEYENCE WI-5000 series instrument from Python. `WI5000Ctrl.meas()` prepares the receivers, sends one trigger and saves the inspection decision, configured measurements, height image and contrast image for the same inspection.

**`result["result"]` is `True` for a pass and `False` for a fail.** A missing image pair or a communication failure raises an exception.

## Installation

Use Python 3.9 or later. Run one command from the repository root.

| Use case | Command |
|---|---|
| Basic control, FTP transfers and reading saved results | `python3 -m pip install .` |
| Basic features and EtherNet/IP status queries | `python3 -m pip install '.[status]'` |
| All examples and image display | `python3 -m pip install '.[examples]'` |

The scripts and `format.json` are in the repository's `example/` directory.

## Before running

- The local tests used Python 3.12.11. All three examples use `xlogger-py`. Status queries require `pycomm3` and image display requires `matplotlib`.
- Follow [Connection and controller setup](docs/en/setup.md). Verify **normal capture and external Ethernet triggering**. With internal triggering, entering run mode starts acquisition. Use the empty-password example only on an isolated instrument LAN.
- [example/format.json](example/format.json) expects one TCP record and two FTP images. No columns are named yet. If the controller sends only images, set both `enabled` flags to `false` as described in [Output mapping](docs/en/format.md).

## Run one inspection

From the repository root, run Python with `PYTHONPATH=src`. Both this snippet and `meas.py` trigger an inspection. Choose one for a single inspection.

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

## Examples

| Task | Command from the repository root |
|---|---|
| [Measure and save](example/meas.py) | `PYTHONPATH=src python3 example/meas.py` |
| [Check capture or processing status](example/is_busy.py) | `PYTHONPATH=src python3 example/is_busy.py` |
| [Display the latest saved result and images](example/get_measurement_results.py) | `PYTHONPATH=src python3 example/get_measurement_results.py` |

Each successful run writes `measurement.json`, height and contrast BMPs, and `run.log` under `example/results/<timestamp>/`. The viewer reads the saved files offline. A `False` status alone tells you neither the inspection decision nor whether a particular inspection finished.

[plot.py](example/plot.py) provides the plotting helper. Run it directly with `PYTHONPATH=src python3 example/plot.py`.

## Further reading

[Measurement and results](docs/en/measurement.md) · [API reference](docs/en/api.md) · [Output mapping examples](docs/en/format.md) · [Changelog](CHANGELOG.md)

The current code has been tested with simulated local communications. The controller's output columns, FTP result transfer behavior and EtherNet/IP signal mapping still need hardware verification.

With Sphinx, MyST-Parser and sphinx-rtd-theme installed, run `bash docs/build.sh` to generate the documentation in `docs/_build/html/`.
