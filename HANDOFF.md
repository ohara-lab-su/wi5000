# WI-5000 開発引継書

更新日 2026-12-17（JST）｜作業場所 `/Users/nakada/zaiene_dev/wi5000`

## 現在の到達点

v0.2.3 のリリース準備。ローカルの v0.2.2 タグと着手時の HEAD は別コミットだが、
追跡ファイルの内容は一致。タグ作成、配布物の作成、公開は未実施。

`grpc` と `examples` で device-proxy-factory 0.0.2 以上を指定。
IDE と同じ Python で `python -m wi5000.install-pyi` を実行する。
`wi5000.server_grpc` の登録名と別名ごとに gRPC の実登録を
`update_device_stub` に渡す。同期の WI5000GrpcClient は SyncGrpcClient、
非同期の AsyncWI5000GrpcClient は AsyncGrpcClient をそれぞれ直接継承する。
両方で config の優先順を維持する。各クライアントは測定・結果転送の3操作と
FTP 認証・保存先・画像の5操作を上書きし、残り33操作は Describe で結合する。
非同期版は該当する結合済み操作を await し、同期ストリームの受信・検証・保存は
asyncio.to_thread で実行する。受信処理は既存の WI5000ResultStream に置く。
利用 PC では WI5000Ctrl を生成しない。

WI5000Ctrl が CIP 信号照会の契約を持つ。cip=True は実行側で接続を開く指定で、
接続済み CIPDriver の指定は直結用。is_busy、get_measurement_status、
start_measurement のクライアント上書きと、get_measurement_status のサーバー
上書きを廃止した。サーバー側の残り7操作は、装置 PC の保存先、測定の排他と
保存回、FTP 認証、転送用識別子を扱う。機器処理には WI5000Ctrl を使う。
起動側で生成した XLogger を各処理へ渡し、チャネル管理は通信層に任せる。
check_api で両方の生成スタブとサーバーを WI5000Ctrl の公開 41 操作に照合した。

DeviceServer が測定の受付、排他、応答時点を管理する。現在の WI5000GrpcServer は
同期の WI5000Ctrl.meas() を機器側のワーカーに渡し、保存完了まで測定 RPC の
応答を待つ。二重測定は WI5000ThreadCtrl で拒否する。結果待ちの is_busy() は
同じ制御インスタンスに対する別の RPC で照会できる構成。grpc_frame の
RPC ワーカーと AsyncGrpcClient の await は通信を扱う。測定の実行方針は
これらの設定と独立して確認する。現行版の実機での並行照会は未確認。

Python 3.12.11、grpc-frame 0.6.3、ローカルの Factory v0.0.2 のソースで確認。
プロジェクト内に一時的に設定した PYTHONUSERBASE で2回実行し、生成した3ファイルの
ハッシュが一致。WI5000Ctrl と wi5000 の両方で省略時・False は WI5000GrpcClient、
True は AsyncWI5000GrpcClient。導入済みの Factory 0.0.1 に生成機能はなく、
導入環境は変更していない。配布物、PyCharm の表示、他機器との併用、実機は未確認。

### v0.2.2 までの記録

`grpc` と `examples` の追加依存に `device-proxy-factory` を加えた。
gRPC の利用例4本と日英の README・Pages は旧 import をコメントに残し、
`from device_proxy_factory import DeviceProxy` を使う。
`example/meas.py` は型注釈用の `WI5000GrpcClient` の import が機器登録も兼ねる。
ほかの3本は `import wi5000.server_grpc` で登録する。
機器側の登録と旧公開入口、生成時の引数、測定・転送処理は変更していない。

Python 3.12.11、grpc-frame 0.6.3、device-proxy-factory 0.0.1 で両方の
import を個別に確認した。共通 Factory から `WI5000Ctrl` と別名 `wi5000` が
gRPC の登録に解決され、既定は同期の `WI5000GrpcClient`。
導入済みの共通 Factory の `core.pyi` に両名の同期戻り型がある。
クライアント生成、実機通信、PyCharm の補完表示、配布物は未確認。

