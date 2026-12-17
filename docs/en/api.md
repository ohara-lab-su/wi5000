# WI5000Ctrl API reference

[![en](https://img.shields.io/badge/lang-en-red.svg)](https://ohara-lab-su.github.io/wi5000/en/api.html) [![ja](https://img.shields.io/badge/lang-ja-yellow.svg)](https://ohara-lab-su.github.io/wi5000/ja/api.html)

[![GitHub](https://img.shields.io/badge/GitHub-ohara--lab--su%2Fwi5000-181717?logo=github)](https://github.com/ohara-lab-su/wi5000/) [![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Documentation-222222?logo=githubpages&logoColor=white)](https://ohara-lab-su.github.io/wi5000/en/) [![Ohara Lab](https://img.shields.io/badge/Ohara%20Lab-Home-4B5563?logo=homeassistant&logoColor=white)](https://ohara-lab-su.github.io/index.en.html)

Import `WI5000Ctrl` from `wi5000`. Set `wi_ip` to the controller and `receiver_ip` to the local address used for control traffic and FTP reception. The control port is `port=8500`, the controller FTP port is `ftp_port=21` and the automatic receiver uses `receiver_port=2121`. Connection timeout defaults to five seconds.

For local use, the first control operation opens the connection. Calling
`connect()` early is optional. Calling it again preserves unread records.
Use the same instance from `trigger()` through result retrieval and call
`close()` in a `finally` block when finished. Reading saved results and
setting local defaults do not open a connection.

## Local and synchronous DeviceProxy behavior

Both interfaces expose the public methods of `WI5000Ctrl` by name. Clients share the server's device connection, measurement defaults and latest snapshot.

| Operation | Local | Synchronous gRPC |
|---|---|---|
| `meas(save_dir)` | Save under the specified path | Save on the instrument PC and transfer the same run to the specified client directory |
| `get_last_measurement()` | Read from the same instance | Stream the latest server image arrays and measurements |
| `get_measurement_results(save_dir)` | Read the latest saved run | Retrieve the latest server run or pass its timestamped directory name as `run=` |
| `close()` | Close the device connection | Close the shared device connection on the instrument PC |
| `close_channel()` | Unavailable | Close only the client channel |

Remote exception types can differ from local ones. Check the server's `server.log` for the failure point and trigger acknowledgement.

## Connection and mode

| API | Behavior |
|---|---|
| `connect()` / `close()` | Open the control connection. Closing also stops the FTP receiver and client |
| `echo(text="WI5000")` / `get_controller_time()` | Verify a round trip of 1–128 ASCII letters or digits and read the controller clock |
| `get_mode()` / `set_mode(mode)` | Use RUN_MODE or SETUP_MODE exactly, as strings or controller constants |
| `run_mode()` / `setup_mode()` | Enter run or setup mode. Internal triggering starts capture upon entering run mode |
| `is_maintenance_running()` | True during head maintenance |
| `clear_error()` / `save_settings()` | Clear the device error or save current program and environment settings |

## Measurement settings

| API | Behavior |
|---|---|
| `get_program()` / `set_program(card, number)` | Read or select the SD card and program. Switching discards unsaved changes |
| `get_execution_condition()` / `set_execution_condition(number)` | Read or select the execution condition (0–99) |
| `set_trigger_delay(delay_ms, capture=None)` | Delay of 0–999 ms. Supply the capture index only in multiple capture mode |
| `get_judgment_limits(tool, item)` | Read the lower and upper limits in that order |
| `set_judgment_limits(tool, item, lower, upper)` | Write immediately and verify. Partial writes remain on failure |
| `configure_measurement(*, condition=None, delay_ms=None)` | Apply supplied values in run mode. With no arguments, read the card, program and condition |
| `set_meas_defaults(*, program=None, condition=None, delay_ms=None, limits=None)` | Replace Python defaults. Call without arguments to clear them |
| `set_result_source(source)` | Select ethernet or ftp. Enable receiving separately |

## Measurement and status

| API | Behavior |
|---|---|
| `meas(save_dir, …)` | Prepare receivers, send TG once, match images and save. See options below |
| `start_measurement(cip=None)` | Enter run mode if necessary and wait for TG acceptance. Prepare receivers separately |
| `trigger()` | Send TG directly. Calling this alongside meas requests an additional capture |
| `is_busy(cip=None)` / `get_measurement_status(cip=None)` | Check for a pending result (with `cip=True`, read hardware activity on the host controlling the instrument) or read the hardware signals state, run, ready, busy and exposure_busy |
| `set_trigger_enabled(enabled)` | Enable or inhibit all trigger inputs. Accepted inspections continue |
| `set_all_measurement_outputs_enabled(enabled)` | Control images, results and terminal outputs together. Disabling clears output buffers |

## Results and files

| API | Behavior |
|---|---|
| `get_measurement_results(save_dir)` | Read the latest run. A missing latest record raises FileNotFoundError |
| `get_last_measurement()` | Read measurement_number, result, measurements and images (name to NumPy array) from memory |
| `get_images(result=result)` | Return saved paths in configured order. Without result, wait for image_names on the running FTP receiver |
| `read_result()` / `read_result_text()` | Consume one Ethernet record as bytes or text |
| `get_buffered_measurement_lines()` / `get_measurement_record()` | Consume buffered complete lines or read one record starting with a ten-digit counter |
| `start_ftp_server(save_dir, user, password, *, port=21)` | Start manual reception with an existing folder and receiver_ip. Do not combine with automatic reception in meas |
| `receive_file(timeout=None)` / `stop_ftp_server()` | Get the next completed file path or stop listening |
| `list_files(directory="")` / `download_file(remote_path, save_path)` | List files on the controller or download one without overwriting local files |
| `export_history_images(measurement_number="NW", *, ng_only=False, usb_hdd=False)` | Export history to SD2 or a USB drive. Existing files with the same name are overwritten |

## meas options and errors

```python
result = wi.meas(
    save_dir,
    condition=None,
    delay_ms=None,
    program=None,
    limits=None,
    timeout=60.0,
    cip=None,
    remote_dir=None,
)
```

See [Measurement settings](measurement.md) for `program`, `condition`, `delay_ms` and `limits`. The `timeout=60.0` argument specifies seconds after TG acceptance. Use `cip=True` to check signals before and after capture on the host that
controls the instrument. Direct callers can also pass a connected CIPDriver. Set `remote_dir` to pull new images from a controller directory. This option cannot be combined with FTP result file reception.

For a controller ER reply, inspect `WI5000Error.command` and `code`. Reception deadlines raise `TimeoutError`. A conflict between the parsed judgment and the images raises `ValueError`.
If parsing fails, `result_lines` and `parse_error` retain the text and reason.
Do not resend TG when acceptance is uncertain. The local and gRPC measurement, status and result examples each create one XLogger at startup and record operations and failures in a matching .log file. The default is INFO. Set log_level to "debug" on XLogger to trace polling and command names. Standalone plot_measurement.py logs to the console only.

## Which class handles each step?

- `WI5000Ctrl` coordinates settings, reception, acquisition, matching and storage.
  It keeps the connection open after a measurement. On detecting a broken
  connection, it closes the socket and raises an exception. The next control
  operation reconnects. Failed commands are never replayed automatically.
- `WI5000ThreadCtrl(wi, logger=logger)` runs a local controller or synchronous
  DeviceProxy on one worker. The server uses its own worker for acquisition
  and handles status queries separately.
  Its `meas()` takes the same arguments and returns a `Future`. Overlapping calls
  raise `RuntimeError`. Check `is_busy()` for a pending record, `future.done()`
  for completion and `future.result()` for the result or exception. Calling
  `shutdown()` releases only the worker.
- `WI5000Driver` distinguishes command replies from measurement records. Status signals use a separate EtherNet/IP connection. Omitting `cip` on `get_measurement_status()` opens and closes a connection for that query. Close any connection you supply yourself.
- `WI5000FTPServer` receives files sent by the WI. `WI5000FTPClient` retrieves files from the controller's FTP server.
- `WI5000Format` converts [mapped columns](format.md) into typed dictionary entries. Pass a logger at initialization to trace calls across these classes in one log.

## gRPC code completion

Both synchronous and asynchronous clients expose every public `WI5000Ctrl` method. `wi.close()` closes the shared device connection on the server.

As in the [connection example](setup.md), import `wi5000.server_grpc` and
then use `from device_proxy_factory import DeviceProxy`. Both
`DeviceProxy("WI5000Ctrl", ...)` and its alias `"wi5000"` return a synchronous
`WI5000GrpcClient` by default.

The `py.typed` marker identifies packages that provide type information.
Follow [setup](setup.md) and run `python -m wi5000.install-pyi` to generate
shared factory return types in `device_proxy_factory-stubs/core.pyi`.
With `async_mode=True` the return type is `AsyncWI5000GrpcClient`.
In `wi5000.server_grpc`, `sync_client.pyi` and `async_client.pyi` describe the
synchronous and asynchronous methods respectively. `__init__.pyi` describes
the original device-specific factory's return types.

After changing public methods or registered names, run the following command
from the repository root with grpc-frame installed to regenerate the WI-5000 stubs.

```bash
PYTHONPATH=src python3 -m wi5000.server_grpc.make_pyi
```
