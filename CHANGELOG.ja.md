# 変更履歴

[![en](https://img.shields.io/badge/lang-en-red.svg)](CHANGELOG.md) [![ja](https://img.shields.io/badge/lang-ja-yellow.svg)](CHANGELOG.ja.md)

[![GitHub](https://img.shields.io/badge/GitHub-ohara--lab--su%2Fwi5000-181717?logo=github)](https://github.com/ohara-lab-su/wi5000/) [![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Documentation-222222?logo=githubpages&logoColor=white)](https://ohara-lab-su.github.io/wi5000/ja/) [![Ohara Lab](https://img.shields.io/badge/Ohara%20Lab-Home-4B5563?logo=homeassistant&logoColor=white)](https://ohara-lab-su.github.io/index.html)

## v0.2.6 (2026-12-24)

- bugfix
  <!-- modified by K.NAKADA (kengo.nakada@gmail.com,kengo.nakada@mat.shimane-u.ac.jp) -->

## v0.2.5 (2026-12-24)

- bugfix
  <!-- modified by K.NAKADA (kengo.nakada@gmail.com,kengo.nakada@mat.shimane-u.ac.jp) -->

## v0.2.4 (2026-12-22)

- パッケージの `__version__` と `version.py` の `version()` で、
  インストールした配布物の版を取得できる。版番号は pyproject.toml で管理する。
  <!-- modified by Kengo NAKADA (kengo.nakada@gmail.com) -->

## v0.2.3

- 同期クライアントを `client.py` から `sync_client.py` に移しました。
  旧モジュールを直接参照していた場合は、従来からの公開入口
  `from wi5000.server_grpc import WI5000GrpcClient` を使ってください。
- `is_busy(cip=True)` は直結・遠隔とも、装置を制御する側で本体信号を読みます。
  引数の省略時は従来どおり測定結果の待機状態を返します。
  遠隔で本体信号を使う場合は `cip=True` を指定してください。
  接続済みの CIPDriver を渡す使い方は直結時に利用できます。
- 状態照会と測定開始は `WI5000Ctrl` の公開操作を動的に結合します。
  測定の排他、通常の測定結果、ファイルの保存先と転送は従来の契約を維持します。
- gRPC の利用例では通信チャネルの終了を通信層に任せます。
- 非同期専用の `AsyncWI5000GrpcClient` を追加しました。`async_mode=True` でも
  同期版と同じ `config=`、画像の復元、利用 PC への保存、保存回を指定した再取得が使えます。
  非同期の機器操作は `await` で結果を受け取ります。
- [DeviceProxy Factory の型補完](docs/ja/setup.md)を更新する
  `python -m wi5000.install-pyi` を追加しました。導入後に IDE と同じ Python で
  実行すると、`WI5000Ctrl` と `wi5000` の同期・非同期の戻り型が補完されます。
- `grpc` と `examples` は `device-proxy-factory>=0.0.2` を必要とします。
  基本依存、既定の同期クライアント、測定・転送方法は変わりません。

## v0.2.2

### 変更

- gRPC のサンプルと[接続例](docs/ja/setup.md)で、機器の登録に `wi5000.server_grpc`、
  クライアントの生成に `device_proxy_factory.DeviceProxy` を使うようにしました。
  従来の import も引き続き使えます。登録名 `"WI5000Ctrl"`、別名 `"wi5000"`、
  同期の既定動作、測定方法は変わりません。
- `grpc` と `examples` の追加依存に `device-proxy-factory` を加えました。
  基本のインストールに必要なパッケージは変わりません。

## v0.2.1

### 追加

- `format.json` の `ethernet.fields` と `ftp.fields` に、本体の項目名や任意の列名を
  出力順に指定できます。`null` は1列を読み飛ばします。従来の分類付きキーも使えます。
- `meas()` は採用した経路の各列を `result["fields"]` に文字列で保存します。
  直結と gRPC の測定例・保存記録の読込例は、測定番号と項目名ごとの値を表示します。

### 変更

- `日時` が年・月・日・時・分・秒の6列で届く場合も、1項目として読み取れます。
  配布例は7項目で12列を読み取り、累積測定回数・累積OK回数・累積NG回数を
  `hardware` に整数で格納します。総合判定を出力する場合は、その位置に `総合判定` を追加してください。
- [受信書式](docs/ja/format.md) に、WI の自動命名から `image_names` に転記する部分と
  画像が揃う条件を明記しました。画像名には任意の別名を使えません。

## v0.2.0

### 追加

- `WI5000ThreadCtrl` に直結の `WI5000Ctrl` または同期 `DeviceProxy` を渡すと、
  測定中に状態を照会できます。`meas()` が返す `Future` から結果と例外を取得します。
  同じワーカーで処理中の測定がある場合、次の測定要求は拒否されます。
- 撮像せずにモードを確認する `example/local/get_mode.py` と、
  同期版・スレッド版のクラスファイルを直接実行して1回測定する例を追加しました。

### 変更

- 引数なしの `is_busy()` は、同じ制御インスタンスの `meas()` が TG 受付後に
  結果を待っている間だけ `True` を返します。Ethernet の測定行を受信すると
  画像保存中でも `False` に戻ります。本体信号の取得には `get_measurement_status()` を使います。
- gRPC サーバーは起動時に機器に接続し、専用ワーカーで測定します。
  終了時は測定の終了を待ってから切断します。起動コマンドは `python3 example/run_server.py` です。
- `pycomm3`、`PyYAML`、`xlogger-py` を標準の依存関係に含めました。
  従来の `[config]` と `[status]` の指定も引き続き使えます。
- `format.json` の例に Ethernet 測定行の8列を定義しました。
  本体が実際に出力する列数と順序に合わせて設定してください。

### 修正

- `get_mode()` などの無手順操作で初回に自動接続し、測定後も接続を再利用します。
  直結では利用後に `close()`、同期プロキシでは `close_channel()` を呼びます。
- TCP・FTP の測定行で列数、CSV の書式、型が合わないときも画像の保存を続けます。
  採用した行の原文は `result_lines`、原因は `parse_error` に残ります。
  Ethernet 受信のタイムアウト時は未終端のバイト数と想定する終端を表示します。

## v0.1.1

### ドキュメント

- README のインストール手順を `pip install wi5000` に統一しました。gRPC、直接接続のサンプル、状態照会、画像表示に必要な追加パッケージは、セットアップガイドに実行する PC 別にまとめました。
- README に、撮像せずに `get_mode()` で接続を確認する例を追加しました。直前の測定結果を取得する例では、同じ PC 上のサーバーの IP アドレスとポートを `DeviceProxy` に直接指定するようにしました。
- 測定ガイドと直接接続のサンプル説明書では、インストール済みのパッケージを使い、`PYTHONPATH` を指定せずに実行する手順に変更しました。

## v0.1.0

### 追加

- 同期 `DeviceProxy` で `WI5000Ctrl` の公開操作を利用できます。測定記録と画像を分割転送し、装置 PC と利用 PC に同じ日時名で保存します。転送をやり直す場合は `get_measurement_results(save_dir, run=日時名)` で保存回を指定できます。
- `get_last_measurement()` は直前の測定番号、合否、測定値、画像の NumPy 配列をメモリから返します。サーバーが保持している間は別のクライアントからも再表示できます。
- `format.json` の `image_names` で取得する画像種別と撮像回を指定できます。`result["image_paths"]` は画像名と保存先の対応です。
- `Config` による YAML 設定、同期クライアントと Factory の型スタブ、追加依存関係 `config`、`images`、`grpc` を追加しました。サーバーの操作ログは画面と日別の `server.log` に出力します。

### v0.0.0 からの移行

- 直接接続のスクリプトと `format.json` を `example/local/` に移動しました。`example/` 直下の同名スクリプトは gRPC 用です。従来の IP 指定も使えます。`config=` を渡す場合は設定一式が直接引数より優先されます。
- `get_images()` の戻り値は設定順のパスのタプルです。2枚固定で展開するコードは `image_names` を確認してください。省略時は従来の HEIGHT、CONTRAST の順です。旧版の保存記録も読み込めます。
- `plot.py` による保存画像の表示を、測定直後の描画と `example/plot_measurement.py` によるサーバーの直前画像の再表示に変更しました。再起動後は保存記録と BMP を使用してください。

## v0.0.0

### 追加

- `WI5000Ctrl.meas()` で受信開始、条件設定、トリガー発行、画像ペアの照合、結果保存を行えるようにしました。`set_meas_defaults()` で測定時の既定値を設定できます。
- `get_judgment_limits()` と `set_judgment_limits()` で項目別の公差を読み書きし、変更後に読み戻して照合します。
- FTP 結果ファイルと Ethernet 無手順の測定行に別々の列定義を適用し、採用した経路の値と出力設定を保存します。
- 状態照会、保存結果の再表示、XLogger による操作記録、日英の利用手順と API リファレンスを追加しました。
- `plot.py` 単独でも保存結果を描画できるようにし、測定番号、合否、取得済みの測定値を表示。各クラスから XLogger を直接呼び出す構成に変更しました。

### 移行時の注意

- `WI5000Ctrl` の接続引数は `host` から `wi_ip`、`local_ip` から `receiver_ip` に変更しました。ドライバーの引数は従来どおりです。
- 上位の `get_mode()` は整数 0/1 に代わり `"SETUP_MODE"` または `"RUN_MODE"` を返します。`set_mode()` にも同じ名前を使います。
- 検査の合否は `result["result"]` で取得します。保存済みの旧 `verdict` は読込時に変換し、元のファイルは変更しません。
- `get_images()` は受信中の画像ペアと保存済みの画像の両方に対応します。後者では `result=` を指定してください。
- 各サンプルの起動時に生成したロガーを各クラスで共有し、既定を INFO に変更しました。保存結果はインスタンスの `wi.get_measurement_results(save_dir)` で読み込みます。クラスからの直接呼び出しは廃止しました。

[利用手順](README.ja.md)
