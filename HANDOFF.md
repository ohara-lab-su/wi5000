# WI-5000 開発引継書

更新日 2026-12-14（JST）｜作業場所 `/Users/nakada/zaiene_dev/wi5000`

## 現在の到達点

3本のサンプルの呼び出しをモックで確認。meas() はローカルの模擬通信で検証。設定モードからの R0 と TG 各1回を模擬通信5件で確認。is_busy() は模擬信号16通りで確認。Python 3.12.11 の is_busy.py は pycomm3 未導入で接続前に停止。現行版の実機動作は未確認。数値出力項目の選定は保留中。

## 検査合否と測定条件

- `meas()` と `get_measurement_results()` の戻り値の `result["result"]` は画像ペアの総合判定（OK=True、NG=False）。旧記録の verdict を読込時に変換する。採用したテキストの judgments.overall（0=OK、1=NG）が画像と異なる場合は例外。未取得を NG にしない。
- [設定と戻り値一覧](example/example_README.md) を参照。program、condition、delay_ms、limits は meas 引数、set_meas_defaults の既定値、本体現行値の順。検査設定の切替は未保存の変更を破棄する。ツールの公差は数値の下限・上限を DR で読み、変更時だけ DW 後に再照合する。途中失敗時の復元はない。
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
| `start_measurement(cip=None)` | 必要時に運転へ移行し TG を1回送る。接続済み cip を渡す場合のみ発行前に状態確認 | 受付後の連続監視はない |
| `is_busy()` | EXPOSURE_BUSY または BUSY がオンなら True | 端子台のコマンド処理を含む。測定完了の判定には使えない |
| `get_measurement_status(cip=None)` | 省略時は自動で接続・切断し、EtherNet/IP の入力 Assembly 100、属性 3 を1回読む | 実機の設定と割付は未確認 |
| `get_measurement_record()` | Ethernet 無手順の「10桁の測定番号,測定値,…」を1行受信し、番号と全文を返す | 本体状態を監視しない。 |
| `get_measurement_results(save_dir)` | 最新の日時フォルダーから測定結果を読む | 未保存なら以前の回を返さず FileNotFoundError |
| `get_images(result=...)` | 保存済み結果から高さ・コントラスト画像のパスを返す | 通信もトリガーも行わない |
| `get_images()` | 自動命名の日時・測定番号・総合判定が一致する BMP 2枚を高さ、コントラスト順で返す | 測定番号省略時は最初に揃った組。他の入力や滞留分とは区別できない |
| `set_trigger_enabled(False)` | TE,0 で以降の全トリガー入力を禁止 | 受付済みの測定は継続する。進行中の測定を取り消す API は未実装 |
| `set_all_measurement_outputs_enabled(enabled)` | ドライバーの `set_output_enabled` に委譲し、OE で画像・測定結果・端子出力を同時に切り替える | 禁止時は出力バッファーも消去。画像だけの切替は不可。実機未検証 |

### 状態監視の再開手順

1. [状態読取り実装](src/wi5000/wi5000_driver.py) と本体マニュアル 9-72、9-74、実機の［データ構成］を照合する。現行コードは先頭を0バイト目として、1バイト目の bit 0 を READY、3バイト目の bit 0～2 を順に RUN、BUSY、EXPOSURE_BUSY と解釈する。これは現行コードの想定。実機でこの割付が有効かは未確認。
2. Ethernet 無手順と EtherNet/IP は別接続。Python 3.12.11 で Matplotlib は利用可能、`pycomm3` は未導入。EtherNet/IP の有効化状況、PLC リンクとの排他、設定反映時の再起動を確認する。状態取得の単体例は [is_busy.py](example/is_busy.py)。この例は TG を送らない。
3. 状態監視を実装する際は、撮像中の短い信号を取り逃がす場合、コマンド処理でも BUSY が立つ場合、測定開始前から BUSY がオフの場合を区別する。完了の根拠がない場合や通信断を成功として返さない。タイムアウトと再送禁止を維持する。
4. meas() の cip 指定時は画像取得後に処理状態を再照会する。TG 直後からの連続監視や画像に依存しない終了判定は未実装。次回は本体の信号割付とmeas() を実機で確認する。

## 実機構成

| 用途 | 送信元 → 接続先 | 備考 |
|---|---|---|
| 制御・数値結果 | Mac `192.168.10.30` → WI `192.168.10.20:8500` | TCP、終端 CR。数値結果は同じ接続に本体が出力する |
| 画像直接転送 | WI `192.168.10.20` → Mac `192.168.10.30:2121` | パッシブ FTP。ユーザー `wi`、パスワード空欄。受信設定は [meas.py](example/meas.py) |
| 本体の既存ファイル取得 | Mac → WI `192.168.10.20:21` | 別経路。匿名読取り。装着有無は未確定 |
| 本体画面の操作 | Windows → WI の PC 用 USB 端子 | WI-H1 の WI Series Terminal-Software からリモートデスクトップで操作 |

本体の FTP 設定画面上段が Mac への送信先、下段が WI 自身の待ち受け。SD1 は本体動作用、SD2 はオプション。直接転送に SD2、外付け HDD、Mac の常設 FTP サービスは不要。内蔵 SSD を保存先とする仕様は確認されていない。

新しい measurement.json の mode は RUN_MODE。既存の数値や日本語名は読み込み時に変換しない。

測定番号（measurement_number）は WI の［測定回数］に対応する累積番号。リセットで再使用される。測定の繰り返し数は指定しない。

## サンプルの入口

[実行方法と WI 側の設定](example/example_README.md)。WI5000Ctrl の format_file に受信書式の JSON を渡す。保存結果の output_config はその測定に適用した定義。

