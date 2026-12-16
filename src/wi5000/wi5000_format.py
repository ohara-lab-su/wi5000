"""WI の測定結果の列順・型と測定番号の照合。"""

import csv
import logging
from math import isfinite
from typing import Any, Dict, Optional


class WI5000Format:
    """無手順と FTP に共通する1行分の列定義。通信とファイル操作は行わない。"""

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
        if not isinstance(fields, list) or not all(isinstance(f, str) for f in fields):
            raise ValueError("Invalid result fields")
        if len(set(fields)) != len(fields):
            raise ValueError("Duplicate result fields")
        for field in fields:
            group, _, key = field.partition(".")
            if (
                group not in ("hardware", "metadata", "measurements", "judgments")
                or not key
            ):
                raise ValueError(f"Invalid field: {field}")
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
        """別の測定番号なら None、解析できない行は理由だけを返す。"""
        self._logger.debug(f"== WI5000Format.parse(number={number})")
        fields = self.fields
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
            values = dict(zip(fields, row))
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
            return self._parse_values(values)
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
            group, key = field.split(".", 1)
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
