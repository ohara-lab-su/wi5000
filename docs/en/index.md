# wi5000 user guide

[![en](https://img.shields.io/badge/lang-en-red.svg)](https://ohara-lab-su.github.io/wi5000/en/) [![ja](https://img.shields.io/badge/lang-ja-yellow.svg)](https://ohara-lab-su.github.io/wi5000/ja/)

[![GitHub](https://img.shields.io/badge/GitHub-ohara--lab--su%2Fwi5000-181717?logo=github)](https://github.com/ohara-lab-su/wi5000/) [![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Documentation-222222?logo=githubpages&logoColor=white)](https://ohara-lab-su.github.io/wi5000/en/) [![Ohara Lab](https://img.shields.io/badge/Ohara%20Lab-Home-4B5563?logo=homeassistant&logoColor=white)](https://ohara-lab-su.github.io/index.en.html)

Use Python to run a single KEYENCE WI-5000 inspection and save its decision, measurements and matching images together.

| Task | Where to start |
|---|---|
| [Test a connection](setup.md) | Read the mode and clock without triggering a capture |
| [Run an inspection](measurement.md) | Choose settings and read the decision from `result["result"]` |
| [Map output columns](format.md) | Copy the FTP and Ethernet column orders into `format.json` separately |
| [Choose an API](api.md) | Distinguish a complete measurement, a trigger request and offline retrieval |

**Check the trigger settings on the controller before first use.** Verify the signal layout, file format and inspection settings on your instrument.

## Create a gRPC client

The [connection example](setup.md) imports `wi5000.server_grpc` to
register the device and imports `DeviceProxy` from `device_proxy_factory`.
Follow [setup](setup.md) and run `python -m wi5000.install-pyi` for IDE completion.

## Configure outputs

The [format guide](format.md) explains two naming rules. Choose text column
names in `fields` in WI output order. For `image_names`, copy identifiers such
as `HEIGHT` and `CONTRAST` from automatic WI filenames. The example receives
two images and one text record per inspection and maps 12 columns to seven items.

## Measure and retrieve results

Direct connection examples live in `example/local/` and synchronous gRPC examples in `example/`. For remote control, start `python3 example/run_server.py` on the instrument PC. Configure endpoints in `example/config_wi5000.yml` and image names and record columns in `example/local/format.json`.

| Task | Call | Triggers |
|---|---|---|
| Run and save a new inspection | `wi.meas(save_dir)` | One |
| Start an inspection on a worker | Create `worker = WI5000ThreadCtrl(wi, logger=logger)` and call `future = worker.meas(save_dir)` | One |
| Read the latest image arrays | `wi.get_last_measurement()` | None |
| Retrieve the latest saved record | `wi.get_measurement_results(save_dir)` | None |
| Check saved image paths | `wi.get_images(result=result)` | None |

Choose one measurement method per inspection. For threaded calls, retrieve the result with `future.result()`.
See [reading results](measurement.md) and [synchronous client setup](setup.md) for examples.

```{toctree}
:maxdepth: 2

setup
measurement
format
api
API reference </autoapi/wi5000/index>
```

[Examples](https://github.com/ohara-lab-su/wi5000/tree/main/example) · [Changelog](https://github.com/ohara-lab-su/wi5000/blob/main/CHANGELOG.md)

## Compatibility

The gRPC connection example uses v0.2.3.
