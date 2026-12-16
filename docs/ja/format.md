# 測定情報の出力と format.json

[![en](https://img.shields.io/badge/lang-en-red.svg)](https://ohara-lab-su.github.io/wi5000/en/format.html) [![ja](https://img.shields.io/badge/lang-ja-yellow.svg)](https://ohara-lab-su.github.io/wi5000/ja/format.html)

[![GitHub](https://img.shields.io/badge/GitHub-ohara--lab--su%2Fwi5000-181717?logo=github)](https://github.com/ohara-lab-su/wi5000/) [![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Documentation-222222?logo=githubpages&logoColor=white)](https://ohara-lab-su.github.io/wi5000/ja/) [![Ohara Lab](https://img.shields.io/badge/Ohara%20Lab-Home-4B5563?logo=homeassistant&logoColor=white)](https://ohara-lab-su.github.io/index.html)

## 受信経路を選ぶ

[example/local/format.json](https://github.com/ohara-lab-su/wi5000/blob/main/example/local/format.json) は Mac が受け取る列の定義です。`meas()` のたびに読み込みます。WI 本体の出力設定は別に行います。
配布例はカンマ区切りの TCP 測定行を1行受信します。列順は測定回数、OK 回数、NG 回数、
測定時間、トリガー間隔、日時、実行条件 No.、総合判定です。
測定回数と総合判定を画像名と照合し、原文も `result["result_lines"]` に保存します。

| 必要な測定テキスト | ethernet.enabled | ftp.enabled | result_source |
|---|---|---|---|
| TCP のみ | true | false | `"ethernet"` |
| FTP のみ | false | true | `"ftp"` |
| 両方 | true | true | 採用する一方を指定 |
| 画像のみ | false | false | `"ethernet"` のまま。`result["result_source"]` は None |

WI の自動命名で `_IMG_` と最終の `_OK.bmp` または `_NG.bmp` の間に入る項目を、`format.json` の `image_names` に出力順で設定します。既定は `["HEIGHT", "CONTRAST"]` です。撮像回が付く場合は `["HEIGHT_1", "CONTRAST_1", "HEIGHT_2"]` のように実際の表記に合わせます。日時・測定番号・判定が一致する全指定項目を待ちます。不足はタイムアウトとなり、指定漏れがあると後続の画像を取り逃がす場合があります。設定は本体へ送信されません。複数回撮像用の追加トリガーは送りません。

指定した全画像はどの場合も取得します。`ftp.enabled` は測定テキストファイルだけに作用します。WI の［画像出力］、［FTP］、［Ethernet（無手順）］は個別に設定します。

**列数は受信原文で確認してください。** 配布例では日時を1列として扱い、
ツール測定値は含めていません。実機で受信した次の行は12列です。

```text
0000000062,0000000000,0000000062,0000015.6,0000532.0,26,12,16,17,41,50,00
```

6～11列目は日時の各成分と考えられます。末尾の `00` がどの項目かは
本体の出力一覧と照合してください。8列設定では原文と `parse_error` を保存し、
`measurements` は空になります。まず原文だけを見る場合は `ethernet.enabled` を
`true` のまま `ethernet.fields` を `[]` にします。列を確定したら各列に1つずつ
キーを指定します。日時が6列なら `metadata.year`、`metadata.month`、`metadata.day`、
`metadata.hour`、`metadata.minute`、`metadata.second` のように分けます。

## 画像名と戻り値

`image_names` は空にできません。重複を避け、大文字の `HEIGHT`、`CONTRAST` または各名称に `_数字` を付けた名前を指定します。例として高さ画像だけを送る設定では `"image_names": ["HEIGHT"]` とします。この場合、保存先は `result["image_paths"]["HEIGHT"]`、メモリ上の画像は `last["images"]["HEIGHT"]` です。ここで `last` は `wi.get_last_measurement()` の戻り値です。

## WI の出力順を転記する

1. ［表示 / 出力設定］→［FTP］の［対象選択］で出力するツール・項目を確認し、実際の列順で `ftp.fields` を作ります。
2. ［Ethernet（無手順）］の出力順を `ethernet.fields` に、［データ区切り］を `separator` に指定します。記号と文字列の直後にはカンマが自動で付かないため、実際に区切られた列を数えます。
3. ［ツール非実行時の結果出力］を確認します。列を省略すると対応が崩れることがあります。ゼロ出力を選んだ場合、非実行と実測ゼロを値だけでは区別できません。

以下は FTP が `0000000126,+0.025,0000018.5,0`、TCP が `0000000126,0` を送る場合の例です。ファイル名、文字コード、ヘッダーは実際に届いたファイルに合わせます。

```json
{
  "result_source": "ftp",
  "ethernet": {
    "enabled": true,
    "fields": ["hardware.total_measurements", "judgments.overall"],
    "separator": ","
  },
  "ftp": {
    "enabled": true,
    "fields": [
      "hardware.total_measurements",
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

## 値の取り出し方

| キー | 例の値と意味 |
|---|---|
| `result["hardware"]["total_measurements"]` | 126。画像の累積番号と照合する整数 |
| `result["measurements"]["mean_h"]` | 0.025。単位は本体設定に従う |
| `result["metadata"]["measurement_time_ms"]` | 18.5 ms。`trigger_interval_ms` も数値、その他の metadata は文字列 |
| `result["judgments"]["overall"]` | 0 は OK、1 は NG。採用経路の総合判定と画像名が矛盾すると例外 |
| `result["result"]` | 画像名も OK なら True |

項目名は `分類.キー` 形式で一意にします。`hardware.total_measurements` を含めると、複数行のファイルから同じ測定番号の1行を選べます。該当行が複数ある場合はエラーです。

## 届かないとき・値が違うとき

列数が違う場合や CSV の分割・型変換に失敗した場合は、警告と原文を表示します。
採用経路の原文と理由は `measurement.json` の `result_lines` と `parse_error` に残ります。
部分的な値は採用せず、画像の保存と描画を続けます。合否は画像名から取得します。
`fields: []` では原文だけを表示・保存します。別の測定番号と識別できた行は除外し、
候補が複数ある場合や解析済みの総合判定が画像と矛盾する場合はエラーになります。

TCP の命令応答と測定行は同じ接続に流れます。`TG` の応答は受付です。ドライバーが可変長の行を終端まで組み立てます。既定の終端は CR です。両出力が CR+LF なら `delimiter=b"\r\n"` を指定します。

両経路を有効にすると両方を待ちます。FTP 採用時も TCP を受信・解析し、原文を `other_lines` に残します。TCP 採用時は FTP ファイルを保存し、本文を辞書に合成しません。取得に失敗しても他方へ自動切替しません。

FTP は新規ファイルの STOR に対応し、上限は1ファイル16 MiB です。同名上書きと APPE 追記は未対応です。`header: true` は先頭1行を読み飛ばします。列数が合っていても順序違いは検出できないため、原文と `measurement.json` の `output_config` を照合してください。

本体マニュアル 96M16364 の 6-6、6-13、6-14 と [詳しい転記例](https://github.com/ohara-lab-su/wi5000/blob/main/example/local/format.md) を参照してください。
