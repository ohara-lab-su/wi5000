# WI-5000 単発測定

[実行環境と接続設定](../../docs/ja/setup.md) を確認し、プロジェクト直下から実行する。
引数や対話入力は不要。**1回測定する場合、以下の測定例のうち1つだけを実行する。**
各例は `example/config_wi5000.yml` を読み、現行条件で実機に TG を1回送る。
クラスファイルの直接実行では合否、測定値、受信原文と画像パスを表示し、
`example/local/results/<実行日時>/` に保存する。描画には `meas.py` を使う。

| 操作 | コマンド |
|---|---|
| 運転／設定モードを照会 | `python3 example/local/get_mode.py` |
| 同期版で1回測定 | `python3 src/wi5000/wi5000_ctrl.py` |
| スレッド版で1回測定し、結果待ちを照会 | `python3 src/wi5000/wi5000_thread_ctrl.py` |
| 1回測定して画像を描画 | `python3 example/local/meas.py` |
| 同じインスタンスの結果待ちを照会 | `python3 example/local/is_busy.py` |
| 直近の測定結果と画像パスを確認 | `python3 example/local/get_measurement_results.py` |

## 操作ログ

各スクリプトは `xlogger-py` の `XLogger` を使う。確認環境は Python 3.12.11、xlogger-py 0.3.0。上の python3 はこのパッケージが入った環境で実行する。各スクリプトは画面と、`example/local/` のログファイルに出力する。

| スクリプト | 追記するファイル |
|---|---|
| get_mode.py | `example/local/get_mode.log` |
| wi5000_ctrl.py | `example/local/wi5000_ctrl.log` |
| wi5000_thread_ctrl.py | `example/local/wi5000_thread_ctrl.log` |
| meas.py | `example/local/meas.log` |
| is_busy.py | `example/local/is_busy.log` |
| get_measurement_results.py | `example/local/get_measurement_results.log` |

日付・時刻、スクリプト名、プロセス ID、レベル、クラス名とメソッド名で追跡できる。各クラスのメソッド内で同じ XLogger に直接記録する。通常の操作は INFO、状態照会・送受信した命令名は DEBUG、通信異常は WARNING または ERROR。既定は INFO。状態照会の内部処理も追う場合は起動時の XLogger で `log_level="debug"` にする。列未指定時と解析失敗時は原文も表示する。測定別の `results/<実行日時>/run.log` は独立した記録で、meas.log の保存先表示から対応を確認できる。

自分のスクリプトでも、同じロガーを初期化時に渡す。

```python
from x_logger import XLogger
from wi5000 import WI5000Ctrl

logger = XLogger(logger_name="wi5000", log_mode="file", log_name="wi5000.log", log_level="info")
wi = WI5000Ctrl(logger=logger)
```

## 開始

`wi.get_mode()` や `wi.meas(save_dir)` は必要なときに自動接続する。
一連の操作で同じ接続を使い、最後に `finally` で `wi.close()` を呼ぶ。
`wi.meas(save_dir)` は指定した親フォルダーに検査ごとの結果を保存する。
`wi.start_measurement()` はトリガー受付までを担当し、続けて呼ぶと別の測定になる。

通常撮像・外部 Ethernet トリガーで使用する。内部トリガーでは運転移行だけで撮像が始まる。
設定画面を閉じ、別のトリガーや未転送画像がない状態で使う。
各スクリプトは [config_wi5000.yml](../config_wi5000.yml) を起動時に読み込む。保存記録の読込では WI に接続しない。隔離 LAN 専用。WI は 192.168.10.20、Mac は 192.168.10.30。
開始時に Mac で FTP 受信を開始し、必要なら運転に移行する。実行条件と撮像遅延は既定で変更しない。
測定条件の指定方法と本体への影響は以下を参照。