無手順操作は WI5000Ctrl が初回に自動接続し、測定後も同じ接続を再利用する。
通信断を検出しても命令は再送せず、次の操作で再接続する。
旧版では直結で close()、遠隔で close_channel() を使用していた。
gRPC サーバーは起動時に本体に接続し、接続失敗時は起動を中止する。
公開41操作をサーバークラスと型スタブに照合した。自動接続の実機確認は未実施。

12 月 16 日の利用者ログで Python 3.12.11 の pycomm3 読込後、
運転モードでも 192.168.10.20:44818 への接続がタイムアウトした。
44818 の接続失敗の原因は未確定。現在の is_busy() は既定で EtherNet/IP を開かない。
WI5000Ctrl.meas() は同期実行のまま、TG 受付から最初の TCP 完全行まで結果待ちを示す。
FTP のみの場合は結果取得後に解除する。直結と同期 DeviceProxy のスレッド実行は WI5000ThreadCtrl が担当する。
1台につき1つのワーカーを使い、重複要求を拒否する。結果・例外は future.result() で取得する。
shutdown() はワーカーだけを解放する。旧版では直結は wi.close()、同期プロキシは wi.close_channel() で終了していた。
装置側では WI5000GrpcServer が共有接続の同期版を WI5000ThreadCtrl に渡し、測定を委譲する。
FTP の内部操作はワーカーで識別する。RPC では保存回の識別子を返し、Future は送信しない。
サーバー停止時はワーカー終了後に機器接続を閉じる。
例外時も解除し、画像照合と測定の成否は meas() で確認する。サーバーの同じインスタンスを
別ワーカーから照会できる。変更後の実機並行照会は未確認。

ローカル例は example/local/、同期 gRPC 例は example/ 直下。旧版の height_path、contrast_path を含む模擬記録を原本の変更なしで image_paths に復元し、画像行列のコピーを変更しても保持結果が変わらないことを確認。公開41操作を日英 API 一覧・同期スタブと照合した。

3本のサンプルの呼び出しをモックで確認。meas() はローカルの模擬通信で検証。設定モードからの R0 と TG 各1回を模擬通信5件で確認。現行版の実機動作は未確認。ツール別測定値の選定は保留中。

## 直前の画像取得

96M16364 の 6-14 に従い、[format.json](example/local/format.json) の image_names には自動命名の画像種別と撮像回を設定する。[設定例](example/local/format.md)。出力総数はファイル名から分からないため本体の出力と合わせる。測定開始は TG 1回のまま。複数回撮像の追加トリガーや連番命名は対象外。

Python 3.12.11、grpc-frame 0.5.11 で公開41操作の Describe・同期プロキシ・生成スタブを照合。127.0.0.1 で未測定時のエラーと、合成画像1枚・3枚の分割転送、別クライアントからの再取得、全画素一致を確認。別途、FTP 受信通知を模擬し、逆順の BMP 1～3枚を測定、記録転送、試験用ファイル削除後の行列取得、両例の Agg 描画まで確認。実機の複数回撮像・別 PC・GUI は未確認。

## 検査合否と測定条件

- `meas()` と `get_measurement_results()` の戻り値の `result["result"]` は画像群の総合判定（OK=True、NG=False）。旧記録の verdict を読込時に変換する。採用したテキストの judgments.overall（0=OK、1=NG）が画像と異なる場合は例外。未取得を NG にしない。
- [設定と戻り値一覧](example/local/example_README.md) を参照。program、condition、delay_ms、limits は meas 引数、set_meas_defaults の既定値、本体現行値の順。検査設定の切替は未保存の変更を破棄する。ツールの公差は数値の下限・上限を DR で読み、変更時だけ DW 後に再照合する。途中失敗時の復元はない。
- 96M16364 の 3-2～3-5、4-3、4-6、4-72、6-3、6-18、9-7～9-12、10-2、10-5 を参照。ヘッド型式、実距離、領域、ツール番号、単位、公差は実機未確認。設置距離を基準距離 18 mm と仮定しない。
- ローカル模擬通信5件で設定切替、実行条件、遅延 0 の優先、公差変更と読戻し、合否の保存を検証。模擬応答で画像とテキストの判定矛盾、読戻し不一致時の TG 抑止、旧記録の変換を確認。実機への書き込みは未検証。