- [meas.py](example/meas.py) のみが meas() で TG を1回発行。同ファイルの check_settings(wi) は照会のみ。現行条件を維持し、FTP で届く画像と、無手順通信で届く測定テキストを Mac の `example/results/<実行日時>/` に保存する。[format.json](example/format.json) で有効な出力を待ち、指定した一方だけを採用する。WI の出力設定を自動取得する機能はない。
- [is_busy.py](example/is_busy.py) は別プロセスで本体信号を1回照会する。
- [get_measurement_results.py](example/get_measurement_results.py) は最新回の保存結果を表示する。再接続も再測定もしない。

- [WI5000Ctrl](src/wi5000/wi5000_ctrl.py) が [WI5000Driver](src/wi5000/wi5000_driver.py)、[WI5000FTPClient](src/wi5000/wi5000_ftp_client.py)、[WI5000FTPServer](src/wi5000/wi5000_ftp_server.py) を保持して委譲する。本体のエラー応答は [WI5000Error](src/wi5000/wi5000_error.py)。

[plot.py](example/plot.py) は結果表示用の補助モジュール。単独実行でも最新の保存記録を開く。Python 3.12.11 と Matplotlib の Agg で、既存の高さ・コントラスト BMP、測定番号、合否を含む preview.png の生成を確認。GUI ウィンドウは未確認。

## 操作ログ

3本のサンプルは xlogger-py 0.3.0 の XLogger を起動時に1個、INFO で生成し、画面と各スクリプトに対応する example/*.log に追記する。Python 3.12.11 で import を確認。今回のシェルの Python 3.15 には未導入。WI5000Ctrl の logger を Driver、FTPClient、FTPServer、Format に渡す。COBOTTA の例に合わせ各メソッドで self._logger を直接呼び、クラス名・メソッド名と主要な処理結果、通信エラーを記録する。状態照会の詳細は起動側で log_level="debug" を指定する。plot.py の単独実行は画面出力。保存結果の読込は wi.get_measurement_results(save_dir) を使う。partial による差し替えを廃止し、インスタンスメソッドに統一した。既存の測定別 run.log は維持する。

XLogger の実ファイル出力を一時ディレクトリで検証。ローカルの模擬通信5件でトリガー、画像保存、結果照合、失敗時の記録を確認した。FTP クライアントの認証エラー、状態照会、保存結果の再読込は模擬応答で検証。実機接続なし。

## 結果の受信

[format.json の記述手順](example/format.md) は FTP と Ethernet の出力一覧を別々に転記する例を掲載。掲載した列、数値、ファイル名は説明用で、実機の確定設定ではない。

WI5000Driver は TCP のコマンド応答と可変長の測定行を終端で区切り、測定行を画像の番号と照合する。EtherNet/IP の状態信号もこのクラスが読み取る。WI5000FTPServer は STOR 完了後に対象ファイルを選び、採用する場合は内容を読み取って照合する。両者は列順、型変換、番号照合に [WI5000Format](src/wi5000/wi5000_format.py) を使う。列未設定なら原文のみを保持する。WI5000Ctrl は設定に従って各受信処理を呼び、採用元の値を保存する。保存済み結果は再解釈しない。
ローカルの模擬通信で2経路の切替、分割受信、次のコマンド、タイムアウト時の切断を確認。実機の結果出力書式、ファイル命名、ヘッダー、追記の有無は未確認。現状は1測定1行の区切り付きテキスト、FTP は単独のファイル転送を想定する。

## 日英ドキュメント

[README 日本語](README.ja.md)・[英語](README.md)、[変更履歴 日本語](CHANGELOG.ja.md)・[英語](CHANGELOG.md) を用意。対象版は v0.0.0。配布設定はルートの pyproject.toml（wi5000 0.0.0、Python 3.9 以上）。基本機能の外部依存なし。status は pycomm3、examples は pycomm3・xlogger-py・matplotlib を含む。[日本語ガイド](docs/ja/index.md) と [英語ガイド](docs/en/index.md) には接続、測定条件と合否、受信書式、WI5000Ctrl の公開操作40件を収録した。

el-dev01.local の Python 3.12.11、Sphinx 9.1.0、MyST-Parser 5.0.0、sphinx-rtd-theme 3.1.0 でリポジトリ直下から `bash docs/build.sh` を実行する。出力は `docs/_build/html/`。ルートは英語、en と ja を個別生成する。3ビルドとも警告なし。ローカルの言語切替、内部リンク、メソッド一覧、例の構文と列変換を検証した。公開先の想定はローカル origin に基づく `https://kengo-nakada.github.io/wi5000/`。公開設定・デプロイ・外部リンクの到達性は未確認。

## 原資料

Mac の `/Users/nakada/Desktop/キーエンス/` にある以下の PDF を使用する。ページ番号は冊子の表記。

- `AS_112699_WI-5000_UM_96M16364_KJ_JP_2043_2.pdf` 本体。1-4、1-11 は端子と SD、3-4～3-5 は撮像、6-6 は数値出力、6-14 は画像出力、8-2～8-4 はネットワーク、9-2～9-4 はエラー・TG・R0、9-8～9-11 は遅延・メンテナンス・実行条件、9-14 は TE・OE、9-20 は TR、9-72、9-74 は EtherNet/IP。
- `WI-5000_UserManual_KJ_JP_AS_182050.pdf` WI Series Terminal-Software。2-7 は USB 登録、3-2～3-3 は一括接続とリモート操作。
- `AS_111206_WI-5000_UM_259019_KJ_JP_2043_2.pdf`、`AS_111216_WI-5000_RM_259021_KJ_JP_2043_2.pdf` は WI-H1 関連資料。Windows 専用ソフトの機能を TCP 8500 のコマンドと混同しない。