測定開始後は、同じ測定の `image_names` に指定した全 BMP と有効な結果出力を待つ。TG 受付後の待ち時間は既定60秒。再実行すると新たに測定する。
画像の［出力処理優先］は画像用メモリー満杯時に画像出力を優先する設定で、測定テキストの到着や処理終了を保証しない。

## 検査の合否と戻り値

```python
try:
    result = wi.meas(save_dir)
finally:
    wi.close()
if result["result"]:
    logger.info("Inspection passed")
else:
    logger.info("Inspection failed")
```

WI 本体が［表示 / 出力設定］→［判定設定］→［総合判定］で選んだツールをもとに判定する（6-3）。自動命名の画像の日時・番号・総合判定が一致した組を使う（6-14）。テキストにも総合判定を出力するなら列を `judgments.overall` とする。採用経路でこの列を読むと画像と照合する。判定の不一致や受信失敗は例外になり、合否を返さない。

| キー | 中身 |
|---|---|
| `result` | 検査の総合判定。OK は True、NG は False。旧記録の verdict は読込時に変換 |
| `fields` | [出力順に指定した名前](format.md)と文字列の辞書。例は `result["fields"]["累積測定回数"]` |
| `measurements` | ツールの測定値。列名と単位は WI の設定に合わせる |
| `judgments` | 選択したテキストの判定値。0 が OK、1 が NG（6-6、6-13） |
| `hardware`、`metadata` | 本体の累積値と測定ごとの付帯情報。未設定の列は含まない |
| `card`、`program`、`condition` | 照会した SD 番号、検査設定番号、実行条件番号 |
| `requested_delay_ms`、`limits` | 指定した遅延と照合済みの公差。未指定は None と空リスト。本体の全設定一覧ではない |
| `measurement_number`、`image_timestamp` | 画像名の累積番号と日時 |
| `image_paths` | 画像名と保存先の辞書。通常撮像の height_path、contrast_path も対応する画像があれば維持 |
| `completion`、`status_after` | 画像群取得の確認。cip 指定時のみ本体の非稼働も確認し状態を記録 |
| `parse_error` | 採用した測定行を解析できなかった場合だけ記録する理由。合否は画像名から取得 |
| `result_source`、`result_lines`、`other_lines`、`ftp_file` | 採用経路、採用原文、その他の TCP 行、FTP 結果ファイル名（受信時のみ） |
| `output_config` | 今回適用した受信書式 |
| `wi_ip`、`receiver_ip`、`mode`、`maintenance_before` | 接続先・受信側、モード、測定前のメンテナンス状態 |
| `controller_time_before`、`local_start`、`image_elapsed_s` | 測定前の本体時計、Mac の開始日時、開始から画像取得までの経過秒数 |

## 測定前に決める条件

本体マニュアル 96M16364 のページを示す。実機のヘッド型式、設置距離、登録ツール、公差は未確認。

| 条件 | 設定または確認方法 | 参照 |
|---|---|---|
| ヘッドと対象物の距離 | 基準距離 18 mm。標準は ±0.7 mm、高速は ±0.35 mm の Z 範囲に対象面を配置する。設置距離を自動測定する機能は本サンプルにない | 10-2、10-5 |
| XY 視野 | WI-001 は 1×1 mm、WI-004 は 4×4 mm、WI-010 は 10×10 mm。［撮像設定］でヘッド型式と周期を確認 | 3-2、10-2 |
| 距離の確認に使う値 | 高さ測定の Z は基準距離を原点とする高さ、H は指定した基準面の法線方向の高さ。対象面の領域を指定して平均 Z（8067）、最小 Z（8062）、最大 Z（8055）、有効画素数（8089）を確認する。画像輝度から実距離は求めない | 4-3、4-6、4-72 |
| スキャン・撮像 | 通常撮像・外部 Ethernet トリガーで TG 1回。同じ測定に2～8回の撮像を使う設定は本体側で、本サンプルの対象外。内部の Z 走査回数を指定する無手順命令は一覧にない。撮像タイミングは速度優先／精度優先 | 3-4、3-5、9-3 |
| 検出範囲と測定領域 | ［撮像設定］→［検出設定］で光量しきい値、検出面、検出しきい値、XY・Z マスクを指定。各ツールで基準面と測定領域、検出条件を設定 | 3-3、4-6 |
| 合否 | 各ツールで測定項目、単位、下限・上限を決め、総合判定の対象を選ぶ。実行条件番号は実行するツールを切り替える | 4-6、6-3、6-18 |

