# Connection and controller setup

[![en](https://img.shields.io/badge/lang-en-red.svg)](https://ohara-lab-su.github.io/wi5000/en/setup.html) [![ja](https://img.shields.io/badge/lang-ja-yellow.svg)](https://ohara-lab-su.github.io/wi5000/ja/setup.html)

[![GitHub](https://img.shields.io/badge/GitHub-ohara--lab--su%2Fwi5000-181717?logo=github)](https://github.com/ohara-lab-su/wi5000/) [![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Documentation-222222?logo=githubpages&logoColor=white)](https://ohara-lab-su.github.io/wi5000/en/) [![Ohara Lab](https://img.shields.io/badge/Ohara%20Lab-Home-4B5563?logo=homeassistant&logoColor=white)](https://ohara-lab-su.github.io/index.en.html)

## Environment

Requires Python 3.9 or later.

```bash
pip install wi5000
```

The default installation includes `pycomm3` for status queries, `PyYAML` for
configuration and `xlogger-py` for logging. `is_busy()` needs no device connection.
Enable EtherNet/IP for hardware queries via `get_measurement_status()`.

| Task | Computer | Command |
|---|---|---|
| Retrieve the latest image arrays (NumPy and Pillow) | Instrument PC | `pip install 'wi5000[images]'` |
| Measure and display locally (`example/local/meas.py`) | Instrument PC | `pip install 'wi5000[images]' matplotlib` |
| Run the gRPC server and client with image support | Both computers | `pip install 'wi5000[grpc]'` |
| Run all examples, including measurement and display over gRPC | Each computer running the examples | `pip install 'wi5000[examples]'` |

Both `wi5000[grpc]` and `wi5000[examples]` include `grpc-frame` and
`device-proxy-factory`. Local control requires neither package.

To install from a local checkout, run `pip install .` from the repository root
in the Python environment you use for the examples. Use
`pip install '.[examples]'` to include dependencies for all examples.

## Connection settings

The local measurement and status scripts, gRPC server and clients read `example/config_wi5000.yml` at startup. When you pass `config`, its settings take precedence over all corresponding arguments, including IP addresses and ports. Fields omitted from YAML use Config defaults. Omit `config` to use direct arguments. Restart the affected process after editing.

- `SERVER_HOST` is the gRPC bind address and `SERVER_IP` is the address the client connects to. Both use `SERVER_PORT`. The RPC deadline `TIMEOUT` is in seconds. Use null for no deadline.
- `WI_IP`, `WI_PORT` and `WI_TIMEOUT` configure controller commands. Use `WI_DELIMITER` for CR or CRLF and `FTP_ENCODING` for the FTP encoding. `FTP_PORT` is the controller port for retrieving stored files.
- `RECEIVER_IP` is the instrument computer's source and receive address. `RECEIVER_PORT`, `RECEIVER_USER` and `RECEIVER_PASSWORD` configure incoming FTP transfers. Keep credentials on the instrument computer. The client only needs gRPC and logging settings.
- `FORMAT_FILE` resolves relative to the YAML file. Output columns remain in `local/format.json`.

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

In the example below, check that your IDE infers `WI5000GrpcClient` for
`wi` and `bool` for `wi.is_busy()`. Passing `async_mode=False` keeps the same type.
Passing `async_mode=True` selects `AsyncWI5000GrpcClient`.
If `install-pyi` or `update_device_stub` is missing, run
`python -m pip show wi5000 device-proxy-factory grpc-frame` with your IDE's
Python. Check the locations, required versions above and gRPC dependencies.
See the [API reference](api.md).

The following query uses a running server. It checks whether
`meas()` on that server is waiting for a result.

Import `wi5000.server_grpc` to register the WI-5000 with gRPC. Passing
`"WI5000Ctrl"` to the shared `device_proxy_factory.DeviceProxy` creates
a synchronous client by default.

```python
from wi5000.config import Config
# from wi5000.server_grpc import DeviceProxy
import wi5000.server_grpc  # noqa: F401
from device_proxy_factory import DeviceProxy
from x_logger import XLogger

config = Config("example/config_wi5000.yml")
logger = XLogger(log_level=config.LOGGER_LEVEL, logger_name=config.CLIENT_LOGGER_NAME)
wi = DeviceProxy("WI5000Ctrl", config=config, logger=logger)
busy = wi.is_busy()
logger.info(f"Busy = {busy}")
```

To query the same status asynchronously, keep the imports, `config` and
`logger` above and replace the client creation and query with this code.

```python
import asyncio

wi = DeviceProxy("WI5000Ctrl", config=config, logger=logger, async_mode=True)
busy = asyncio.run(wi.is_busy())
logger.info(f"Busy = {busy}")
```

Client creation is synchronous. Await device operations.
`await wi.meas(save_dir)` triggers once and returns after saving the images
and record on the client. `await wi.get_last_measurement()` retrieves image
arrays without triggering. Cancelling the wait does not stop the instrument.
Do not repeat a measurement if trigger acceptance is uncertain.

## Connection direction

| Purpose | Initiator → destination | Role in the example |
|---|---|---|
| Commands and measurement records | Mac `192.168.10.30` → WI `192.168.10.20:8500` | One TCP connection carries command replies and measurement records |
| Automatic FTP transfers | WI → Mac `192.168.10.30:2121` | The WI is the client. `meas()` starts the receiving server |
| Files stored on the controller | Mac → WI `192.168.10.20:21` | `list_files()` lists the directory and `download_file()` retrieves a stored file |

These addresses and ports are example settings. Direct transfers do not require SD2, an external drive or a permanent FTP service on the Mac. FTP is unencrypted. Use an empty password only on an isolated instrument LAN.

## Controller checklist

1. In the capture settings, select external Ethernet triggering and normal capture under advanced settings. Internal triggering starts repeated capture upon entering run mode. Multiple capture requires several inputs per measurement.
2. Under environment settings, external I/O, FTP, configure the outbound client for the Mac IP, port 2121, passive mode, user `wi` and the password used by the example. The WI's own listening port is a separate setting.
3. In display/output settings, configure image output for FTP, every inspection and automatic naming. Match the selected outputs to `image_names`. Exclude competing triggers and pending transfers.
4. For numerical values or judgments, select the desired items in the Ethernet and FTP output screens and [map the columns](format.md). Close the settings dialogs.

## Check the connection without capturing

```python
from x_logger import XLogger

from wi5000 import WI5000Ctrl
from wi5000.config import Config

config = Config("example/config_wi5000.yml")
logger = XLogger(log_level=config.LOGGER_LEVEL, logger_name=config.CLIENT_LOGGER_NAME)
wi = WI5000Ctrl(config=config, logger=logger)
try:
    logger.info(f"Echo = {wi.echo()}, controller time = {wi.get_controller_time()}")
    logger.info(f"Mode = {wi.get_mode()}")
finally:
    wi.close()
```

`echo()` verifies that EC returns the string sent. The default reply `WI5000` is the test string. It cannot establish the device model or trigger readiness. Continue to [Measurement and results](measurement.md).

See WI-5000 user manual 96M16364, sections 3-4–3-5, 6-6, 6-13–6-14, 8-2–8-4, 9-6, 9-17 and 9-20.

## Run a local example

Use `python3 example/local/get_mode.py` to check the mode without triggering.
Each command below triggers once. Choose one per inspection. Results go into
a timestamped directory under `example/local/results/`.

| Task | Command |
|---|---|
| Measure synchronously | `python3 src/wi5000/wi5000_ctrl.py` |
| Query pending status during measurement | `python3 src/wi5000/wi5000_thread_ctrl.py` |
| Query status during measurement and display images | `python3 example/local/meas.py` |

## Measure over gRPC and view images on the client

Prepare the example environment on both computers. Check external triggering and controller outputs before starting the server. Only the measurement command below triggers an inspection. Running the local measurement example as well triggers a second inspection.

| Task | Command |
|---|---|
| Start on the instrument Mac | `python3 example/run_server.py` |
| Measure once, save and display on the client | `python3 example/meas.py` |
| Query status on the client | `python3 example/is_busy.py` |
| Retrieve the latest run again | `python3 example/get_measurement_results.py` |
| Redisplay images from server memory | `python3 example/plot_measurement.py` |

The default `127.0.0.1:50051` works on one computer. For separate computers, set both `SERVER_HOST` and `SERVER_IP` in the YAML file to the Mac address reachable by the client. Use only a trusted isolated LAN because the service has no authentication or encryption. The instrument sends FTP data separately to `192.168.10.30:2121`.

The instrument PC logs the configuration path, endpoints, listener startup, state changes, measurement number, inspection decision, duration, transfer counts and sizes, errors and shutdown to the console and `server.log`. The first entry after midnight rotates the log. Up to 30 backups are retained.

The server opens the WI control connection before accepting requests.
If it cannot connect, startup fails. The connection stays open across
client sessions.
Check the client for local save completion after the server finishes sending.

Set `SERVER_LOG_DIR` to an existing directory. Relative paths resolve from the YAML file. If the setting is omitted, null or points to a missing directory, the server writes `server.log` in the working directory used to launch it.

The server reads `example/local/format.json` and keeps originals in `example/server_results/`. Under `example/results/` the client saves the matching timestamped directory with the measurement record, all configured BMPs, log and optional FTP result file. To redisplay the last measurement, run `python3 example/plot_measurement.py` while the server is running. Any connected client can retrieve the last images from server memory without triggering, transferring files or writing a preview.

Both synchronous and asynchronous clients expose every public `WI5000Ctrl` method. `wi.close()` closes the shared device connection on the server.

For a direct address, use `wi = DeviceProxy("WI5000Ctrl", server_ip="127.0.0.1", server_port=50051, logger=logger)`. When you supply `cip`, the server reads EtherNet/IP status locally. The connection object stays on the client.

The paths passed to `download_file()` and `start_ftp_server()` belong to the client. The latter starts the FTP receiver on the server. Call `receive_file()` or `get_images()` to transfer received files to the client. `get_images(result=...)` checks previously saved images locally.

Use the default arguments for anonymous device FTP. For named downloads, match `FTP_USER` and `FTP_PASSWORD` on both PCs. For standalone reception, match `RECEIVER_USER` and `RECEIVER_PASSWORD`. Pass the matching values to the method. The client checks them locally and the server uses its own settings. No credentials travel in the RPC. Automatic reception in `meas()` uses only the server configuration.

Concurrent measurements are rejected. If a transfer fails, retrieve the server directory by name with `wi.get_measurement_results(save_dir, run="20261214_123045_123456")` without triggering again. Omitting run retrieves the latest inspection. Different files in an existing destination are never overwritten.
