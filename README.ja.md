# wi5000 v0.2.4

[![en](https://img.shields.io/badge/lang-en-red.svg)](README.md) [![ja](https://img.shields.io/badge/lang-ja-yellow.svg)](README.ja.md)

[![GitHub](https://img.shields.io/badge/GitHub-ohara--lab--su%2Fwi5000-181717?logo=github)](https://github.com/ohara-lab-su/wi5000/) [![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Documentation-222222?logo=githubpages&logoColor=white)](https://ohara-lab-su.github.io/wi5000/ja/) [![Ohara Lab](https://img.shields.io/badge/Ohara%20Lab-Home-4B5563?logo=homeassistant&logoColor=white)](https://ohara-lab-su.github.io/index.html)

KEYENCE WI-5000 を Python から直接、または gRPC 経由で制御します。`meas()` はトリガーを1回送り、同じ検査の合否・測定値・画像を保存します。**合格は `result["result"] == True`、不合格は `False`** です。通信失敗や判定の矛盾は例外になります。

## インストール

Python 3.9 以上が必要です。

```bash
pip install wi5000
```

gRPC や画像表示に必要な追加パッケージは[セットアップ](docs/ja/setup.md)を参照してください。

## 接続確認

Python の対話環境から、撮像せずに本体のモードを確認できます。`wi_ip` は本体、`receiver_ip` は装置 PC の IP アドレスです。

```pycon
>>> from wi5000 import WI5000Ctrl
>>> wi = WI5000Ctrl(wi_ip="192.168.10.20", receiver_ip="192.168.10.30")
>>> try:
...     mode = wi.get_mode()
... finally:
...     wi.close()
...
>>> mode
'RUN_MODE'
```

最初の無手順操作で自動接続し、同じインスタンスでは `close()` まで接続を再利用します。
設定モードの場合は `'SETUP_MODE'` が返ります。

## 測定前の設定

1. [接続と本体設定](docs/ja/setup.md) に従い、通常撮像・外部 Ethernet トリガー、画像の毎回出力・自動命名を確認します。内部トリガーでは運転移行だけで撮像が始まります。
2. [config_wi5000.yml](example/config_wi5000.yml) を確認します。例では装置 PC から WI の `192.168.10.20:8500` に接続し、WI から装置 PC の `192.168.10.30:2121` に FTP で画像を送ります。`config=` 指定時は省略項目の既定値を含む設定一式が優先されます。IP を直接渡す場合は `config` を省略します。
3. [format.json](example/local/format.json) を本体出力に合わせます。配布例は HEIGHT、CONTRAST と TCP 測定行1行を待ちます。
   テキスト列の名前は `ethernet.fields` と `ftp.fields` にそれぞれ本体の出力順で並べます。
   配布例では `日時` が年から秒までの6列に対応し、7項目で12列を読み取ります。
   累積測定回数は `result["fields"]["累積測定回数"]` でゼロ埋めを保った文字列、
   `result["hardware"]["total_measurements"]` で整数として取得できます。
   画像だけなら `ethernet.enabled` と `ftp.enabled` を両方 `false` にします。[列順と画像名の設定](docs/ja/format.md)

## 画像名 `image_names` は WI のファイル名から転記する

**`image_names` に任意の名前は使えません。** WI の［表示 / 出力設定］→［画像出力］で
［自動命名］を使い、BMP 名の `_IMG_` と末尾の `_OK.bmp` または `_NG.bmp` の間を
大文字で [format.json](example/local/format.json) に書きます。

| WI が送ったファイル名 | `image_names` に書く値 |
|---|---|
| `261216_190227_0000000069_IMG_HEIGHT_NG.bmp` | `HEIGHT`（高さ） |
| `261216_190227_0000000069_IMG_CONTRAST_NG.bmp` | `CONTRAST`（コントラスト） |

この2枚を待つ場合は、次の既定値を使います。

```json
{ "image_names": ["HEIGHT", "CONTRAST"] }
```

撮像回が付く場合は `HEIGHT_1` のように数字まで含めます。空の配列、重複、
`"高さ"` や `"height"` は `ValueError` になります。テキスト列の `fields` には
独自の名前を付けられます。

配列の長さが受信を待つ枚数です。WI の撮像回数は変わらず、`meas()` が送る
トリガーは1回です。

## 実行

サンプルは[実行環境](docs/ja/setup.md)を準備し、リポジトリ直下で実行します。**撮像するのは各列の `meas.py` です。同じ検査では片方だけを実行してください。**

| 操作 | 直接接続 | gRPC |
|---|---|---|
| 装置 PC でサーバー起動 | 不要 | `python3 example/run_server.py` |
| 撮像せずにモードを確認 | `python3 example/local/get_mode.py` | `wi.get_mode()` |
| 測定、保存、表示 | `python3 example/local/meas.py` | `python3 example/meas.py` |
| 測定結果の受信待ちを照会 | `python3 example/local/is_busy.py` | `python3 example/is_busy.py` |
| 最新の保存記録を取得 | `python3 example/local/get_measurement_results.py` | `python3 example/get_measurement_results.py` |
| 直前の画像を再表示 | 同じインスタンスで `get_last_measurement()` | `python3 example/plot_measurement.py` |

gRPC の既定値は同一 PC 用の `127.0.0.1:50051` です。別 PC では `SERVER_HOST` と `SERVER_IP` を装置 PC の到達可能な IP に合わせます。gRPC は認証・暗号化なし、FTP は平文です。信頼できる隔離 LAN 内で使用してください。

gRPC サーバーは起動時に WI へ接続し、終了まで接続を保持します。
サーバーは画面と `server.log` に記録し、日別に30世代を保持します。`SERVER_LOG_DIR` は YAML 基準です。未指定、null、ディレクトリがない場合は起動時のカレントに保存します。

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

どちらの登録名でも、`async_mode` を省略するか `False` を指定すると
`WI5000GrpcClient`、`True` を指定すると`AsyncWI5000GrpcClient` になります。
非同期版でも同じ画像と測定記録を取得できます。[接続例](docs/ja/setup.md)のように
`async_mode=True` で生成し、`await wi.get_last_measurement()` で取得します。

## Python から直前の検査を確認する

同じ PC で起動中のサーバーで測定が完了していれば、次の例で合否と画像サイズを取得できます。新しいトリガーは送りません。直接接続での測定は [測定例](docs/ja/measurement.md) を参照してください。

`wi5000.server_grpc` を読み込むと、WI-5000 が gRPC に登録されます。
共通の `device_proxy_factory.DeviceProxy` に登録名 `"WI5000Ctrl"` を渡すと、
既定で同期クライアントが生成されます。

```python
from x_logger import XLogger
# from wi5000.server_grpc import DeviceProxy
import wi5000.server_grpc  # noqa: F401
from device_proxy_factory import DeviceProxy

logger = XLogger(log_level="info", logger_name="wi5000_client")
wi = DeviceProxy("WI5000Ctrl", server_ip="127.0.0.1", server_port=50051, logger=logger)
last = wi.get_last_measurement()

logger.info(f"Measurement {last['measurement_number']}, passed={last['result']}")
for name, image in last["images"].items():
    logger.info(f"{name} {image.shape} {image.dtype}")
```

## 結果の読み方

- `meas(save_dir)` は日時フォルダーに `measurement.json`、設定した BMP、`run.log`、受信した場合は FTP の結果ファイルを保存します。直接接続は `example/local/results/`、gRPC は装置 PC の `example/server_results/` と利用 PC の `example/results/` です。
- `get_last_measurement()["images"]` は画像名ごとの NumPy 配列です。高さ BMP の画素は表示用で、物理的な高さへの換算は行いません。メモリの内容は次の測定やサーバー再起動で失われます。
- `get_measurement_results(save_dir)` は最新の保存記録を取得します。`get_images(result=result)` は保存先のパスを返します。転送失敗時は [保存回を指定して再取得](docs/ja/setup.md) できます。応答不明時に `meas()` を再実行すると追加撮像になる可能性があります。
- 直結と gRPC の `meas.py` は `WI5000ThreadCtrl` で測定し、結果待ちを並行して確認します。
  [スレッド版の使用例](docs/ja/measurement.md#測定中の状態照会)を参照してください。
- `is_busy()` は同じ制御インスタンスの `meas()` の結果待ちを示します。直結の `is_busy.py` は別インスタンスで起動するので単独では `False` です。`False` だけでは合否も測定完了も判定できません。同期プロキシの `close()` は共有機器接続を閉じます。

## 利用ガイド

[測定条件と結果](docs/ja/measurement.md) · [API 一覧](docs/ja/api.md) · [受信書式](docs/ja/format.md) · [ローカル例](example/local/example_README.md) · [変更履歴](CHANGELOG.ja.md)

実機の出力列、FTP 結果ファイル形式、状態信号の割付は接続先で確認してください。文書は Sphinx、MyST-Parser、sphinx-rtd-theme のある環境で `bash docs/build.sh` を実行すると `docs/_build/html/` に生成されます。

## 作者

K.NAKADA (kengo.nakada@gmail.com,kengo.nakada@mat.shimane-u.ac.jp)

K.OHARA (ohara@mat.shimane-u.ac.jp)