距離、視野、測定領域や撮像回数を直接書き換える引数はない。本体で用途ごとに検査設定を登録し、切り替え先でも通常撮像・外部トリガーと出力書式を確認する。

### Python から指定する条件

以下は書式例。数値は実機の推奨値ではない。

```python
wi.set_meas_defaults(program=(1, 2), condition=1, delay_ms=10)
try:
    result = wi.meas(save_dir, delay_ms=0, limits=[(1, 8087, -0.01, 0.01)])
finally:
    wi.close()
```

- 各項目は `meas()` の明示値、同じインスタンスの既定値、本体の現行値の順に使う。例では遅延 0 ms が優先される。次回は既定の 10 ms を使う。`set_meas_defaults()` は既定値一式を置換し、引数なしで全解除する。これ自体は本体に送信しない。
- `program=(SD番号, 検査設定番号)` は SD 1～2、番号 0～999。現在と違う場合だけ PW で切り替える。未保存の変更は破棄され、環境設定が保存される（9-7）。
- `condition` は 0～99（EXW/EXR）、`delay_ms` は 0～999 ms（CTD、読戻し不可）。本体設定の自動復元は行わない（9-8、9-10～9-11）。
- `limits` は (ツール番号, 項目 ID, 下限, 上限) のリスト。例の 8087 は高さ測定の平均 H。単位は本体の設定に従う。別の検査設定を引数で選ぶときは既定の公差を流用せず、明示する。`limits=[]` は公差の書き込みを省く。既に本体にある公差は残る。
- 運転中は `wi.get_judgment_limits(1, 8087)` で下限・上限を照会できる。`wi.set_judgment_limits(1, 8087, -0.01, 0.01)` は即時変更する。DR で両端を数値として読める項目が対象。DW で変更後に DR で照合する。失敗時は測定を開始せず、書込済みの変更は残る（4-72、9-11～9-12）。

## 主要な操作例

[meas.py](meas.py) の `check_settings(wi, logger)` は照会だけを行う。測定せずに確認する場合は example/local ディレクトリから次の例を使う。インポート時に TG は送られない。

```python
from x_logger import XLogger
from meas import check_settings
from wi5000.config import Config
from wi5000 import WI5000Ctrl

logger = XLogger(log_level="info", logger_name="wi5000_settings")
wi = WI5000Ctrl(config=Config("../config_wi5000.yml"), logger=logger)
try:
    check_settings(wi, logger)
finally:
    wi.close()
```

`wi.echo()` は無手順コマンド EC で送った文字列と返信を比較する。既定の WI5000 は送信側が決めた試験文字列であり、機種識別や READY の確認には使えない。時計は TR で別に読み取る。

`wi.set_mode(wi.RUN_MODE)` と `wi.set_mode("RUN_MODE")` は運転モード、`wi.set_mode(wi.SETUP_MODE)` と `wi.set_mode("SETUP_MODE")` は設定モードに切り替える。指定は大文字で完全一致とする。

`wi.get_mode()` は `wi.RUN_MODE`（運転モード）または `wi.SETUP_MODE`（設定モード）を文字列で返す。新規保存する結果の mode も同じ表記。旧版の保存結果は数値や日本語名をそのまま読み込む。

同じ制御接続で複数の操作を行う例。コメントの設定変更は必要な行だけ有効にする。

