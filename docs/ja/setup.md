# 接続と本体設定

[![en](https://img.shields.io/badge/lang-en-red.svg)](https://ohara-lab-su.github.io/wi5000/en/setup.html) [![ja](https://img.shields.io/badge/lang-ja-yellow.svg)](https://ohara-lab-su.github.io/wi5000/ja/setup.html)

[![GitHub](https://img.shields.io/badge/GitHub-ohara--lab--su%2Fwi5000-181717?logo=github)](https://github.com/ohara-lab-su/wi5000/) [![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Documentation-222222?logo=githubpages&logoColor=white)](https://ohara-lab-su.github.io/wi5000/ja/) [![Ohara Lab](https://img.shields.io/badge/Ohara%20Lab-Home-4B5563?logo=homeassistant&logoColor=white)](https://ohara-lab-su.github.io/index.html)

## 実行環境

Python 3.9 以上が必要です。

```bash
pip install wi5000
```

通常のインストールには、状態照会用の `pycomm3`、YAML 設定用の `PyYAML`、
ログ用の `xlogger-py` が含まれます。`is_busy()` は本体と通信しません。
`get_measurement_status()` で本体信号を読む場合は EtherNet/IP を有効にしてください。

| 用途 | インストール先 | コマンド |
|---|---|---|
| 直前の画像を配列で取得（NumPy、Pillow） | 装置 PC | `pip install 'wi5000[images]'` |
| 直接接続で測定・表示（`example/local/meas.py`） | 装置 PC | `pip install 'wi5000[images]' matplotlib` |
| gRPC サーバーとクライアント（画像取得を含む） | 装置 PC と利用 PC | `pip install 'wi5000[grpc]'` |
| gRPC で測定・表示を含む全サンプル | サンプルを実行する PC | `pip install 'wi5000[examples]'` |

`wi5000[grpc]` と `wi5000[examples]` には `grpc-frame` と
`device-proxy-factory` が含まれます。直結だけで使う場合はどちらも不要です。

手元のソースを使う場合は、サンプルを実行する Python 環境でリポジトリ直下から
`pip install .` を実行します。全サンプル用の依存関係も導入する場合は
`pip install '.[examples]'` を使います。

## 接続設定

ローカル測定、状態照会、gRPC サーバー、クライアントは起動時に `example/config_wi5000.yml` を読みます。初期化時に `config` を渡すと、IP・ポートを含む設定一式に Config の値が使われます。YAML で省略した項目も Config の既定値になります。直接引数を使う場合は `config` を省略してください。接続先を変更したら該当プロセスを再起動してください。

- `SERVER_HOST` は gRPC 待受先、`SERVER_IP` は利用 PC から見た接続先です。`SERVER_PORT` は共通です。`TIMEOUT` は RPC の期限（秒）で、null は無期限です。
- `WI_IP`、`WI_PORT`、`WI_TIMEOUT` は本体の無手順通信に使います。`WI_DELIMITER` は行終端（CR または CRLF）、`FTP_ENCODING` は FTP の文字コードです。`FTP_PORT` は本体からファイルを取得するときの本体側ポートです。
- `RECEIVER_IP` は装置 PC の送信元・受信 IP です。`RECEIVER_PORT`、`RECEIVER_USER`、`RECEIVER_PASSWORD` は WI からの FTP 受信用です。利用 PC には認証情報を配布せず、gRPC とログの項目だけを置けます。
- `FORMAT_FILE` は YAML からの相対パスです。出力列は引き続き `local/format.json` に定義します。

## DeviceProxy Factory の型補完

wi5000 v0.2.3 から `install-pyi.py` を同梱しています。
`grpc` または `examples` の追加依存で `device-proxy-factory>=0.0.2` が入ります。
pip は型補完を自動更新しません。導入後、IDE と同じ Python で実行してください。

```bash
python -m wi5000.install-pyi
```

`WI5000Ctrl` と別名 `wi5000` の戻り型を更新し、他機器の型は保持します。
Python 環境を替えたときや登録名・クライアント型が変わったときに再実行します。
起動ごとの実行は不要です。

次の例で IDE が `wi` を `WI5000GrpcClient`、`wi.is_busy()` を `bool` と
推論することを確認できます。`async_mode=False` でも同期型、
`async_mode=True` では `AsyncWI5000GrpcClient` が表示されます。
`install-pyi` や `update_device_stub` が見つからない場合は、IDE と同じ Python で
`python -m pip show wi5000 device-proxy-factory grpc-frame` を実行し、導入先と
上記の必要版、gRPC 依存の有無を確認してください。[API 一覧](api.md)

以下は起動済みのサーバーに対する状態照会です。同じサーバーの `meas()` が結果待ちかどうかを取得します。

`wi5000.server_grpc` を読み込むと、WI-5000 が gRPC に登録されます。
共通の `device_proxy_factory.DeviceProxy` に登録名 `"WI5000Ctrl"` を渡すと、
既定で同期クライアントが生成されます。

```python
from wi5000.config import Config
# from wi5000.server_grpc import DeviceProxy
import wi5000.server_grpc  # noqa: F401
from device_proxy_factory import DeviceProxy
from x_logger import XLogger

config = Config("example/config_wi5000.yml")
logger = XLogger(log_level=config.LOGGER_LEVEL, logger_name=config.CLIENT_LOGGER_NAME)
wi = DeviceProxy("WI5000Ctrl", config=config, logger=logger)
busy = wi.is_busy()
logger.info(f"Busy = {busy}")
```

非同期で同じ状態を照会するには、上の例の import と `config`、`logger` を使い、
クライアント生成以降を次のコードに置き換えます。

```python
import asyncio

wi = DeviceProxy("WI5000Ctrl", config=config, logger=logger, async_mode=True)
busy = asyncio.run(wi.is_busy())
logger.info(f"Busy = {busy}")
```

クライアント生成は同期で、機器操作に `await` を付けます。
`await wi.meas(save_dir)` は1回測定し、利用 PC に画像と記録を保存してから返ります。
`await wi.get_last_measurement()` は再撮像せずに画像行列を取得します。
待機のキャンセルで装置の測定は停止しません。受付不明時に測定を再送しないでください。

## 通信の向き

| 用途 | 接続元 → 接続先 | サンプルでの役割 |
|---|---|---|
| 無手順コマンド・測定行 | Mac `192.168.10.30` → WI `192.168.10.20:8500` | 同じ TCP 接続に命令応答と測定行が届く |
| FTP 自動転送 | WI → Mac `192.168.10.30:2121` | WI がクライアント。`meas()` が受信サーバーを起動する |
| 本体の保存済みファイル | Mac → WI `192.168.10.20:21` | `list_files()`、`download_file()` を使う場合だけ |

これらはサンプルの設定値です。直接転送には SD2、外付け HDD、Mac の常設 FTP サービスは不要です。FTP は平文通信です。空パスワードは隔離した機器用 LAN だけで使用してください。

## 本体で確認する順序

1. ［撮像設定］→［トリガー］で外部 Ethernet トリガーを選び、［応用設定］で通常撮像にします。内部トリガーでは運転移行で繰り返し撮像が始まります。複数回撮像は1測定に複数の入力が必要です。
2. ［環境設定］→［外部入出力設定］→［FTP］の本機から外部サーバーへ送る設定に、Mac の IP、ポート 2121、パッシブモード、ユーザー `wi`、サンプルと同じパスワードを指定します。WI 自身の待受ポートは別の設定です。
3. ［表示 / 出力設定］→［画像出力］で FTP、毎回出力、自動命名を指定します。本体で選択した画像と `image_names` を一致させます。ほかのトリガーと未転送画像がないことを確認します。
4. 数値や判定も受け取る場合は、［Ethernet（無手順）］と［FTP］で使用する項目を選び、[出力書式](format.md) に反映します。設定画面を閉じます。

## 撮像せずに接続を確認する

```python
from x_logger import XLogger

from wi5000 import WI5000Ctrl
from wi5000.config import Config

config = Config("example/config_wi5000.yml")
logger = XLogger(log_level=config.LOGGER_LEVEL, logger_name=config.CLIENT_LOGGER_NAME)
wi = WI5000Ctrl(config=config, logger=logger)
try:
    logger.info(f"Echo = {wi.echo()}, controller time = {wi.get_controller_time()}")
    logger.info(f"Mode = {wi.get_mode()}")
finally:
    wi.close()
```

`echo()` は EC で送った文字列の一致を検査します。既定の返信 `WI5000` は送信文字列です。機種やトリガー受付可否は識別できません。照会できたら [測定と保存](measurement.md) に進みます。

本体ユーザーズマニュアル 96M16364 の 3-4～3-5、6-6、6-13～6-14、8-2～8-4、9-6、9-17、9-20 を参照してください。

## 直結の実行例

`python3 example/local/get_mode.py` は撮像せずモードだけを確認します。
以下はどれも実機にトリガーを1回送ります。1回の検査には1つだけ選んでください。
保存先は `example/local/results/` 以下の日時フォルダーです。

| 目的 | コマンド |
|---|---|
| 同期測定 | `python3 src/wi5000/wi5000_ctrl.py` |
| 測定中に結果待ちを照会 | `python3 src/wi5000/wi5000_thread_ctrl.py` |
| 測定中に状態を照会し、取得画像を描画 | `python3 example/local/meas.py` |

## gRPC で測定して利用 PC で画像を見る

両方の PC でサンプルの実行環境を準備します。WI 本体の外部トリガーと出力設定を確認してから、装置側でサーバーを起動します。以下のうち撮像するのは `meas.py` だけです。ローカル例との重複実行に注意してください。

| 場所と操作 | コマンド |
|---|---|
| 装置側 Mac で起動 | `python3 example/run_server.py` |
| 利用 PC で1回測定して保存・表示 | `python3 example/meas.py` |
| 利用 PC で状態照会 | `python3 example/is_busy.py` |
| 利用 PC で最新回を再取得 | `python3 example/get_measurement_results.py` |
| サーバーの直前画像を再表示 | `python3 example/plot_measurement.py` |

既定は同一 PC 用の `127.0.0.1:50051` です。別 PC で使う場合はYAML の `SERVER_HOST` と `SERVER_IP` に、利用 PC から届く Mac の IP を設定します。認証・暗号化がないため信頼できる隔離 LAN 内に限定してください。WI から Mac への FTP 送信先 `192.168.10.30:2121` は独立した設定です。

装置 PC の画面と `server.log` に設定ファイル、接続先、待受開始、状態の変化、測定番号・合否・所要時間、転送件数・容量、エラー、停止を記録します。日付が変わった後の最初の出力でログを切り替え、過去30世代を保持します。

サーバーは起動時に WI との制御用 TCP 接続を確立してから要求を受け付けます。
接続に失敗すると起動を中止します。クライアントが終了しても接続は維持されます。
送出完了後の保存結果は利用 PC 側で確認してください。

`SERVER_LOG_DIR` に既存のディレクトリを指定します。相対パスは YAML 基準です。省略、`null`、指定先が存在しない場合は、起動時のカレントディレクトリに `server.log` を作成します。

サーバーは `example/local/format.json` を読み、`example/server_results/` に原本を保存します。利用 PC の `example/results/` に同じ日時のフォルダーを作り、測定辞書・設定した全 BMP・ログ・設定時の FTP 結果ファイルを保存します。再表示するにはサーバー起動中に `python3 example/plot_measurement.py` を実行します。別のクライアントからも直前の画像行列を取得できます。再測定やファイル転送・保存は行いません。

同期・非同期の `DeviceProxy` で `WI5000Ctrl` の全公開メソッドを使えます。`wi.close()` は装置 PC の共有機器接続を閉じます。

直接接続先を指定するときは `wi = DeviceProxy("WI5000Ctrl", server_ip="127.0.0.1", server_port=50051, logger=logger)` とします。`cip` 指定時も接続オブジェクトは転送せず、装置 PC で EtherNet/IP の状態を読みます。

`download_file()` の保存先と `start_ftp_server()` の保存先は利用 PC のパスです。後者では装置 PC で FTP 受信を開始し、`receive_file()` または `get_images()` で利用 PC に転送します。`get_images(result=...)` は取得済みの画像を利用 PC で確認します。

本体 FTP の匿名利用には既定引数を使います。登録アカウントでの単独取得には `FTP_USER` と `FTP_PASSWORD`、単独受信には `RECEIVER_USER` と `RECEIVER_PASSWORD` を両 PC で揃え、メソッドにも同じ値を指定します。引数は利用 PC で照合し、装置 PC は自身の設定で接続します。認証情報は RPC に載せません。`meas()` の自動受信には装置 PC の設定だけを使います。

測定中の二重要求は拒否されます。転送が切れたら測定を再発行せず、サーバー側の保存フォルダー名を `wi.get_measurement_results(save_dir, run="20261214_123045_123456")` のように指定します。省略時は最新回です。保存先の同名ファイルが異なる場合は上書きしません。
