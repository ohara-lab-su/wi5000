# Output mapping with format.json

[![en](https://img.shields.io/badge/lang-en-red.svg)](https://ohara-lab-su.github.io/wi5000/en/format.html) [![ja](https://img.shields.io/badge/lang-ja-yellow.svg)](https://ohara-lab-su.github.io/wi5000/ja/format.html)

[![GitHub](https://img.shields.io/badge/GitHub-ohara--lab--su%2Fwi5000-181717?logo=github)](https://github.com/ohara-lab-su/wi5000/) [![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Documentation-222222?logo=githubpages&logoColor=white)](https://ohara-lab-su.github.io/wi5000/en/) [![Ohara Lab](https://img.shields.io/badge/Ohara%20Lab-Home-4B5563?logo=homeassistant&logoColor=white)](https://ohara-lab-su.github.io/index.en.html)

## Select the receiving paths

[example/local/format.json](https://github.com/ohara-lab-su/wi5000/blob/main/example/local/format.json) describes the columns received by the Mac. Each `meas()` call reloads it. Configure the controller separately.
The example receives text over TCP and images over FTP.

| Required text | ethernet.enabled | ftp.enabled | result_source |
|---|---|---|---|
| TCP only | true | false | `"ethernet"` |
| FTP only | false | true | `"ftp"` |
| Both | true | true | Choose either source |
| Images only | false | false | Leave `"ethernet"` in the file. The returned source is None |

All cases require all configured images. `ftp.enabled` controls measurement text files only. The WI has independent settings for image output, FTP results and Ethernet records.

## Copy `image_names` from WI filenames

**Each entry in `image_names` must match a WI image identifier.** Enable
automatic naming under Display/Output Settings → Image Output. Copy the part
between `_IMG_` and the final `_OK.bmp` or `_NG.bmp` into
`format.json` in uppercase.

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

### When the image set is complete

List every image the WI sends for one inspection. The FTP receiver groups
files by timestamp, measurement number and overall judgment. `get_images()`
returns paths in list order regardless of arrival order.

- A missing image causes a timeout.
- An unexpected or duplicate image for the inspection raises `ValueError`
  while the receiver is waiting. Once the listed images arrive, later files
  are excluded from that result.
- Preserve all digits of the capture suffix. `HEIGHT_1` and `HEIGHT_01` are
  distinct. Multiple captures require additional triggers outside `meas()`.

After measurement, use the same key for the saved path and the image array.

```python
count = len(result["image_paths"])
height_path = result["image_paths"]["HEIGHT"]
last = wi.get_last_measurement()
height = last["images"]["HEIGHT"]
```

## List names in controller output order

Copy enabled items from top to bottom into `ethernet.fields` for TCP or
`ftp.fields` for FTP text. Move or insert a name at the corresponding position.
No column numbers are needed. Python reads this configuration locally.

The example defines the following `fields` inside `ethernet`.

```json
{
  "fields": [
    "累積測定回数",
    "累積OK回数",
    "累積NG回数",
    "測定時間",
    "トリガー間隔",
    "日時",
    "実行条件No."
  ]
}
```

The seven items in inspection 69 arrived as twelve columns.

```text
0000000069,0000000000,0000000069,0000015.3,0000532.0,26,12,16,19,02,27,00
```

The three cumulative counts are hardware parameters. Read their integer
values from `result["hardware"]` using `total_measurements`, `total_ok` and
`total_ng`. Only tool values belong in `measurements`.

- `result["fields"]["累積測定回数"]` preserves `"0000000069"`. The integer counter is
  `result["hardware"]["total_measurements"]`. The image number is
  `result["measurement_number"]`.
- Enter `日時` once for a timestamp in one field or six two-digit fields.
  Here `result["fields"]["日時"]` is `"261216190227"`.
- The final `00` matches the active condition, so the example uses
  `実行条件No.`. Add `総合判定` at its actual position only if enabled on the WI.

Choose your own names, too. For `["累積測定回数", "left_height", null, "right_height"]`,
read column two as `result["fields"]["left_height"]`. The third column is skipped.
Remove the entry entirely if the WI stops sending that column. Names must be
unique. Values in `fields` are strings. Use the existing `measurements.mean_h`
notation for numeric tool values. Changes apply to the next inspection.

## Copy the WI column order

1. Under display/output settings, open FTP item selection. Enter the actual column order of the enabled tools and items in `ftp.fields`.
2. Copy the Ethernet output order into `ethernet.fields` and its data separator into `separator`. The controller does not insert a comma after a symbol or literal string, so count the actual delimited columns.
3. Check how skipped tools are handled. Omitting a column can shift subsequent fields. Substituting zero preserves the position but can make a skipped tool indistinguishable from a measured zero.

This example assumes FTP sends `0000000126,+0.025,0000018.5,0` and TCP sends `0000000126,0`. Match the filename pattern, encoding and header to a file from your controller.

```json
{
  "result_source": "ftp",
  "ethernet": {
    "enabled": true,
    "fields": ["hardware.total_measurements", "judgments.overall"],
    "separator": ","
  },
  "ftp": {
    "enabled": true,
    "fields": [
      "hardware.total_measurements",
      "measurements.mean_h",
      "metadata.measurement_time_ms",
      "judgments.overall"
    ],
    "separator": ",",
    "encoding": "cp932",
    "filename": "*.csv",
    "header": false
  }
}
```

## Read the values

| Key | Example value and meaning |
|---|---|
| `result["hardware"]["total_measurements"]` | 126. Integer matched against the image counter |
| `result["measurements"]["mean_h"]` | 0.025 in the configured unit |
| `result["metadata"]["measurement_time_ms"]` | 18.5 ms. `trigger_interval_ms` is also numeric. Other metadata values are strings |
| `result["judgments"]["overall"]` | 0 means OK and 1 means NG. A conflict with the image decision raises an exception |
| `result["result"]` | True if the image set also says OK |

Include `累積測定回数` or `hardware.total_measurements` to select one matching row from a multi-record file. Multiple matches raise an error.

## Missing data or unexpected values

If the column count, CSV syntax or value types do not match, the log shows
the warning and raw text. For the selected source, `measurement.json` stores
the line in `result_lines` and the reason in `parse_error`. No partial values
are used. Image saving and plotting continue with the judgment from the image
names. Empty `fields` preserves and displays the line without a parsing error.
Records identified as other inspections are excluded. Ambiguous matches and
conflicting parsed judgments still raise errors.

TCP commands and measurement records share a connection. The `TG` reply acknowledges the trigger. The driver assembles variable-length records up to the terminator. The default is CR. If both outputs use CR+LF, set `delimiter=b"\r\n"`.

When both paths are enabled, the client waits for both. Selecting FTP still reads and parses TCP records and keeps the raw lines in `other_lines`. Selecting TCP saves the FTP file without merging its contents into the dictionary. There is no automatic failover.

The receiver supports new files via STOR up to 16 MiB per file. Overwriting an existing file and appending via APPE are unsupported. `header: true` skips the first line. A correct column count cannot detect swapped columns. Compare the raw record against `output_config` in `measurement.json`.

See manual 96M16364, sections 6-6, 6-13 and 6-14, and the [detailed mapping example in Japanese](https://github.com/ohara-lab-su/wi5000/blob/main/example/local/format.md).
