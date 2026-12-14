# WI-5000 単発測定

プロジェクト直下から使う。実機を撮像させるのは開始スクリプトだけ。
状態確認は必要なときに別の端末から実行できる。引数や対話入力は不要。

| 操作 | コマンド |
|---|---|
| 1回測定を開始し自動出力を保存 | `PYTHONPATH=src python3 example/meas.py` |
| 撮像中または処理中かを1回照会 | `PYTHONPATH=src python3 example/is_busy.py` |
| 直近の測定結果と画像を表示 | `PYTHONPATH=src python3 example/get_measurement_results.py` |

## 開始

`wi.meas(save_dir)` が接続、撮像、画像取得、照合、保存、切断まで行う。
保存先は親フォルダーを渡す。既に接続済みの場合、正常終了時はその接続を維持する。受信異常時は接続を閉じる。
`wi.start_measurement()` は接続済みの機器にトリガーだけを送る用途なので、続けて呼ぶと別の測定になる。

通常撮像・外部 Ethernet トリガーで使用する。内部トリガーでは運転移行だけで撮像が始まる。
設定画面を閉じ、別のトリガーや未転送画像がない状態で使う。
隔離 LAN 専用。WI は 192.168.10.20、Mac は 192.168.10.30。
開始時に Mac で FTP 受信を開始し、必要なら運転に移行する。実行条件と撮像遅延は既定で変更しない。
変更する場合は meas の condition（登録番号 0～99）、delay_ms（0～999 ms）に指定する。自動復元しない。

測定開始後は、同じ測定の高さ・コントラスト BMP と有効な結果出力を待つ。TG 受付後の待ち時間は既定60秒。再実行すると新たに測定する。
画像の［出力処理優先］は画像用メモリー満杯時に画像出力を優先する設定で、測定テキストの到着や処理終了を保証しない。

## 主要な操作例

[meas.py](meas.py) の `check_settings(wi)` は照会だけを行う。測定せずに確認する場合は example ディレクトリから次の例を使う。インポート時に TG は送られない。

```python
from meas import check_settings
from wi5000 import WI5000Ctrl

wi = WI5000Ctrl(wi_ip="192.168.10.20", receiver_ip="192.168.10.30")
check_settings(wi)
```

`wi.echo()` は無手順コマンド EC で送った文字列と返信を比較する。既定の WI5000 は送信側が決めた試験文字列であり、機種識別や READY の確認には使えない。時計は TR で別に読み取る。

`wi.set_mode(wi.RUN_MODE)` と `wi.set_mode("RUN_MODE")` は運転モード、`wi.set_mode(wi.SETUP_MODE)` と `wi.set_mode("SETUP_MODE")` は設定モードに切り替える。指定は大文字で完全一致とする。

`wi.get_mode()` は `wi.RUN_MODE`（運転モード）または `wi.SETUP_MODE`（設定モード）を文字列で返す。新規保存する結果の mode も同じ表記。旧版の保存結果は数値や日本語名をそのまま読み込む。

接続を自分で管理する場合の例。コメントの設定変更は必要な行だけ有効にする。

```python
wi.connect()
try:
    print(wi.get_mode())
    # wi.set_mode(wi.RUN_MODE)  # 外部トリガー設定を確認してから運転へ移行
    if wi.get_mode() == wi.RUN_MODE:
        print(wi.get_program())
        print(wi.get_execution_condition())
        # wi.set_execution_condition(1)  # 登録済みの番号を選択
        # wi.set_trigger_delay(10)  # 通常撮像の遅延を ms で設定
        print(wi.configure_measurement())
    # wi.set_mode(wi.SETUP_MODE)  # 測定と出力の完了後に設定へ移行
finally:
    wi.close()
```

`wi.start_measurement()` は接続中に TG の受付までを行う。WI の自動出力は継続するため、必要な受信準備は呼び出し前に済ませる。`wi.meas()` が内部で呼ぶので、同じ測定に両方を使わない。

## 測定情報の設定

[format.json](format.json) は `WI5000Ctrl(format_file=...)` にパスを渡し、`meas()` のたびに読み込む。WI の設定は変更しない。
WI の［Ethernet（無手順）］と［FTP］それぞれの出力の有無を enabled、出力順を fields に合わせる。
FTP の enabled は結果ファイルだけを指す。画像は独立して受信する。

- 既定は Ethernet の結果1行と FTP 画像2枚。無手順の結果出力が無い実機では、ethernet.enabled を false にする。両方 false なら画像のみ。
- 両方 true なら両方を受け取る。result_source は ethernet または ftp。wi.set_result_source("ftp") などで採用元を上書きできる。採用元の自動切替や二経路の値の合成はしない。
- Ethernet は1トリガー1行。コマンドと結果の終端を同じ CR にする。両方 CR+LF の場合は WI5000Ctrl の delimiter に b"\r\n" を指定する。FTP を採用しても有効な無手順結果は行末まで読む。
- FTP は STOR で完了したファイルを対象とし、最大16 MiB。filename は BMP 以外の対象ファイル名のパターン、encoding は文字コード、header が true なら先頭1行を飛ばす。実機の形式は未確定。追記 APPE や同名上書きには非対応。
- fields が空なら列名を推定せず result_lines に原文を返す。列を指定する場合は separator で区切った1行に対し、実際に設定した項目だけを順に記す。列数不一致はエラー。日時などの文字列は先頭のゼロを保持する。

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

`wi.is_busy()` は撮像中または処理中なら True、それ以外なら False を返す。通信失敗時は例外になる。信号の内訳は `wi.get_measurement_status()` で取得できる。pycomm3 と本体の EtherNet/IP 有効化が必要。Assembly 100 属性3の割付は実機で未確認。
EXPOSURE_BUSY は撮像中、BUSY は測定またはコマンド処理中。RUN は運転モード、READY は入力受付可。
瞬時値なので短い撮像を見逃す場合がある。通信不能時や信号がオフの場合に測定完了とは判断しない。

## 結果取得

Mac 上の results/実行日時/ に run.log、BMP 2枚、measurement.json を保存する。
`wi.get_measurement_results(save_dir)` は最新の測定辞書を返す。`wi.get_images(result=result)` はその回の高さ・コントラスト画像のパスを返す。実機との通信は行わない。表示には example/plot.py の show_images を使い、Matplotlib で preview.png を新規保存する。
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
