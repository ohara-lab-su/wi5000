# wi5000 v0.2.4

[![en](https://img.shields.io/badge/lang-en-red.svg)](README.md) [![ja](https://img.shields.io/badge/lang-ja-yellow.svg)](README.ja.md)

[![GitHub](https://img.shields.io/badge/GitHub-ohara--lab--su%2Fwi5000-181717?logo=github)](https://github.com/ohara-lab-su/wi5000/) [![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Documentation-222222?logo=githubpages&logoColor=white)](https://ohara-lab-su.github.io/wi5000/en/) [![Ohara Lab](https://img.shields.io/badge/Ohara%20Lab-Home-4B5563?logo=homeassistant&logoColor=white)](https://ohara-lab-su.github.io/index.en.html)

Control a KEYENCE WI-5000 from Python locally or over gRPC. `meas()` sends one trigger and saves the decision, measurements and images for that inspection. **`result["result"]` is `True` for a pass and `False` for a fail.** Communication failures and conflicting decisions raise exceptions.

## Installation

Requires Python 3.9 or later.

```bash
pip install wi5000
```

See [setup](docs/en/setup.md) for optional packages for gRPC and image display.

## Check the connection

Read the controller mode from a Python session without triggering a capture. Set `wi_ip` to the controller address and `receiver_ip` to the instrument PC address.

```pycon
>>> from wi5000 import WI5000Ctrl
>>> wi = WI5000Ctrl(wi_ip="192.168.10.20", receiver_ip="192.168.10.30")
>>> try:
...     mode = wi.get_mode()
... finally:
...     wi.close()
...
>>> mode
'RUN_MODE'
```

The first control command opens the connection. The same instance reuses it
until you call `close()`. In setup mode the controller returns `'SETUP_MODE'`.

## Before measuring

1. Follow [connection and controller setup](docs/en/setup.md). Select normal capture and external Ethernet triggering. Enable automatically named image output on every inspection. With internal triggering, switching to run mode starts acquisition.
2. Check [config_wi5000.yml](example/config_wi5000.yml). The example connects to the WI at `192.168.10.20:8500`. The WI sends images by FTP to the instrument PC at `192.168.10.30:2121`. Passing `config=` gives the whole configuration precedence, including defaults for omitted settings. Omit it to supply IP addresses directly.
3. Match [format.json](example/local/format.json) to the controller outputs. The example waits for HEIGHT, CONTRAST and one TCP record.
   List text columns in WI output order separately in `ethernet.fields` and
   `ftp.fields`. The example maps 12 columns to seven items because `日時` spans
   six columns from year to second. Read the cumulative count as a zero-padded
   string from `result["fields"]["累積測定回数"]` or as an integer from
   `result["hardware"]["total_measurements"]`.
   For images alone, set both `ethernet.enabled` and `ftp.enabled` to `false`. See [column order and image names](docs/en/format.md).

## Copy `image_names` from WI filenames

**Each entry in `image_names` must match a WI image identifier.** Enable
automatic naming under Display/Output Settings → Image Output. Copy the part
between `_IMG_` and the final `_OK.bmp` or `_NG.bmp` into
[format.json](example/local/format.json) in uppercase.

| Filename sent by the WI | Entry in `image_names` |
|---|---|
| `261216_190227_0000000069_IMG_HEIGHT_NG.bmp` | `HEIGHT` |
| `261216_190227_0000000069_IMG_CONTRAST_NG.bmp` | `CONTRAST` |

For these two images, use the default setting.

```json
{ "image_names": ["HEIGHT", "CONTRAST"] }
```

Include any capture suffix exactly as written, such as `HEIGHT_1`. An empty
list, duplicates, aliases such as `"surface"` and lowercase names such as
`"height"` raise `ValueError`. Text columns in `fields` can have custom names.

The list length determines how many images Python waits for. It leaves the WI
capture count unchanged. Each `meas()` call sends a single trigger.

## Run the examples

Follow the [setup guide](docs/en/setup.md) and run the examples from the repository root. **Both `meas.py` scripts trigger an inspection. Choose only one for each inspection.**

| Task | Local | gRPC |
|---|---|---|
| Start the server on the instrument PC | Unnecessary | `python3 example/run_server.py` |
| Check the mode without triggering | `python3 example/local/get_mode.py` | `wi.get_mode()` |
| Measure, save and display | `python3 example/local/meas.py` | `python3 example/meas.py` |
| Check for a pending result | `python3 example/local/is_busy.py` | `python3 example/is_busy.py` |
| Read the latest saved record | `python3 example/local/get_measurement_results.py` | `python3 example/get_measurement_results.py` |
| Redisplay the last images | Call `get_last_measurement()` on the same instance | `python3 example/plot_measurement.py` |

The default gRPC address is `127.0.0.1:50051` for one computer. On separate computers, set `SERVER_HOST` and `SERVER_IP` to a reachable IP address of the instrument PC. Use a trusted isolated LAN. The gRPC service lacks authentication and encryption, and FTP uses plain text.

The gRPC server connects to the WI at startup and keeps the connection open
until shutdown. The server logs to the console and `server.log`, rotating daily with 30 backups. Relative `SERVER_LOG_DIR` paths resolve from the YAML file. An omitted, null or missing directory selects the working directory at startup.

## DeviceProxy Factory code completion

wi5000 v0.2.3 includes `install-pyi.py`. The `grpc` and `examples` extras
each install `device-proxy-factory>=0.0.2`. pip does not update completion
automatically. After installation, run this with the Python used by your IDE.

```bash
python -m wi5000.install-pyi
```

This updates the return types for `WI5000Ctrl` and its alias `wi5000`,
preserving other devices. Run it again when switching Python environments
or when registered names or client types change. Skip it on normal startup.

For either name, omitting `async_mode` or passing `False` selects
`WI5000GrpcClient`. Passing `True` selects `AsyncWI5000GrpcClient`.
Both clients support image and record transfer. See [setup](docs/en/setup.md)
for asynchronous use with `async_mode=True` and `await wi.get_last_measurement()`.

## Inspect the last run from Python

After an inspection completes on a server running on this computer, retrieve the decision and image dimensions without triggering again. See the [local measurement example](docs/en/measurement.md) for direct control.

Import `wi5000.server_grpc` to register the WI-5000 with gRPC. Passing
`"WI5000Ctrl"` to the shared `device_proxy_factory.DeviceProxy` creates
a synchronous client by default.

```python
from x_logger import XLogger
# from wi5000.server_grpc import DeviceProxy
import wi5000.server_grpc  # noqa: F401
from device_proxy_factory import DeviceProxy

logger = XLogger(log_level="info", logger_name="wi5000_client")
wi = DeviceProxy("WI5000Ctrl", server_ip="127.0.0.1", server_port=50051, logger=logger)
last = wi.get_last_measurement()

logger.info(f"Measurement {last['measurement_number']}, passed={last['result']}")
for name, image in last["images"].items():
    logger.info(f"{name} {image.shape} {image.dtype}")
```

## Read results

- `meas(save_dir)` creates a timestamped directory containing `measurement.json`, the configured BMPs, `run.log` and any FTP result file. Local runs use `example/local/results/`. With gRPC the instrument PC uses `example/server_results/` and the client uses `example/results/`.
- `get_last_measurement()["images"]` maps image names to NumPy arrays. Height BMP pixels represent display values. The library does not convert them to physical heights. The next measurement or a server restart clears the snapshot.
- `get_measurement_results(save_dir)` retrieves the latest saved record. `get_images(result=result)` returns saved paths. After a transfer failure, [retrieve a specific run](docs/en/setup.md). Repeating `meas()` after an uncertain response can trigger another inspection.
- Both `meas.py` examples use [WI5000ThreadCtrl](docs/en/measurement.md#querying-a-pending-measurement)
  to query the pending state during a local or gRPC measurement.
- `is_busy()` reports a pending result for `meas()` on the same instance. The standalone local `is_busy.py` creates a new instance and returns `False`. A value of `False` establishes neither completion nor a pass. On a synchronous proxy, `close()` closes the shared device connection.

## Guides

[Measurements and results](docs/en/measurement.md) · [API reference](docs/en/api.md) · [Output formats](docs/en/format.md) · [Local examples in Japanese](example/local/example_README.md) · [Changelog](CHANGELOG.md)

Check the output columns, FTP record format and status signal mapping on your controller. With Sphinx, MyST-Parser and sphinx-rtd-theme installed, run `bash docs/build.sh` to generate the guides in `docs/_build/html/`.

## Author

K.NAKADA (kengo.nakada@gmail.com,kengo.nakada@mat.shimane-u.ac.jp)

K.OHARA (ohara@mat.shimane-u.ac.jp)