```python
try:
    logger.info(f"get_mode = {wi.get_mode()}")
    # wi.set_mode(wi.RUN_MODE)  # 外部トリガー設定を確認してから運転へ移行
    if wi.get_mode() == wi.RUN_MODE:
        logger.info(f"get_program = {wi.get_program()}")
        logger.info(f"get_execution_condition = {wi.get_execution_condition()}")
        # wi.set_execution_condition(1)  # 登録済みの番号を選択
        # wi.set_trigger_delay(10)  # 通常撮像の遅延を ms で設定
        logger.info(f"configure_measurement = {wi.configure_measurement()}")
    # wi.set_mode(wi.SETUP_MODE)  # 測定と出力の完了後に設定へ移行
finally:
    wi.close()
```

`wi.start_measurement()` は必要時に接続して TG の受付までを行う。WI の自動出力は継続するため、必要な受信準備は呼び出し前に済ませる。`wi.meas()` が内部で呼ぶので、同じ測定に両方を使わない。

## 測定情報の設定

[format.json の詳しい書き方](format.md) に、WI の FTP と Ethernet の各画面から列を転記する手順、項目対応表、両経路で受信する例を示す。

[format.json](format.json) は `WI5000Ctrl(format_file=...)` にパスを渡し、`meas()` のたびに読み込む。WI の設定は変更しない。
WI の［Ethernet（無手順）］と［FTP］それぞれの出力の有無を enabled、出力順を fields に合わせる。
FTP の enabled は結果ファイルだけを指す。画像は独立して受信する。

- 既定は Ethernet の結果1行と FTP 画像2枚。無手順の結果出力が無い実機では、ethernet.enabled を false にする。両方 false なら画像のみ。
- 両方 true なら両方を受け取る。result_source は ethernet または ftp。wi.set_result_source("ftp") などで採用元を上書きできる。採用元の自動切替や二経路の値の合成はしない。
- Ethernet は1トリガー1行。コマンドと結果の終端を同じ CR にする。両方 CR+LF の場合は WI5000Ctrl の delimiter に b"\r\n" を指定する。FTP を採用しても有効な無手順結果は行末まで読む。
- FTP は STOR で完了したファイルを対象とし、最大16 MiB。filename は BMP 以外の対象ファイル名のパターン、encoding は文字コード、header が true なら先頭1行を飛ばす。実機の形式は未確定。追記 APPE や同名上書きには非対応。
- fields が空なら列名を推定せず result_lines に原文を返す。列を指定する場合は separator で区切った1行に対し、実際に設定した項目だけを順に記す。列数や型が合わない場合は原文と理由を表示し、画像の保存と描画を続ける。日時などの文字列は先頭のゼロを保持する。

次は書式例。実機の列を指定したものではない。

```json
["hardware.total_measurements", "metadata.measurement_time_ms", "measurements.step_um", "judgments.overall"]
```

たとえば上の列順で `0000000126,18.5,2.75,1` を受け取ると、画像の番号が 126 の場合に次の値を得る。

```python
result["hardware"]["total_measurements"]  # 126
result["metadata"]["measurement_time_ms"]  # 18.5
result["measurements"]["step_um"]  # 2.75
result["judgments"]["overall"]  # 1
```

この例では本体の累積値を hardware（整数）、測定時間とトリガー間隔を metadata（measurement_time_ms と trigger_interval_ms は数値、その他は文字列）、測定ツールの値を measurements（数値）、判定を judgments（0 または 1）に分ける。値は result["measurements"]["step_um"] のように読む。単位の換算は行わない。
hardware.total_measurements をどの列に置いても画像ファイル名の10桁と照合する。累積値が無い場合は対象が1行に限られることが前提。対応が曖昧な複数行はエラー。採用した定義も measurement.json の output_config に保存する。

## 状態確認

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

次は通常の `result = wi.meas(save_dir)` を置き換える例です。測定は1回です。
待ち時間が短いと `True` を観測できないため、終了は `future.result()` で確認します。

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

`shutdown()` はワーカーだけを終了します。利用後は直結で `wi.close()`、gRPC で `wi.close_channel()` を呼びます。

