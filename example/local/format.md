# WI-5000 の出力項目と format.json の合わせ方

**WI の［FTP］で指定した結果ファイルの列は `ftp.fields` に、［Ethernet（無手順）］で指定した受信行の列は `ethernet.fields` に、出力される順番で書く。** [format.json](format.json) は Mac 側で値に名前を付けるための設定ファイル。編集しても WI 本体の設定は変わらない。

たとえば WI が3列を `0000000126,+0.025,0` と出力する場合、1列目が累積測定回数、2列目が平均高さ H、3列目が総合判定だと分かるのは、WI でその順に設定したからである。Python はこの順序を `fields` から読み、`result["measurements"]["mean_h"]` などの名前で値を返す。

WI の自動命名で `_IMG_` と最終の `_OK.bmp` または `_NG.bmp` の間に入る項目を、`format.json` の `image_names` に出力順で設定します。既定は `["HEIGHT", "CONTRAST"]` です。撮像回が付く場合は `["HEIGHT_1", "CONTRAST_1", "HEIGHT_2"]` のように実際の表記に合わせます。日時・測定番号・判定が一致する全指定項目を待ちます。不足はタイムアウトとなり、指定漏れがあると後続の画像を取り逃がす場合があります。設定は本体へ送信されません。複数回撮像用の追加トリガーは送りません。

## 1. 現在の設定で受け取るもの

| WI の［表示 / 出力設定］ | Mac に届くもの | 現在の [format.json](format.json) |
|---|---|---|
| ［画像出力］で出力先を FTP にする | 設定した全 BMP | 画像は `fields` に書かない。`image_names` の全項目を待つ |
| ［FTP］ | 選択した測定値、判定値などを並べた結果ファイル | `ftp.enabled: false`。結果ファイルの到着を待たず、解析もしない |
| ［Ethernet（無手順）］ | 制御用 TCP 接続に出力される測定テキスト | `ethernet.enabled: true`。1行を待つ。`fields: []` なので原文のみを採用 |

これはサンプルの設定である。現在の実機の出力一覧、列順、FTP 結果ファイルの実名や内容は未確認。本体の設定を自動取得する機能はない。両画面ともマニュアル上の初期設定では出力項目が空になっている。

**FTP の結果ファイルを Python の測定値に使う場合は `ftp.enabled` を `true` にし、`result_source` を `"ftp"` にする。** WI が Ethernet にも測定行を出すなら `ethernet.enabled` も `true` にする。画像を FTP に指定しただけでは、どちらの測定テキストも有効にならない。

## 2. WI の画面から転記する手順

1. 対象の検査設定を開く。［表示 / 出力設定］→［FTP］→［対象選択］で、結果ファイルに出す項目を確認する。測定値はツール番号・測定項目・単位、判定値は総合判定か個別判定かを控える。
2. 出力一覧を上からたどり、チェックの入った項目が実際に作る列を順に `ftp.fields` に書く。チェックを外して出力を停止した項目は除く。［保存先フォルダー名］は WI の設定で、`ftp.filename` には Mac に届いたファイル名を選ぶパターンを書く。
3. ［Ethernet（無手順）］でも出力する場合は、同画面の［対象選択］と［データ区切り］を確認し、`ethernet.fields` と `ethernet.separator` に転記する。FTP と同じ項目・同じ順なら同じ配列を両方に書く。FTP の設定は Ethernet にコピーされない。
4. 両画面の［ツール非実行時の結果出力］を確認する。［出力しない］では列が欠けることがある。［「0」を出力する］なら列位置を保てるが、実測値ゼロと非実行の区別がつかない。非実行時のゼロを合格の根拠にしない。
5. [meas.py](meas.py) は `WI5000Ctrl(format_file=Path(__file__).with_name("format.json"), ...)` で設定を指定し、`meas()` のたびに読み込む。保存後は [get_measurement_results.py](get_measurement_results.py) で合否・各項目・原文を確認できる。再読込ではトリガーを発行しない。

### 項目とキーの対応表

`fields` の要素は `分類.キー名` という文字列。分類は次の4種類に限定される。キー名は Mac 側で決める。下表の太字の名前にはプログラム固有の処理がある。同じ配列に同じ名前を2回書けない。複数ツールで同じ項目を測る場合は `measurements.tool01_mean_h`、`measurements.tool02_mean_h` のように分ける。