## 次に取り組む課題

最優先は、測定可能・撮像中・処理中・終了を区別する状態監視。現在の実装と不足分を以下に示す。

| 入口 | 実際の動作 | 検証状況・制約 |
|---|---|---|
| `meas(save_dir, ...)` | 必要時に接続し、TG 1回、画像取得、測定番号の照合、日時フォルダーへの保存まで行う。受信済み測定行を消費する | 既定は画像2枚と無手順の1行。cip 指定時は画像取得後の RUN と BUSY・EXPOSURE_BUSY 解除も必須 |
| `get_controller_time()`、`get_buffered_measurement_lines()` | TR で時計を照会。測定テキストは受信済みの完全な行を消費し、未着なら空リストを返す | meas から受信側に照合を委譲 |
| `get_mode()`、`set_mode(mode)` | Ctrl は SETUP_MODE（設定モード）と RUN_MODE（運転モード）を文字列で扱う。set_mode は定数と同じ綴りの文字列だけを受け付ける。Driver は RM で設定 0・運転 1 を照会、R0・S0 で切替 | 運転モードだけでは測定中か分からない |
| `configure_measurement()` | SD 番号、検査設定番号、実行条件番号を返す。指定時だけ実行条件と撮像遅延を変更 | 撮像条件全体の読出しではない |
| `start_measurement(cip=None)` | 必要時に運転へ移行し TG を1回送る。cip=True または直結で接続済み CIPDriver を渡すと発行前に状態確認 | 受付後の連続監視はない |
| `is_busy()` | 同一インスタンスの meas() が結果待ちなら True | cip 明示時のみ（遠隔は装置 PC で照会）本体の EXPOSURE_BUSY または BUSY |
| `get_measurement_status(cip=None)` | 省略時は自動で接続・切断し、EtherNet/IP の入力 Assembly 100、属性 3 を1回読む | 実機の設定と割付は未確認 |
| `get_measurement_record()` | Ethernet 無手順の「10桁の測定番号,測定値,…」を1行受信し、番号と全文を返す | 本体状態を監視しない。 |
| `get_measurement_results(save_dir)` | 最新の日時フォルダーから測定結果を読む | 未保存なら以前の回を返さず FileNotFoundError |
| `get_images(result=...)` | 保存済み結果から全画像のパスを返す | 通信もトリガーも行わない |
| `get_images()` | 自動命名の日時・測定番号・総合判定が一致する全 BMP を設定順で返す | 測定番号省略時は最初に揃った組。他の入力や滞留分とは区別できない |
| `set_trigger_enabled(False)` | TE,0 で以降の全トリガー入力を禁止 | 受付済みの測定は継続する。進行中の測定を取り消す API は未実装 |
| `set_all_measurement_outputs_enabled(enabled)` | ドライバーの `set_output_enabled` に委譲し、OE で画像・測定結果・端子出力を同時に切り替える | 禁止時は出力バッファーも消去。画像だけの切替は不可。実機未検証 |

### 状態監視の再開手順

