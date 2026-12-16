# 測定条件と検査結果

[![en](https://img.shields.io/badge/lang-en-red.svg)](https://ohara-lab-su.github.io/wi5000/en/measurement.html) [![ja](https://img.shields.io/badge/lang-ja-yellow.svg)](https://ohara-lab-su.github.io/wi5000/ja/measurement.html)

[![GitHub](https://img.shields.io/badge/GitHub-ohara--lab--su%2Fwi5000-181717?logo=github)](https://github.com/ohara-lab-su/wi5000/) [![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Documentation-222222?logo=githubpages&logoColor=white)](https://ohara-lab-su.github.io/wi5000/ja/) [![Ohara Lab](https://img.shields.io/badge/Ohara%20Lab-Home-4B5563?logo=homeassistant&logoColor=white)](https://ohara-lab-su.github.io/index.html)

## 1回の検査

[接続設定](setup.md) を確認し、リポジトリ直下で次の例を実行します。1回の実行でトリガーを1回送ります。

```python
from pathlib import Path

from x_logger import XLogger

from wi5000 import WI5000Ctrl
from wi5000.config import Config

config = Config("example/config_wi5000.yml")
logger = XLogger(log_level=config.LOGGER_LEVEL, logger_name=config.CLIENT_LOGGER_NAME)
wi = WI5000Ctrl(config=config, logger=logger)
try:
    result = wi.meas(Path("example/local/results"))
    logger.info(f"Inspection passed = {result['result']}")
    images = wi.get_last_measurement()["images"]
finally:
    wi.close()
```

`meas()` は FTP 受信を準備し、必要なら運転モードへ移行して条件を適用します。トリガー受付後、画像の日時・累積番号・総合判定が一致する画像群と、有効な測定テキストを待ちます。TG 受付後の待ち時間は既定60秒です。

## 検査条件を変える場合

次は別の測定例です。検査設定の切替で未保存の変更が破棄されます。実機のツール番号、項目、単位、公差を確認してから値を置き換えてください。

```python
wi.set_meas_defaults(program=(1, 2), condition=1, delay_ms=10)
try:
    result = wi.meas(Path("example/local/results"), delay_ms=0, limits=[(1, 8087, -0.01, 0.01)])
finally:
    wi.close()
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
| 測定結果の受信待ち | `wi.is_busy()` で確認。本体信号は `wi.get_measurement_status()` |
| 完了の根拠 | `result["completion"]` の既定は `image_pair`、その他は `images`。接続済み `cip` 指定時は運転中かつ両 BUSY 解除も確認し末尾に `_and_idle` を追加 |
| データ | `measurements` は測定値、`judgments` は数値判定、`hardware` は累積値、`metadata` は日時など |

## 設定した列名で値を読む

`meas()` が返す `result["fields"]` には、[受信書式](format.md) で指定した名前と
文字列が入ります。配布例で測定ツールの値を出力していない場合、`measurements` は空でも、
本体の累積値は `hardware`、日時は `metadata` から取得できます。

```python
for name, value in result.get("fields", {}).items():
    logger.info(f"{name} = {value}")
if result.get("parse_error"):
    logger.warning(f"{result['parse_error']} {result['result_lines']}")
```

`get_measurement_results()` は保存時の記録を読みます。`format.json` を変更しても、
過去の記録に `fields` は追加されません。

## 測定中の状態照会

`is_busy()` は同じインスタンスの `meas()` が TG の受付後に結果を待つ間だけ
`True` を返します。Ethernet（無手順）では最初の測定行を終端まで受信すると
`False` に戻ります。画像との番号照合、保存、合否の確定はその後も続きます。
Ethernet の結果出力を無効にした場合は、設定した画像と FTP 結果の取得まで待ちます。
失敗時も待機を解除するため、完了と合否は `meas()` の戻り値で確認してください。

直結では `WI5000Ctrl`、gRPC では同期 `DeviceProxy` を `WI5000ThreadCtrl` に渡します。
どちらの `meas.py` も1回だけ測定を開始し、メインスレッドで結果待ちの変化を記録します。
装置 PC ではサーバーの専用ワーカーが測定し、別の RPC で同じ測定の状態を返します。
利用 PC の `future.result()` は画像と記録の転送が完了すると測定辞書を返します。

別プロセスで起動した
`example/local/is_busy.py` は新しいインスタンスを作るので、単独では `False` です。
gRPC では同じサーバーに接続した別のクライアントから照会できます。

同期版の `result = wi.meas(save_dir)` の代わりに、次の例を使うと1回測定します。
`wi`、`logger`、`save_dir` は同期版と同じものを使います。
結果待ち時間が短いと `True` を観測できない場合があります。

```python
from time import sleep

from wi5000 import WI5000ThreadCtrl

worker = WI5000ThreadCtrl(wi, logger=logger)
try:
    future = worker.meas(save_dir)
    while not future.done():
        logger.debug(f"Busy = {worker.is_busy()}")
        sleep(0.01)
    result = future.result()
finally:
    worker.shutdown()
```

`shutdown()` 後も `wi` から結果を取得できます。
利用後は直結なら `wi.close()`、gRPC なら `wi.close_channel()` を呼びます。

## 同じ検査の結果を取り出す

`meas()` の戻り値には保存記録が入ります。下の例は上で作成した `wi` と `result` を使い、追加撮像を行いません。

```python
paths = wi.get_images(result=result)
last = wi.get_last_measurement()
if last["measurement_number"] != result["measurement_number"]:
    raise RuntimeError("A newer inspection is available")
for name, image in last["images"].items():
    logger.info(f"{name} {image.shape} {image.dtype}")
    logger.info(f"Saved at {result['image_paths'][name]}")
```

`last` には `measurement_number`、`result`、`measurements`、`images` が入ります。別のクライアントが測定すると最新回は変わります。特定の回を確実に再取得するには、装置 PC の日時フォルダー名を `run=` に指定します。測定番号は本体のカウンターで、フォルダー名とは別です。

## 保存記録を読み直す

`python3 example/local/get_measurement_results.py` で最新の `example/local/results/<実行日時>/measurement.json` を読み、画像パスを確認します。画素値をそのまま物理的な高さに換算する機能はありません。

ローカルと gRPC の両方の `meas.py` は、測定直後に同じフォルダーの `plot_measurement.py` の関数で描画します。 `wi.get_last_measurement()` で直前の測定番号、合否、測定値と `images` を取得します。`images` は画像種別・撮像回をキーとする NumPy 配列の辞書です。測定時に BMP を読み込み、表示時はメモリの行列を使います。未測定、測定中、受信失敗後、再起動後は取得できません。画像取得には NumPy と Pillow、描画には Matplotlib が必要です。

最新回に JSON がない場合は以前の結果を代用しません。`run.log` と `example/local/meas.log` で TG 受付、転送、例外を確認してください。応答不明時に自動再送しません。再度 `meas()` を実行すると別の検査になります。

本体マニュアル 96M16364 の 4-3、4-6、4-72、6-3、6-18、9-7～9-12、10-2、10-5 を参照してください。