| WI で選択する項目 | fields に書く例 | Python での型と意味 |
|---|---|---|
| 測定値 → 高さ測定 → 平均高さ H | `measurements.mean_h` | float。指定した基準面からの高さ |
| 測定値 → 高さ測定 → 平均高さ Z | `measurements.mean_z` | float。ヘッド基準距離を原点とする高さ |
| 測定値 → 高さ測定 → 有効画素数 | `measurements.valid_pixels` | float。現行の測定値はすべて数値に変換 |
| 判定値 → 総合判定 | **`judgments.overall`** | int。0 が OK、1 が NG。採用時に画像名と照合 |
| 判定値 → 個別ツールの判定 | `judgments.tool01` | int。0 が OK、1 が NG |
| システム変数 → 測定回数 | **`hardware.total_measurements`** | int。10桁の累積番号を画像名の番号と照合 |
| システム変数 → OK 回数 | `hardware.total_ok` | int。10桁の累積 OK 回数 |
| システム変数 → NG 回数 | `hardware.total_ng` | int。10桁の累積 NG 回数 |
| システム変数 → 測定時間 | **`metadata.measurement_time_ms`** | float。ms |
| システム変数 → トリガー間隔 | **`metadata.trigger_interval_ms`** | float。ms |
| システム変数 → 日時 | `metadata.datetime` | str。YYMMDDHHMMSS の12桁 |
| システム変数 → 実行条件 No. | `metadata.condition` | str。例は `"03"`。本体照会の `result["condition"]` は整数 |
| 文字列 → 任意の固定文字列 | `metadata.label` | str。独立した列にした場合のみ |

測定値の単位は WI 側で確認する。キー名に `_um` を付けても換算されない。上記2つの時間以外の `metadata` は文字列として保持する。数値の符号・ゼロ埋めを含む受信時の表記は `result_lines` で確認できる。

**記号と文字列は列数に注意する。** WI では［記号］から出力記号を選択でき、［文字列］には任意の文字を入力できる。どちらも直後にカンマが自動で付かない。たとえば文字列 `H=` と測定値で `H=+0.025` になった場合は1列で、数値には変換できない。独立した列にするには WI 側で区切りを追加する。区切り用のカンマ自体にキーは付けない。項目名を列の先頭に書いても、自動でキーにはならない。

## 3. FTP と Ethernet の両方を受け、FTP の値を使う例

以下は転記の練習用。実機の確定値ではない。FTP はカンマ区切り、ヘッダーなし、拡張子が小文字の `.csv` と確認できた場合を想定する。Ethernet は同じ測定のうち3項目だけを、FTP とは違う順に出す。

**FTP の結果ファイルの1行**（測定回数、日時、平均高さ H、測定時間、総合判定）

```text
0000000126,261214105921,+0.025,0000018.5,0
```

**Ethernet の測定行**（測定回数、総合判定、平均高さ H）

```text
0000000126,0,+0.025
```

**format.json の全体**

```json
{
  "result_source": "ftp",
  "ethernet": {
    "enabled": true,
    "fields": [
      "hardware.total_measurements",
      "judgments.overall",
      "measurements.mean_h"
    ],
    "separator": ","
  },
  "ftp": {
    "enabled": true,
    "fields": [
      "hardware.total_measurements",
      "metadata.datetime",
      "measurements.mean_h",
      "metadata.measurement_time_ms",
      "judgments.overall"
    ],
    "separator": ",",
    "encoding": "cp932",
    "filename": "*.csv",
    "header": false
  }
}
```

画像名が `261214_105921_0000000126_IMG_HEIGHT_OK.bmp` と `261214_105921_0000000126_IMG_CONTRAST_OK.bmp` なら、取得結果は次のとおり。

```python
result["result"]                           # True
result["result_source"]                    # "ftp"
result["hardware"]["total_measurements"]   # 126
result["metadata"]["datetime"]             # "261214105921"
result["measurements"]["mean_h"]           # 0.025
result["metadata"]["measurement_time_ms"]  # 18.5
result["judgments"]["overall"]             # 0
result["result_lines"]                     # ["0000000126,261214105921,+0.025,0000018.5,0"]
result["other_lines"]                      # ["0000000126,0,+0.025"]
```

`result["result"]` は画像群の総合判定から得る真偽値。OK が `True`、NG が `False`。数値判定の `0` は OK なので `bool(0)` で変換しない。採用した `judgments.overall` と画像名が異なると例外になる。

同じ例で `result_source` を `"ethernet"` に変えると、FTP ファイルは保存されるが、辞書に入るのは Ethernet の3列だけ。FTP にしかない日時と測定時間は補われない。2経路の全測定値が等しいかを比較する処理もない。

## 4. 受信経路と設定値

| WI の測定テキスト出力 | ethernet.enabled | ftp.enabled | result_source |
|---|---|---|---|
| Ethernet だけ | true | false | `"ethernet"` |
| FTP だけ | false | true | `"ftp"` |
| 両方、FTP を採用 | true | true | `"ftp"` |
| 両方、Ethernet を採用 | true | true | `"ethernet"` |
| 画像だけ | false | false | 設定には `"ethernet"` を残す。戻り値は `None` |

