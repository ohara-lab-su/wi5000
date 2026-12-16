# Output mapping with format.json

[![en](https://img.shields.io/badge/lang-en-red.svg)](https://ohara-lab-su.github.io/wi5000/en/format.html) [![ja](https://img.shields.io/badge/lang-ja-yellow.svg)](https://ohara-lab-su.github.io/wi5000/ja/format.html)

[![GitHub](https://img.shields.io/badge/GitHub-ohara--lab--su%2Fwi5000-181717?logo=github)](https://github.com/ohara-lab-su/wi5000/) [![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Documentation-222222?logo=githubpages&logoColor=white)](https://ohara-lab-su.github.io/wi5000/en/) [![Ohara Lab](https://img.shields.io/badge/Ohara%20Lab-Home-4B5563?logo=homeassistant&logoColor=white)](https://ohara-lab-su.github.io/index.en.html)

## Select the receiving paths

[example/local/format.json](https://github.com/ohara-lab-su/wi5000/blob/main/example/local/format.json) describes the columns received by the Mac. Each `meas()` call reloads it. Configure the controller separately.
The example reads one comma-separated TCP record with eight columns in order, measurement
count, OK count, NG count, measurement time, trigger interval, date and time,
execution condition number and overall judgment. It checks the count and
judgment against the image names and keeps the raw line in `result["result_lines"]`.

| Required text | ethernet.enabled | ftp.enabled | result_source |
|---|---|---|---|
| TCP only | true | false | `"ethernet"` |
| FTP only | false | true | `"ftp"` |
| Both | true | true | Choose either source |
| Images only | false | false | Leave `"ethernet"` in the file. The returned source is None |

In `format.json`, set `image_names` to the labels between `_IMG_` and the final `_OK.bmp` or `_NG.bmp` in the automatic filenames, in output order. The default is `["HEIGHT", "CONTRAST"]`. Match the actual capture suffixes, for example `["HEIGHT_1", "CONTRAST_1", "HEIGHT_2"]`. All configured labels must arrive with a common timestamp, counter and decision. Missing outputs time out. Omitting labels can lose later arrivals. This setting does not configure the instrument or issue extra triggers.

All cases require all configured images. `ftp.enabled` controls measurement text files only. The WI has independent settings for image output, FTP results and Ethernet records.

**Check the actual field count in the raw record.** The example treats the
timestamp as one field and includes no tool measurements. This record from
a WI controller contains 12 fields.

```text
0000000062,0000000000,0000000062,0000015.6,0000532.0,26,12,16,17,41,50,00
```

Fields 6–11 appear to be timestamp components. Check the controller output
list to identify the final `00`. With the eight-field example, the raw line
and `parse_error` are saved and `measurements` stays empty. For raw text only,
keep `ethernet.enabled` set to `true` and set `ethernet.fields` to `[]`.
Once you confirm the layout, assign one key per field. For a six-field
timestamp, use keys such as `metadata.year`, `metadata.month`, `metadata.day`,
`metadata.hour`, `metadata.minute` and `metadata.second`.

## Image names and returned data

Supply a nonempty list of unique labels in `image_names`. Use uppercase `HEIGHT` or `CONTRAST`, optionally followed by an underscore and digits. For a controller sending only a height image, set `"image_names": ["HEIGHT"]`. Read the saved path from `result["image_paths"]["HEIGHT"]` and the image array from `last["images"]["HEIGHT"]`, where `last` is the return value of `wi.get_last_measurement()`.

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

Use unique `group.key` names. Include `hardware.total_measurements` to select one matching row from a multi-record file. Multiple matches raise an error.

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
