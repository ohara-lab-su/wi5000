# Connection and controller setup

[![en](https://img.shields.io/badge/lang-en-red.svg)](https://kengo-nakada.github.io/wi5000/en/setup.html) [![ja](https://img.shields.io/badge/lang-ja-yellow.svg)](https://kengo-nakada.github.io/wi5000/ja/setup.html)

[![GitHub](https://img.shields.io/badge/GitHub-kengo--nakada%2Fwi5000-181717?logo=github)](https://github.com/kengo-nakada/wi5000/) [![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Documentation-222222?logo=githubpages&logoColor=white)](https://kengo-nakada.github.io/wi5000/en/) [![Ohara Lab](https://img.shields.io/badge/Ohara%20Lab-Home-4B5563?logo=homeassistant&logoColor=white)](https://ohara-lab-su.github.io/index.en.html)

## Environment

v0.0.0 requires Python 3.9 or later. Run `python3 -m pip install '.[examples]'` from the repository root to install XLogger, pycomm3 for status queries and Matplotlib for the viewer. Use `python3 -m pip install .` for basic control or `python3 -m pip install '.[status]'` to include status queries.

Run `export PYTHONPATH=src` from the repository root. Check that your `python3` environment can import `from x_logger import XLogger`. Local example tests used Python 3.12.11 and xlogger-py 0.3.0. Status queries use pycomm3. The viewer uses Matplotlib.

## Connection direction

| Purpose | Initiator → destination | Role in the example |
|---|---|---|
| Commands and measurement records | Mac `192.168.10.30` → WI `192.168.10.20:8500` | One TCP connection carries command replies and measurement records |
| Automatic FTP transfers | WI → Mac `192.168.10.30:2121` | The WI is the client. `meas()` starts the receiving server |
| Files stored on the controller | Mac → WI `192.168.10.20:21` | Used only for browsing and downloading controller files |

These addresses and ports are example settings. Direct transfers do not require SD2, an external drive or a permanent FTP service on the Mac. FTP is unencrypted. Use an empty password only on an isolated instrument LAN.

## Controller checklist

1. In the capture settings, select external Ethernet triggering and normal capture under advanced settings. Internal triggering starts repeated capture upon entering run mode. Multiple capture requires several inputs per measurement.
2. Under environment settings, external I/O, FTP, configure the outbound client for the Mac IP, port 2121, passive mode, user `wi` and the password used by the example. The WI's own listening port is a separate setting.
3. In display/output settings, configure image output for FTP, every inspection and automatic naming. Send both height and contrast images. Exclude competing triggers and pending transfers.
4. For numerical values or judgments, select the desired items in the Ethernet and FTP output screens and [map the columns](format.md). Close the settings dialogs.

## Check the connection without capturing

```python
from x_logger import XLogger

from wi5000 import WI5000Ctrl

logger = XLogger(log_level="info", logger_name="wi5000_client")
wi = WI5000Ctrl(
    wi_ip="192.168.10.20",
    receiver_ip="192.168.10.30",
    logger=logger,
)
wi.connect()
try:
    logger.info(f"Echo = {wi.echo()}, controller time = {wi.get_controller_time()}")
    logger.info(f"Mode = {wi.get_mode()}")
finally:
    wi.close()
```

`echo()` verifies that EC returns the string sent. The default reply `WI5000` is the test string. It cannot establish the device model or trigger readiness. Continue to [Measurement and results](measurement.md).

See WI-5000 user manual 96M16364, sections 3-4–3-5, 6-6, 6-13–6-14, 8-2–8-4, 9-6, 9-17 and 9-20.