1. [状態読取り実装](src/wi5000/wi5000_driver.py) と本体マニュアル 9-72、9-74、実機の［データ構成］を照合する。現行コードは先頭を0バイト目として、1バイト目の bit 0 を READY、3バイト目の bit 0～2 を順に RUN、BUSY、EXPOSURE_BUSY と解釈する。これは現行コードの想定。実機でこの割付が有効かは未確認。
2. Ethernet 無手順と EtherNet/IP は別接続。EtherNet/IP の有効化状況、PLC リンクとの排他、設定反映時の再起動を確認する。状態取得の単体例は [is_busy.py](example/local/is_busy.py)。この例は TG を送らない。
3. 状態監視を実装する際は、撮像中の短い信号を取り逃がす場合、コマンド処理でも BUSY が立つ場合、測定開始前から BUSY がオフの場合を区別する。完了の根拠がない場合や通信断を成功として返さない。タイムアウトと再送禁止を維持する。
4. meas() の cip 指定時は画像取得後に処理状態を再照会する。TG 直後からの連続監視や画像に依存しない終了判定は未実装。次回は本体の信号割付とmeas() を実機で確認する。

## 接続設定

起動例は [config_wi5000.yml](example/config_wi5000.yml) をスクリプト基準で読み、Config インスタンスを渡す。config 指定時は YAML 省略項目も含め Config の値を優先する。config 省略時は個別引数、既定値の順。Config.load_yaml はプロセス全体の既定値を変えるので通常例には使わない。FORMAT_FILE は YAML 基準。PyYAML は標準依存に含む。
Python 3.12.11 でConfig と直接値の競合、直接指定のみ、不正値の拒否を確認。grpc-frame 0.5.11 と 0.5.21 のループバックで別作業ディレクトリから YAML 経由の起動と模擬記録の取得を確認。実機は未接続。

## 実機構成

| 用途 | 送信元 → 接続先 | 備考 |
|---|---|---|
| 制御・数値結果 | Mac `192.168.10.30` → WI `192.168.10.20:8500` | TCP、終端 CR。数値結果は同じ接続に本体が出力する |
| 画像直接転送 | WI `192.168.10.20` → Mac `192.168.10.30:2121` | パッシブ FTP。ユーザー `wi`、パスワード空欄。受信設定は [meas.py](example/local/meas.py) |
| 本体の既存ファイル取得 | Mac → WI `192.168.10.20:21` | 別経路。匿名読取り。装着有無は未確定 |
| 本体画面の操作 | Windows → WI の PC 用 USB 端子 | WI-H1 の WI Series Terminal-Software からリモートデスクトップで操作 |

本体の FTP 設定画面上段が Mac への送信先、下段が WI 自身の待ち受け。SD1 は本体動作用、SD2 はオプション。直接転送に SD2、外付け HDD、Mac の常設 FTP サービスは不要。内蔵 SSD を保存先とする仕様は確認されていない。

新しい measurement.json の mode は RUN_MODE。既存の数値や日本語名は読み込み時に変換しない。

測定番号（measurement_number）は WI の［測定回数］に対応する累積番号。リセットで再使用される。測定の繰り返し数は指定しない。

## gRPC の入口

[run_server.py](example/run_server.py) が WI に接続する Mac の起動例。利用 PC は [meas.py](example/meas.py)、[is_busy.py](example/is_busy.py)、[get_measurement_results.py](example/get_measurement_results.py) から同期 DeviceProxy("WI5000Ctrl", ...) を使う。[起動・接続手順](README.ja.md) を参照。既定の 127.0.0.1:50051 は同一 PC 用。WI の受信設定は example/local/format.json を共用する。

src/wi5000/server_grpc/ に登録、サーバー、分割転送、同期・非同期クライアントを分離した。装置側は example/server_results、利用側は example/results の下に同じ日時名で保存する。転送のみの再試行には get_measurement_results(save_dir, run=日時名) を使う。通信断で TG の成否が不明なら再発行しない。

WI5000GrpcServer は WI5000Ctrl を継承する。起動関数の ctrl= に初期化済みインスタンスを渡す場合は同じ save_dir の WI5000GrpcServer を指定する。同期 DeviceProxy の close は共有機器接続を閉じ、close_channel は利用 PC のチャネルだけを閉じる。単独 FTP の装置側保存先は server_results/ftp/ 以下。登録アカウントは両 PC の設定を揃える（[設定](docs/ja/setup.md)）。