本体の信号は `wi.get_measurement_status()` で取得します。
pycomm3 と本体の EtherNet/IP 有効化が必要です。Assembly 100 属性3の割付は実機で未確認です。
EXPOSURE_BUSY は撮像中、BUSY は測定またはコマンド処理中。RUN は運転モード、READY は入力受付可。
瞬時値なので短い撮像を見逃す場合がある。通信不能時や信号がオフの場合に測定完了とは判断しない。

## 結果取得

Mac 上の results/実行日時/ に run.log、設定した全 BMP、measurement.json を保存する。
`wi.get_measurement_results(save_dir)` は最新の測定辞書を返す。`wi.get_images(result=result)` はその回の全画像のパスを返す。実機との通信は行わない。

ローカルと gRPC の両方の `meas.py` は、測定直後に同じフォルダーの `plot_measurement.py` の関数で描画します。 `wi.get_last_measurement()` で直前の測定番号、合否、測定値と `images` を取得します。`images` は画像種別・撮像回をキーとする NumPy 配列の辞書です。測定時に BMP を読み込み、表示時はメモリの行列を使います。未測定、測定中、受信失敗後、再起動後は取得できません。画像取得には NumPy と Pillow、描画には Matplotlib が必要です。

画像の画素値を物理単位の高さとしては扱わない。最新回が未保存なら以前の回を代用しない。

## WI 側の準備

本体画面は、電源を切った状態で RGB モニターと付属の専用 USB マウスを接続してから起動する。
運転中は測定と出力の終了後に［設定モードへ］を選ぶ（1-4、1-8、2-4～2-6）。
Windows で USB 接続を使う場合は WI-H1 の USB ドライバーを導入し、WI Series Terminal-Software の
［設定］→［コントローラー追加］→［USB 指定］→［OK］、［データ取得］→［一括接続］、
［表示］→対象の WI→［リモートデスクトップの表示］と進む（同ソフトのマニュアル 2-3、2-7、3-2～3-3）。

1. ［環境設定］→［外部入出力設定］→［FTP］の上段「本機から外部の FTP サーバーと通信するための設定」を開く（8-3）。下段の WI 自身の FTP サーバー設定は変更不要。
   - ［FTP クライアント設定（本機側）］でサーバー側ポート番号を **2121**、パッシブモードをオンにする。タイムアウトは30秒、接続リトライ回数は1回を推奨。
   - ［FTP サーバー設定（接続先）］のサーバー IP アドレスは **192.168.10.30**、ユーザー名は **wi**、パスワードは空欄。コントローラー IP アドレス表示は 192.168.10.20。FTP 出力ベースパスの指定とコントローラー別フォルダー作成はこの試験ではオフ。共通設定なので既存の FTP 出力先への影響を確認する。
   - ［接続確認］はサーバー待受中だけ使える。［OK］で確定。
2. ［表示 / 出力設定］→［画像出力］（6-14）で［画像出力をおこなう］をオン。画像出力先は FTP、出力先フォルダーは `wi`、画像出力条件は［常に出力する］。［詳細設定］で［フォルダー分割なし］と［自動］を選ぶ。［OK］で確定。画像の種類は自動命名の IMG_HEIGHT と IMG_CONTRAST で識別する。［表示 / 出力設定］の［FTP］（6-13）は結果ファイルを送る場合に出力項目と保存先を設定する。
3. Ethernet の結果を受け取る場合は、［表示 / 出力設定］→［Ethernet（無手順）］→［対象選択］（6-6）で必要な項目を選ぶ。［データ区切り］と出力順を format.json に合わせる。未実行ツールの列が省略されると以降の列位置が変わることに注意する。
4. ［撮像設定］→［トリガー］で［外部トリガー］の Ethernet を有効にし、［応用設定］で［通常］を選ぶ（3-4～3-5）。他のトリガーが入らないようにして運転モードへ移行。
