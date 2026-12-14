# 測定条件と検査結果

[![en](https://img.shields.io/badge/lang-en-red.svg)](https://kengo-nakada.github.io/wi5000/en/measurement.html) [![ja](https://img.shields.io/badge/lang-ja-yellow.svg)](https://kengo-nakada.github.io/wi5000/ja/measurement.html)

[![GitHub](https://img.shields.io/badge/GitHub-kengo--nakada%2Fwi5000-181717?logo=github)](https://github.com/kengo-nakada/wi5000/) [![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Documentation-222222?logo=githubpages&logoColor=white)](https://kengo-nakada.github.io/wi5000/ja/) [![Ohara Lab](https://img.shields.io/badge/Ohara%20Lab-Home-4B5563?logo=homeassistant&logoColor=white)](https://ohara-lab-su.github.io/index.html)

## 1回の検査

[接続設定](setup.md) を確認し、リポジトリ直下で次の例を実行します。1回の実行でトリガーを1回送ります。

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

`meas()` は FTP 受信を準備し、必要なら運転モードへ移行して条件を適用します。トリガー受付後、画像の日時・累積番号・総合判定が一致するペアと、有効な測定テキストを待ちます。既定の待ち時間は合計60秒です。

## 検査条件を変える場合

次は別の測定例です。検査設定の切替で未保存の変更が破棄されます。実機のツール番号、項目、単位、公差を確認してから値を置き換えてください。

```python
wi.set_meas_defaults(program=(1, 2), condition=1, delay_ms=10)
result = wi.meas(Path("example/results"), delay_ms=0, limits=[(1, 8087, -0.01, 0.01)])
```

| 引数 | 意味 |
|---|---|
| `program` | (SD 番号 1～2, 検査設定番号 0～999)。現在と異なる場合に切替 |
| `condition` | 実行条件番号 0～99。実行するツールの選択に使用 |
| `delay_ms` | 撮像開始の遅延 0～999 ms。読戻し不可 |
| `limits` | (ツール番号, 項目 ID, 下限, 上限) のリスト。8087 は平均高さ H。変更後に照合 |

指定した引数、`set_meas_defaults()` の既定値、本体の現行値の順に項目ごとに決まります。例では 0 ms が優先され、次回の既定値は 10 ms です。引数なしの `set_meas_defaults()` は Python 側の既定値を解除します。本体設定は自動復元されません。別の検査設定に切り替えるときは、その設定の公差を指定するか `limits=[]` で書き込みを省きます。

ヘッドの基準距離は 18 mm、Z 範囲は標準 ±0.7 mm、高速 ±0.35 mm です。XY 視野は WI-001、WI-004、WI-010 の順に一辺 1、4、10 mm の正方形です。実距離は設置時に確認します。基準面、測定領域、検出面、しきい値、総合判定に使うツールは本体で設定します。H は基準面からの高さ、Z はヘッドの基準距離を原点とした高さです。

## 合否・状態・受信完了

| 確認する内容 | 読み方 |
|---|---|
| 検査合否 | `result["result"]` は画像名の OK で True、NG で False。判定矛盾は例外 |
| 現在の稼働状態 | `wi.is_busy()` は撮像中または処理中。コマンド処理を含む |
| 完了の根拠 | `result["completion"]` は通常 `image_pair`。接続済み `cip` 指定時は運転中かつ両 BUSY 解除も確認し `image_pair_and_idle` |
| データ | `measurements` は測定値、`judgments` は数値判定、`hardware` は累積値、`metadata` は日時など |

## 保存結果を再表示する

`PYTHONPATH=src python3 example/get_measurement_results.py` で最新の `example/results/<実行日時>/measurement.json` と BMP 2枚を読み、`preview.png` がなければ作成します。画素値をそのまま物理的な高さに換算する機能はありません。

図だけを表示するには `PYTHONPATH=src python3 example/plot.py` を実行します。高さ画像とコントラスト画像に測定番号、合否、取得済みの測定値を添えます。Agg では画面を開かず、保存先を表示します。既存のプレビューは上書きしません。

最新回に JSON がない場合は以前の結果を代用しません。`run.log` と `example/meas.log` で TG 受付、転送、例外を確認してください。応答不明時に自動再送しません。再度 `meas()` を実行すると別の検査になります。

本体マニュアル 96M16364 の 4-3、4-6、4-72、6-3、6-18、9-7～9-12、10-2、10-5 を参照してください。