- `enabled` は各テキスト出力を待つ指定。両方有効なら両方が必要で、片方が欠けても自動で切り替えない。両方を明記すると、列を記入した際に意図せず待ち受けることを防げる。
- `result_source` は辞書への採用元。`wi.set_result_source("ftp")` などで同一インスタンスの設定を上書きできる。WI 本体の出力先や［画像出力］の優先度は変わらない。
- `fields: []` は列名未設定。有効な経路は引き続き受信し、採用した1行を `result_lines` に残す。自動でヘッダーを判別したり、列名を推測したりしない。
- `separator` は列を分ける1文字。カンマなら `","`、タブなら JSON で `"\t"`。CR、LF、二重引用符は指定できない。可変長の行を扱えるが、列を定義したら各行の列数・順序は固定する。
- `ftp.filename` は受信済みの BMP 以外から選ぶパターン。`"*"` はすべての候補に一致するため、別のファイルも届く場合は実際の名前に絞る。大文字・小文字にも注意する。
- `ftp.encoding` はファイル本文の文字コード。既定は `"cp932"`。`ftp.header: true` は先頭1行を読み飛ばすだけ。ヘッダーの名前を使って並べ替える機能はない。

### TCP の recv と FTP ファイルの違い

Ethernet（無手順）では、WI が制御用 TCP 接続に出力した測定行を [WI5000Driver](../../src/wi5000/wi5000_driver.py) が `recv()` で受け取る。`TG` はトリガーの受付応答。測定行は別に届く。TCP は途中で分割されたり複数行がまとめて届いたりするため、終端まで組み立てて読み分ける。列区切りと行終端は別設定。サンプルの行終端は CR。コマンドと結果をともに CR+LF にした場合は `WI5000Ctrl` の `delimiter=b"\r\n"` を使う。

FTP を採用しても、Ethernet が有効なら測定行を終端まで受信して列定義と照合する。採用しない TCP 行は `other_lines` に入る。Ethernet を無効にした場合は、既に到着したデータを回収するが、未着の測定行は待たない。`meas()` 後に利用者が同じ行をもう一度 `recv()` する必要はない。

FTP は WI から Mac の [WI5000FTPServer](../../src/wi5000/wi5000_ftp_server.py) に転送する。Ethernet を採用した場合は、対象ファイルの転送完了と名前を確認して保存し、本文は解析しない。FTP 採用時は本文を行ごとに読み、空行を除き、対象の測定に一致する1行を選ぶ。現在のサーバーは `STOR` による新規保存、1ファイル最大16 MiB に対応する。`APPE` による追記、同名上書き、複数行にまたがる1レコードには対応しない。SD2 の画像を取りに行く `remote_dir` と FTP の結果受信は併用できない。

## 5. 保存内容と切り分け

- [meas.py](meas.py) の保存先は `example/local/results/<実行日時>/`。成功時の `measurement.json` は Python が作成する。適用した設定は `result["output_config"]`、FTP の対象ファイル名は `result["ftp_file"]`（FTP 結果受信時）に残る。受信原本は同じディレクトリで確認できる。後で format.json を編集しても、保存済みの辞書は再解析されない。
- 初めて列順を確かめるときは、対象の経路を採用して `fields: []` とし、1行だけ届く条件で原文を確認する。FTP ファイルに複数行あるなら原本を先に確認し、`hardware.total_measurements` の位置を定義する。番号がないと複数行から目的の回を選べない。
- 文字数が変わっても、区切りと列数が合えば読み取れる。列数不一致はエラーだが、同じ型の列を入れ替えた場合は検出できない。実行条件や検査設定を切り替えたら、有効な列と順序を再確認する。
- 画像だけ届いて処理が終わらない場合は、WI 側の各出力の有無、`enabled`、行終端、FTP ファイル名を確認する。両画面とも出力バッファーがあふれると出力が間引かれる場合がある。受信失敗は不合格を意味しない。再実行すると新しい測定になる。

## 根拠

WI-5000 シリーズ ユーザーズマニュアル（96M16364）4-3、4-6、4-72（高さと測定項目）、6-6（Ethernet 無手順）、6-13（FTP）、6-14（画像出力）、9-4（TG）、9-17（OW）、付録 A-2（SD カードのファイル）。6-13 で確認できるのは選択項目、順序、区切り、出力条件など。A-2 の CSV 命名例は SD カードの説明であり、FTP での実ファイル名、ヘッダー、文字コード、毎回新規転送か追記かは実機の原本と転送動作で確認する。

実装は [WI5000Ctrl](../../src/wi5000/wi5000_ctrl.py) が経路を選び、[WI5000Format](../../src/wi5000/wi5000_format.py) が列を辞書に変換する。[測定手順と接続設定](example_README.md) も参照。
