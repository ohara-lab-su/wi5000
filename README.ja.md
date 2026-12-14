# wi5000 v0.0.0

[![en](https://img.shields.io/badge/lang-en-red.svg)](README.md) [![ja](https://img.shields.io/badge/lang-ja-yellow.svg)](README.ja.md)

[![GitHub](https://img.shields.io/badge/GitHub-kengo--nakada%2Fwi5000-181717?logo=github)](https://github.com/kengo-nakada/wi5000/) [![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Documentation-222222?logo=githubpages&logoColor=white)](https://kengo-nakada.github.io/wi5000/ja/) [![Ohara Lab](https://img.shields.io/badge/Ohara%20Lab-Home-4B5563?logo=homeassistant&logoColor=white)](https://ohara-lab-su.github.io/index.html)

KEYENCE WI-5000 シリーズを Python で制御し、1回の検査の合否、測定値、高さ画像、コントラスト画像を取得するライブラリです。`WI5000Ctrl.meas()` は受信を準備してトリガーを1回送り、同じ測定の画像2枚と指定した測定情報を保存します。

**`result["result"]` は合格なら `True`、不合格なら `False` です。** 画像が揃わない場合や通信失敗時は例外を返します。

## インストール

Python 3.9 以上が必要です。リポジトリ直下で、用途に合うコマンドを1つ実行します。

| 用途 | コマンド |
|---|---|
| 基本制御、FTP 送受信、保存結果の読込 | `python3 -m pip install .` |
| 基本機能と EtherNet/IP による状態照会 | `python3 -m pip install '.[status]'` |
| 全サンプルの実行と画像表示 | `python3 -m pip install '.[examples]'` |

サンプルと `format.json` はリポジトリの `example/` にあります。

## 実行前の確認

- 動作確認環境は Python 3.12.11。3本のサンプルには `xlogger-py`、状態照会には `pycomm3`、画像表示には `matplotlib` が必要です。
- [接続と本体設定](docs/ja/setup.md) に従い、**通常撮像・外部 Ethernet トリガー**を確認してください。内部トリガーでは運転移行だけで撮像が始まります。空パスワードの例は隔離した機器用 LAN 専用です。
- [example/format.json](example/format.json) は TCP の測定行1行と FTP の画像2枚を待ちます。列名は未設定です。画像だけを出す本体では、[受信書式](docs/ja/format.md) に従い両経路の `enabled` を `false` にします。

## 1回測定する

リポジトリ直下で `PYTHONPATH=src` を指定して実行します。以下のコードと `meas.py` はそれぞれ1回撮像します。同じ検査では片方だけを実行してください。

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

## サンプル

| 目的 | リポジトリ直下でのコマンド |
|---|---|
| [測定・保存](example/meas.py) | `PYTHONPATH=src python3 example/meas.py` |
| [撮像中・処理中かを照会](example/is_busy.py) | `PYTHONPATH=src python3 example/is_busy.py` |
| [最新の保存結果と画像を表示](example/get_measurement_results.py) | `PYTHONPATH=src python3 example/get_measurement_results.py` |

`example/results/<実行日時>/` に `measurement.json`、高さ・コントラストの BMP、`run.log` が残ります。結果表示は本体に接続せず、保存済みの画像を読みます。状態照会の `False` は検査の合否や完了を表しません。

[plot.py](example/plot.py) は結果表示の補助モジュールです。単独で実行するには `PYTHONPATH=src python3 example/plot.py` を使います。

## 詳細

[測定条件と結果](docs/ja/measurement.md) · [API 一覧](docs/ja/api.md) · [出力項目の転記例](example/format.md) · [変更履歴](CHANGELOG.ja.md)

現行版はローカルの模擬通信で検証しています。実機での出力列、FTP 結果ファイルの転送方式、EtherNet/IP の信号割付は未確認です。

文書は Sphinx、MyST-Parser、sphinx-rtd-theme を導入した環境で `bash docs/build.sh` を実行すると `docs/_build/html/` に生成されます。
