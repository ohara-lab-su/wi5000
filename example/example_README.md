# WI5000Ctrl による単発測定

プロジェクト直下で実行する。各ファイル内の値を編集し、ジョブごとに実行する。
本体は 192.168.10.20、PC は 192.168.10.30、無手順通信は TCP 8500、終端は CR。

| 目的 | コマンド |
|---|---|
| 実機で条件照会・1回測定・画像保存と表示 | `PYTHONPATH=src python3 example/hardware_once.py` |
| 接続確認 | `PYTHONPATH=src python3 example/driver/check_connection.py` |
| 運転中の条件確認・変更 | `PYTHONPATH=src python3 example/measurement_settings.py` |
| 条件設定、単発測定、結果待ち、取得 | `PYTHONPATH=src python3 example/measure_once.py` |
| 受信済み BMP 2枚の表示 | `python3 example/show_images.py` |

## 実機試験 hardware_once.py

最初に [WI の画面設定と認証情報](ftp/ftp_README.md) を確認する。
通常撮像、外部 Ethernet トリガー、FTP 画像の常時出力・自動命名で使用する。
他のトリガーや未転送の画像がない状態で開始する。数値の出力設定は不要。
設定画面を閉じてから実行する。設定モードなら R0 で運転モードへ移り、
検査設定と実行条件を照会する。ER,R0,03 の場合はトリガー発行前に終了する。
運転移行後は運転モードを維持する。

既定の remote_dir = None では Mac の 192.168.10.30:2121 で受信を開始し、
TG を1回送る。数値出力を待たずに、日時・測定回数・判定が一致する最初の
高さ画像とコントラスト画像を受け取る。待ち時間は2枚合計60秒。自動再送しない。
通信を閉じ、Matplotlib で表示する。再実行は新しい測定になる。

保存先は example/hardware_results/実行日時/。run.log は通信記録、IMG_HEIGHT と
IMG_CONTRAST の BMP は受信した原本、preview.png は左右に並べた表示用画像。
数値の result.txt は生成しない。途中で失敗しても受信済みのファイルは残る。

SD2 に画像を保存してから取得する構成では、remote_dir に FTP で確認した BMP の親フォルダーを指定する。
測定前に一覧取得でき、測定後も同じフォルダーに出力されることが必要。
フォルダー分割なし、自動命名を使う。事前一覧にあるファイルは取得しない。
一覧取得に失敗した場合は TG を送らない。

## 個別サンプル measure_once.py の準備と結果

1. WI-5000 ユーザーズマニュアル 96M16364、3-4～3-5 に従い、通常撮像、外部トリガーの Ethernet を選択する。内部トリガーでは運転移行だけで反復撮像が始まる。他の入力を止め、単独で使用する。
2. 本体の［表示 / 出力設定］→［Ethernet（無手順）］で、測定回数を先頭に、続けて測定値を出力する。カンマ区切り、1測定1行、毎回出力にする（6-6）。初期設定は出力項目なし。前回の実機試験では TG 受付後に結果が届いていない。詳細は [ドライバ試験記録](driver/driver_README.md) を参照。
3. 画像も必要なら本体の FTP 送信先を PC に設定し、高さとコントラストの両方を自動命名で毎回出力する（6-14、8-3）。[FTP の条件](ftp/ftp_README.md) に合わせ、measure_once.py の save_dir に既存フォルダーを指定する。None なら受信サーバーを起動しない。
4. condition は既存の実行条件番号（0～99）、delay_ms は遅延（0～999 ms）。None は変更なし。設定を自動復元しない。単発測定では必要時に運転へ移行し、条件を確認して TG を1回だけ送る。再実行は新しい測定になる。
5. check_status を True にすると、別途 pycomm3 と本体の EtherNet/IP 設定が必要。Assembly 100 の割付（9-72、9-74）を確認する。READY、BUSY、EXPOSURE_BUSY で発行前の状態を確認する。TE,0 は次の入力を禁止し、受付済みの測定は継続する。
6. wait_for_measurement は結果行を受信した時点で測定回数と全文を返す。TG 応答は受付のみ。expected_count を指定すると番号を照合する。省略時は次の行を採用するため、他の測定が混在すると対応を保証できない。30秒で届かなければ再送せず終了する。異なる出力書式では read_result_text または read_result で1行を読む。
7. テキストは端末に表示する。画像は save_dir に保存し、同じ測定回数、日時、判定の BMP 2枚のパスを高さ、コントラストの順で表示する。画像待ちは合計30秒。途中終了でも保存済みのファイルは残る。show_images.py の height_path と contrast_path にそのパスを指定する。表示には Matplotlib を使用する。BMP の画素値を高さの物理量として扱わない。

## 構成と検証

WI5000Ctrl は WI5000Driver に機器操作、WI5000FTPClient に本体からの取得、
WI5000FTPServer に PC での受信を委譲する。本体の ER 応答は WI5000Error で通知する。
本体側の既存ファイルは、無手順通信を開始せずに wi.list_files("/SD2/") と
wi.download_file(remote_path, save_path) でも取得できる。

2026-12-14、Python 3.12.11 で単発測定のソケットを模擬し、運転移行、TG 1回、
応答前後の結果行、実行条件変更と遅延、模擬 CIP の BUSY 時の発行見送り、ER、番号不一致、
書式不正、タイムアウトを確認。合成 BMP を Matplotlib の Agg で描画処理した。
measure_once.py のログは端末出力のみ。改修後の実機測定、実際の CIP 通信、GUI 表示は未確認。
