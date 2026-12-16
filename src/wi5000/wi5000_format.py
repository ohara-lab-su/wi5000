"""WI の測定結果の列順・型と測定番号の照合。"""

import csv
import logging
from datetime import datetime
from math import isfinite
from typing import Any, Dict, Optional


class WI5000Format:
    """無手順と FTP に共通する1行分の列定義。通信とファイル操作は行わない。"""

    # 累積カウンターは本体の管理値。従来の画面名でも同じ hardware に格納する。
    _WI_FIELDS = {
        "累積測定回数": "hardware.total_measurements",
        "累積OK回数": "hardware.total_ok",
        "累積NG回数": "hardware.total_ng",
        "測定回数": "hardware.total_measurements",
        "OK回数": "hardware.total_ok",
        "NG回数": "hardware.total_ng",
        "測定時間": "metadata.measurement_time_ms",
        "トリガー間隔": "metadata.trigger_interval_ms",
        "日時": "metadata.datetime",
        "実行条件No.": "metadata.condition",
        "総合判定": "judgments.overall",
    }

    def __init__(
        self,
        spec: Dict[str, Any],
        *,
        logger: Optional[Any] = None,
        log_level: Optional[str] = None,
    ):
        if logger is None:
            if log_level is None:
                log_level = "INFO"
            logging.basicConfig(level=log_level.upper())
            logger = logging.getLogger(__name__)
        self._logger = logger
        fields = spec.setdefault("fields", [])
        if not isinstance(fields, list):
            raise ValueError("fields must be an ordered list")
        self._columns = []
        for position, name in enumerate(fields, 1):
            if name is None:
                # JSON の null は列を1つ消費する。後続の項目の位置をずらさない。
                self._columns.append(None)
                continue
            if not isinstance(name, str) or not name.strip():
                raise ValueError(f"Invalid field at position {position}: {name!r}")
            # 分類と重複検査には共通名を使い、利用者が書いた名前は fields 用に残す。
            field = self._WI_FIELDS.get("".join(name.split()), name)
            group, dot, key = field.partition(".")
            if dot and group in ("hardware", "metadata", "measurements", "judgments"):
                if not key.strip():
                    raise ValueError(f"Invalid field at position {position}: {name!r}")
            if field in self._columns:
                raise ValueError(f"Duplicate field at position {position}: {name}")
            self._columns.append(field)
        separator = spec.setdefault("separator", ",")
        if (
            not isinstance(separator, str)
            or len(separator) != 1
            or separator in '\r\n"'
        ):
            raise ValueError("Invalid result separator")
        self.fields = fields
        self.separator = separator

    def parse(self, line: str, number: int) -> Optional[Dict[str, Any]]:
        """設定順に列を対応付ける。別回なら None、解析失敗なら理由を返す。"""
        self._logger.debug(f"== WI5000Format.parse(number={number})")
        fields = self._columns
        if not line.strip():
            raise ValueError("Empty measurement record")
        if not fields:
            self._logger.info(f"Unmapped measurement text: {line}")
            return {}
        try:
            if '"' in line:
                row = next(csv.reader([line], delimiter=self.separator, strict=True))
            else:
                row = line.split(self.separator)
            # 日時だけが年・月・日・時・分・秒の6列で届く場合も1項目として扱う。
            if "metadata.datetime" in fields and len(row) == len(fields) + 5:
                start = fields.index("metadata.datetime")
                parts = row[start : start + 6]
                if all(len(part) == 2 and part.isdecimal() for part in parts):
                    stamp = "".join(parts)
                    datetime.strptime(stamp, "%y%m%d%H%M%S")
                    row[start : start + 6] = [stamp]
            values = {
                field: raw for field, raw in zip(fields, row) if field is not None
            }
            counter = values.get("hardware.total_measurements")
            # 列数が違う場合は、本体標準の10桁の測定番号が読めたときだけ別回を除外する。
            if counter is not None:
                counter = counter.strip()
                standard_counter = len(counter) == 10 and counter.isdecimal()
                if len(row) == len(fields) or standard_counter:
                    if int(counter) != number:
                        return None
            if len(row) != len(fields):
                raise ValueError(f"Expected {len(fields)} columns, received {len(row)}")
            result = self._parse_values(values)
            # 型変換した値とは別に、ゼロ埋めや符号を保った文字列を設定名で返す。
            result["fields"] = {
                name: values[field]
                for name, field in zip(self.fields, fields)
                if field is not None
            }
            return result
        except (csv.Error, ValueError) as exc:
            # 列の対応が不確かな場合は一部の値だけを測定結果に混ぜない。
            self._logger.warning(
                f"WI5000Format.parse: {exc}. Unverified measurement text: {line}"
            )
            return {"parse_error": str(exc)}

    def _parse_values(self, values: Dict[str, str]) -> Dict[str, Any]:
        """列定義と一致した行の全項目を変換する。"""
        result = {"hardware": {}, "metadata": {}, "measurements": {}, "judgments": {}}
        for field, raw in values.items():
            value: Any = raw
            group, dot, key = field.partition(".")
            # 任意のキーは fields に文字列で残し、型や所属を推測しない。
            if not dot or group not in result:
                continue
            if group == "hardware":
                value = int(value)
            elif group == "judgments":
                value = int(value)
                if value not in (0, 1):
                    raise ValueError(f"Invalid judgment: {value}")
            elif group == "measurements" or field in (
                "metadata.measurement_time_ms",
                "metadata.trigger_interval_ms",
            ):
                value = float(value)
                if not isfinite(value):
                    raise ValueError(f"Invalid value for {field}")
            result[group][key] = value
        return result