旧版は Python 3.12.11 と grpc-frame 0.5.11、手元の 0.5.21 でループバック試験。公開40操作の Describe・同期クライアント・スタブとの照合、模擬測定、状態確認、画像2枚と記録の取得・再取得、単独 FTP 操作の模擬転送、機器切断と再接続、チャネル終了を確認。別 PC 間、実機、GUI は未検証。

公開 API または登録の変更時は、ルートで `PYTHONPATH=src python -m wi5000.server_grpc.make_pyi`
を実行する。各クライアントのソースと WI5000Ctrl から sync_client.pyi、async_client.pyi を、
登録名と別名から __init__.pyi を生成する。導入環境の共通 Factory の型更新は別途
`python -m wi5000.install-pyi` で行う。

ローカルと gRPC の meas.py は worker.meas(save_dir) を1回だけ呼び、メイン側で
worker.is_busy() を照会する。future.result() で結果取得後に get_last_measurement() を描画する。
gRPC の利用例は通信チャネルを明示的に閉じない。[再表示](example/plot_measurement.py) は起動済みサーバーの直前の結果だけを取得する。両側の is_busy.py と get_measurement_results.py はそれぞれ同じ操作とログ項目を使う。Python 3.12.11 のモックで両側の3例と gRPC 再表示の呼び出し順、ログ内容、描画への行列の受け渡しを確認。実機と GUI は未確認。

## ローカルサンプルの入口

[実行方法と WI 側の設定](example/local/example_README.md)。WI5000Ctrl の format_file に受信書式の JSON を渡す。保存結果の output_config はその測定に適用した定義。

- [同期版](src/wi5000/wi5000_ctrl.py) と [スレッド版](src/wi5000/wi5000_thread_ctrl.py)
  の直接実行例は、それぞれ現行条件で1回測定する。スレッド版は結果待ちも照会する。
  設定は example/config_wi5000.yml、保存先は example/local/results/。描画は行わない。
  同一回のために複数の例を実行しない。追加した直接実行例の実機動作は未確認。
- [meas.py](example/local/meas.py) は meas() で TG を1回発行。同ファイルの check_settings(wi, logger) は照会のみ。現行条件を維持し、FTP で届く画像と、無手順通信で届く測定テキストを Mac の `example/local/results/<実行日時>/` に保存する。[format.json](example/local/format.json) で有効な出力を待ち、指定した一方だけを採用する。WI の出力設定を自動取得する機能はない。
- [get_mode.py](example/local/get_mode.py) は自動接続して RM でモードを読み、終了時に切断する。
- [is_busy.py](example/local/is_busy.py) は単独起動時 False。同じサーバーの測定は example/is_busy.py で照会する。
- [get_measurement_results.py](example/local/get_measurement_results.py) は最新回の保存結果を表示する。再接続も再測定もしない。

- [WI5000Ctrl](src/wi5000/wi5000_ctrl.py) が [WI5000Driver](src/wi5000/wi5000_driver.py)、[WI5000FTPClient](src/wi5000/wi5000_ftp_client.py)、[WI5000FTPServer](src/wi5000/wi5000_ftp_server.py) を保持して委譲する。本体のエラー応答は [WI5000Error](src/wi5000/wi5000_error.py)。

ローカルと gRPC の両方の `meas.py` は、測定直後に同じフォルダーの `plot_measurement.py` の関数で描画します。 `wi.get_last_measurement()` で直前の測定番号、合否、測定値と `images` を取得します。`images` は画像種別・撮像回をキーとする NumPy 配列の辞書です。測定時に BMP を読み込み、表示時はメモリの行列を使います。未測定、測定中、受信失敗後、再起動後は取得できません。画像取得には NumPy と Pillow（`.[images]`）、描画には Matplotlib が必要です。 gRPC では同じ回の画像名・形状・型・画素を分割転送する。ファイル保存は従来の meas(save_dir) と get_measurement_results(save_dir) の経路。

