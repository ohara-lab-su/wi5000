# WI5000Ctrl API 一覧

[![en](https://img.shields.io/badge/lang-en-red.svg)](https://ohara-lab-su.github.io/wi5000/en/api.html) [![ja](https://img.shields.io/badge/lang-ja-yellow.svg)](https://ohara-lab-su.github.io/wi5000/ja/api.html)

[![GitHub](https://img.shields.io/badge/GitHub-ohara--lab--su%2Fwi5000-181717?logo=github)](https://github.com/ohara-lab-su/wi5000/) [![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Documentation-222222?logo=githubpages&logoColor=white)](https://ohara-lab-su.github.io/wi5000/ja/) [![Ohara Lab](https://img.shields.io/badge/Ohara%20Lab-Home-4B5563?logo=homeassistant&logoColor=white)](https://ohara-lab-su.github.io/index.html)

`from wi5000 import WI5000Ctrl` で読み込みます。`wi_ip` は本体、`receiver_ip` は制御通信の送信元兼 FTP 受信側です。制御ポート `port=8500`、本体 FTP の `ftp_port=21`、自動受信の `receiver_port=2121` を区別してください。接続時の `timeout` は既定5秒です。

直接接続では、最初の無手順操作で自動接続します。`connect()` は事前に接続したい場合に使います。
接続中に呼んでも未取得の測定行は保持されます。`trigger()` から結果の受信までは
同じインスタンスを使い、すべての操作を終えたら `finally` で `close()` します。
保存結果の読み込みや既定値の設定では WI に接続しません。

## ローカルと同期 DeviceProxy の違い

`WI5000Ctrl` の公開メソッドは両方で同じ名前を使います。サーバーが保持する機器接続、測定の既定値、直前画像はクライアント間で共有されます。

| 操作 | 直接接続 | 同期 gRPC |
|---|---|---|
| `meas(save_dir)` | 指定先に保存 | 装置 PC に保存後、同じ回を利用 PC の指定先へ転送 |
| `get_last_measurement()` | 同じインスタンスのメモリ | サーバーの最新の画像行列と測定情報を分割転送 |
| `get_measurement_results(save_dir)` | 保存先の最新回を読込 | サーバーから最新回を取得。`run=` で日時フォルダー名を指定可能 |
| `close()` | 機器接続を終了 | 装置 PC の共有機器接続を終了 |
| `close_channel()` | 対象外 | 利用 PC のチャネルのみ終了 |

ローカルの例外型は通信境界を越えると変わることがあります。サーバーの `server.log` で失敗箇所と TG の受付有無を確認してください。

## 接続とモード

| API | 動作 |
|---|---|
| `connect()` / `close()` | 制御接続を開く。close は FTP 受信と FTP クライアントも終了 |
| `echo(text="WI5000")` / `get_controller_time()` | 英数字1～128文字の往復確認と本体時計の読出し |
| `get_mode()` / `set_mode(mode)` | RUN_MODE または SETUP_MODE を完全一致で指定。定数も使用可 |
| `run_mode()` / `setup_mode()` | 運転／設定へ移行。内部トリガーでは運転移行で撮像開始 |
| `is_maintenance_running()` | ヘッドのメンテナンス中なら True |
| `clear_error()` / `save_settings()` | 本体のエラー解除／現在の検査設定と環境設定を保存 |

## 測定条件

| API | 動作 |
|---|---|
| `get_program()` / `set_program(card, number)` | SD 番号と検査設定番号。切替で未保存の変更が失われる |
| `get_execution_condition()` / `set_execution_condition(number)` | 実行条件番号を照会／変更（0～99） |
| `set_trigger_delay(delay_ms, capture=None)` | 遅延 0～999 ms。複数回撮像時のみ撮像回を指定 |
| `get_judgment_limits(tool, item)` | 下限、上限をこの順に取得 |
| `set_judgment_limits(tool, item, lower, upper)` | 即時変更と照合。失敗時に書込済みの値は残る |
| `configure_measurement(*, condition=None, delay_ms=None)` | 運転中に指定項目を適用。引数なしでは SD、検査設定、実行条件を照会 |
| `set_meas_defaults(*, program=None, condition=None, delay_ms=None, limits=None)` | Python 側の既定値を一括置換。引数なしで解除 |
| `set_result_source(source)` | ethernet または ftp を採用。受信の有無は別設定 |

## 測定と状態

| API | 動作 |
|---|---|
| `meas(save_dir, …)` | 受信準備、TG 1回、画像照合、保存。オプションは下記参照 |
| `start_measurement(cip=None)` | 必要時に運転へ移行し TG の受付まで待つ。画像の受信準備は呼出側で行う |
| `trigger()` | TG を直接送信。meas と重ねると追加の撮像になる |
| `is_busy(cip=None)` / `get_measurement_status(cip=None)` | 結果待ちの真偽値（`cip=True` では本体の撮像中・処理中）／本体信号の辞書（state、run、ready、busy、exposure_busy） |
| `set_trigger_enabled(enabled)` | 全トリガー入力を許可／禁止。受付済みの測定は継続 |
| `set_all_measurement_outputs_enabled(enabled)` | 画像・結果・端子出力を一括制御。禁止すると出力バッファーも消去 |

## 結果とファイル

| API | 動作 |
|---|---|
| `get_measurement_results(save_dir)` | 最新の保存結果を返す。最新回が未保存なら FileNotFoundError |
| `get_last_measurement()` | 直前の measurement_number、result、measurements、images（画像名から NumPy 配列への辞書）をメモリから取得 |
| `get_images(result=result)` | 保存画像のパスを設定順に返す。result 省略時は起動済み FTP で image_names の画像を待つ |
| `read_result()` / `read_result_text()` | 無手順の1行を消費し、bytes または文字列で返す |
| `get_buffered_measurement_lines()` / `get_measurement_record()` | 受信済みの完全な行を取得／先頭が10桁の測定番号の行を1件取得 |
| `start_ftp_server(save_dir, user, password, *, port=21)` | 手動受信用。既存フォルダーと receiver_ip が必要。meas の自動受信とは併用不可 |
| `receive_file(timeout=None)` / `stop_ftp_server()` | 保存完了した1件のパスを取得／待受を終了 |
| `list_files(directory="")` / `download_file(remote_path, save_path)` | 本体 FTP の一覧取得／既存ファイルを上書きせずダウンロード |
| `export_history_images(measurement_number="NW", *, ng_only=False, usb_hdd=False)` | 本体の履歴を SD2 または USB HDD へ書き出す。同名ファイルは上書き |

## meas のオプションとエラー

```python
result = wi.meas(
    save_dir,
    condition=None,
    delay_ms=None,
    program=None,
    limits=None,
    timeout=60.0,
    cip=None,
    remote_dir=None,
)
```

`program`、`condition`、`delay_ms`、`limits` は [測定条件](measurement.md) を参照してください。`timeout=60.0` は TG 受付後の秒数です。`cip=True` で、直結・遠隔とも装置を制御する側が測定前後の信号を確認します。
直結では接続済みの CIPDriver も指定できます。`remote_dir` は本体の画像フォルダーから新しい画像を取得する場合に使い、FTP 結果ファイル受信とは併用できません。

本体の ER 応答では `WI5000Error.command` と `code` を確認します。受信期限切れは `TimeoutError`、解析済みの総合判定と画像の矛盾は `ValueError` になります。
測定行の書式が合わない場合は `result_lines` と `parse_error` に原文と理由を残します。
測定が受理されたか分からない状態で TG を再送しないでください。測定・状態照会・結果取得のローカルと gRPC の各サンプルは起動時に XLogger を1個作り、同名の .log に操作順と失敗理由を残します。既定は INFO です。状態照会の内部処理や命令名を追うには XLogger の log_level を "debug" にします。plot_measurement.py 単独実行時は画面だけに出力します。

## 処理を担当するクラス

- `WI5000Ctrl` が設定、受信開始、測定、照合、保存を順番に呼び出します。
  測定後も制御接続を維持します。通信断を検出した場合は例外を返して切断し、
  次の無手順操作で再接続します。失敗した操作は自動再送しません。
- `WI5000ThreadCtrl(wi, logger=logger)` は直結または同期 DeviceProxy を使う窓口です。
  サーバーも専用ワーカーで測定し、結果待ちの照会は別の RPC で処理します。
  `meas()` は同期版と同じ引数を受け取り、`Future` を返します。測定中の再要求は
  `RuntimeError` になります。`is_busy()` で結果待ちを、`future.done()` で処理終了を、
  `future.result()` で結果や例外を確認します。`shutdown()` はワーカーだけを終了します。
- `WI5000Driver` は無手順コマンドと測定行を読み分けます。状態信号は別の EtherNet/IP 接続で読みます。`get_measurement_status()` の `cip` を省略すると、その照会のために接続・切断します。渡した接続は呼出側で閉じます。
- `WI5000FTPServer` は WI から送られてくるファイルを受信し、`WI5000FTPClient` は本体が公開するファイルを取得します。両者が受け持つ通信の向きは逆です。
- `WI5000Format` が [出力列](format.md) を型付きの辞書に変換します。ロガーを初期化時に渡すと、各クラスの呼び出しを同じログで追跡できます。

## gRPC のコード補完

同期・非同期の `DeviceProxy` で `WI5000Ctrl` の全公開メソッドを使えます。`wi.close()` は装置 PC の共有機器接続を閉じます。

[接続例](setup.md)のように `wi5000.server_grpc` を読み込んでから、
`from device_proxy_factory import DeviceProxy` で共通 Factory を使います。
`DeviceProxy("WI5000Ctrl", ...)` と別名 `"wi5000"` は、どちらも既定で
同期の `WI5000GrpcClient` を返します。

[セットアップ](setup.md) の `python -m wi5000.install-pyi` で共通 Factory の
戻り型を `device_proxy_factory-stubs/core.pyi` に生成します。
`async_mode=True` の戻り型は`AsyncWI5000GrpcClient` です。
`wi5000.server_grpc` の `sync_client.pyi` に同期版、`async_client.pyi` に非同期版の
操作を定義しています。
従来の機器別 `DeviceProxy` の戻り型は同じディレクトリの `__init__.pyi` にあります。

公開メソッドや登録名を変更した場合は、grpc-frame を導入した環境で
リポジトリ直下から次のコマンドを実行し、WI-5000 側の型スタブを再生成します。

```bash
PYTHONPATH=src python3 -m wi5000.server_grpc.make_pyi
```