## 操作ログ

example/run_server.py は画面と server.log に出力する。XLogger の rotate で深夜切替、バックアップ30件。運転中のサーバーへの反映は再起動時。起動時の設定と待受先、初回と変化時の状態信号、測定番号・合否・所要時間、転送件数・容量、失敗・中断、停止を記録する。フレームの定型 RPC 引数は出さず警告以上を残す。測定別の run.log は別ファイル。

`SERVER_LOG_DIR` に既存のディレクトリを指定します。相対パスは YAML 基準です。省略、`null`、指定先が存在しない場合は、起動時のカレントディレクトリに `server.log` を作成します。

Python 3.12.11 の一時ディレクトリで起動例を実行し、ループバックと模擬機器で上記のファイル出力を検証。未測定エラー、同一状態の重複抑制、画像と記録の送出、画像ストリームの中断、停止、試験用パスワードの非出力、強制ローテーションを確認。実機未使用。

各サンプルは xlogger-py 0.3.0 の XLogger を起動時に1個、INFO で生成し、画面と各スクリプトに対応する example/local/*.log または example/*.log に追記する。Python 3.12.11 で import を確認。今回のシェルの Python 3.15 には未導入。WI5000Ctrl の logger を Driver、FTPClient、FTPServer、Format に渡す。COBOTTA の例に合わせ各メソッドで self._logger を直接呼び、クラス名・メソッド名と主要な処理結果、通信エラーを記録する。状態照会の詳細は起動側で log_level="debug" を指定する。利用 PC の example/plot_measurement.py は画面出力。get_measurement_results.py での保存結果の読込は wi.get_measurement_results(save_dir) を使う。partial による差し替えを廃止し、インスタンスメソッドに統一した。既存の測定別 run.log は維持する。

XLogger の実ファイル出力を一時ディレクトリで検証。ローカルの模擬通信5件でトリガー、画像保存、結果照合、失敗時の記録を確認した。FTP クライアントの認証エラー、状態照会、保存結果の再読込は模擬応答で検証。実機接続なし。

## 結果の受信

v0.2.1 の変更。利用者提示の測定68・69は Ethernet で12列、FTP で画像2枚。
[format.json](example/local/format.json) は本体のシステム変数7項目を出力順に記述する。
先頭3項目は「累積測定回数」「累積OK回数」「累積NG回数」。本体の管理値として
hardware に整数で格納し、ツール測定値の measurements には入れない。
6～11列は画像名の日時と一致し、末尾の00は条件0と一致するため実行条件No.として扱う。
総合判定の出力は未確認。画像名の NG を使用する。保存済み原文を新しい定義で解析し、
両方の累積番号、日時、実行条件を照合した。保存済み JSON は変更せず再測定もしていない。
新しい測定では result["fields"] に設定名ごとの文字列を保存する。
[項目とキーの対応](example/local/format.md) を参照。変更後の実機受信と FTP テキストは未確認。

12 月 16 日の修正前のローカル測定で、SD1 No.440、条件 0 の測定番号 58・59 は
いずれも TG 受付後に HEIGHT と CONTRAST（NG）を保存した。
`example/local/meas.log` と各回の `run.log` では、Ethernet 測定行の受信が
60 秒でタイムアウトし、結果は未確定。本体の出力項目と行終端は未確認。

`meas()` は `image_names` の全画像から測定番号を確定し、有効な各経路の
測定行を TG 受付後の共通期限内に確認する。先着した TCP 行は WI5000Driver が、
FTP 結果ファイルの保存通知は WI5000FTPServer が扱う。EtherNet/IP の状態信号は
WI5000Driver が別途読み取る。両経路とも [WI5000Format](src/wi5000/wi5000_format.py)
で列を解釈し、測定回数の列があれば画像と照合する。列未設定なら番号の照合はできない。
`result_source` で選んだ経路の値を保存し、保存済み結果は再解釈しない。

12 月 14 日の `example/local/meas.log` では SD1 No.440、条件 0 の測定番号 3～7 が
Ethernet 有効で保存まで完了した。12 月 16 日の受信順変更後も測定番号 60 で
画像 2 枚の確認後に Ethernet 測定行待ちとなった。受信順の変更だけでは解消していない。
この回のログには受信バイト数がない。以後のタイムアウトでは `incomplete bytes` が
未終端のバイト数、`other lines` が番号不一致の行数を示す。両方が 0 なら測定行の
データは確認できていない。追加した診断の実機確認は未実施。

ローカルの模擬通信で2経路の切替、分割受信、次のコマンド、タイムアウト時の切断を確認。実機の結果出力書式、ファイル命名、ヘッダー、追記の有無は未確認。現状は1測定1行の区切り付きテキスト、FTP は単独のファイル転送を想定する。

## 日英ドキュメント

[README 日本語](README.ja.md)・[英語](README.md)、[変更履歴 日本語](CHANGELOG.ja.md)・[英語](CHANGELOG.md) を用意。対象版は v0.2.3。配布設定はルートの pyproject.toml（wi5000 0.2.3、Python 3.9 以上）。
config と status は既存の指定との互換性のために残す。images は NumPy・Pillow、
grpc はさらに grpc-frame と device-proxy-factory 0.0.2 以上、examples はさらに Matplotlib を導入する。
[日本語ガイド](docs/ja/index.md) と [英語ガイド](docs/en/index.md) には接続、測定条件と合否、受信書式、WI5000Ctrl の公開操作41件を収録した。

el-dev01.local の Python 3.12.11、Sphinx 9.1.0、MyST-Parser 5.0.0、sphinx-rtd-theme 3.1.0 でリポジトリ直下から `bash docs/build.sh` を実行する。出力は `docs/_build/html/`。ルートは英語、en と ja を個別生成する。v0.2.0 の確認では一時出力先で3ビルドとも警告なし。
生成した15ページの内部リンクと、日英の変更履歴で既存の v0.1.1 以前の本文が
保持されていることを確認した。実機測定とパッケージ公開は実施していない。
公開先の想定はローカル origin に基づく `https://ohara-lab-su.github.io/wi5000/`。公開設定・デプロイ・外部リンクの到達性は未確認。

## 原資料

Mac の `/Users/nakada/Desktop/キーエンス/` にある以下の PDF を使用する。ページ番号は冊子の表記。

- `AS_112699_WI-5000_UM_96M16364_KJ_JP_2043_2.pdf` 本体。1-4、1-11 は端子と SD、3-4～3-5 は撮像、6-6 は数値出力、6-14 は画像出力、8-2～8-4 はネットワーク、9-2～9-4 はエラー・TG・R0、9-8～9-11 は遅延・メンテナンス・実行条件、9-14 は TE・OE、9-20 は TR、9-72、9-74 は EtherNet/IP。
- `WI-5000_UserManual_KJ_JP_AS_182050.pdf` WI Series Terminal-Software。2-7 は USB 登録、3-2～3-3 は一括接続とリモート操作。
- `AS_111206_WI-5000_UM_259019_KJ_JP_2043_2.pdf`、`AS_111216_WI-5000_RM_259021_KJ_JP_2043_2.pdf` は WI-H1 関連資料。Windows 専用ソフトの機能を TCP 8500 のコマンドと混同しない。

## インストール済みの配布版を確認する

<!-- modified by K.NAKADA (kengo.nakada@gmail.com,kengo.nakada@mat.shimane-u.ac.jp) -->

`wi5000.__version__` と `wi5000.version` の `version()` は、
導入済みの `wi5000` の配布メタデータから版を返す。版番号は
`pyproject.toml` の `[project].version` で管理する。配布メタデータが
見つからないソースツリーでは `None` を返す。
