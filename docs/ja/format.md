# 測定情報の出力と format.json

[![en](https://img.shields.io/badge/lang-en-red.svg)](https://ohara-lab-su.github.io/wi5000/en/format.html) [![ja](https://img.shields.io/badge/lang-ja-yellow.svg)](https://ohara-lab-su.github.io/wi5000/ja/format.html)

[![GitHub](https://img.shields.io/badge/GitHub-ohara--lab--su%2Fwi5000-181717?logo=github)](https://github.com/ohara-lab-su/wi5000/) [![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Documentation-222222?logo=githubpages&logoColor=white)](https://ohara-lab-su.github.io/wi5000/ja/) [![Ohara Lab](https://img.shields.io/badge/Ohara%20Lab-Home-4B5563?logo=homeassistant&logoColor=white)](https://ohara-lab-su.github.io/index.html)

## 受信経路を選ぶ

[example/local/format.json](https://github.com/ohara-lab-su/wi5000/blob/main/example/local/format.json) は Mac が受け取る列の定義です。`meas()` のたびに読み込みます。WI 本体の出力設定は別に行います。
配布例では TCP の測定行と FTP の画像を受け取ります。

| 必要な測定テキスト | ethernet.enabled | ftp.enabled | result_source |
|---|---|---|---|
| TCP のみ | true | false | `"ethernet"` |
| FTP のみ | false | true | `"ftp"` |
| 両方 | true | true | 採用する一方を指定 |
| 画像のみ | false | false | `"ethernet"` のまま。`result["result_source"]` は None |

指定した全画像はどの場合も取得します。`ftp.enabled` は測定テキストファイルだけに作用します。WI の［画像出力］、［FTP］、［Ethernet（無手順）］は個別に設定します。

## 画像名 `image_names` は WI のファイル名から転記する

**`image_names` に任意の名前は使えません。** WI の［表示 / 出力設定］→［画像出力］で
［自動命名］を使い、BMP 名の `_IMG_` と末尾の `_OK.bmp` または `_NG.bmp` の間を
大文字で `format.json` に書きます。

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

### 画像が揃う条件と取得方法

FTP 受信では、日時・測定番号・総合判定が一致する画像を集めます。
`image_names` にはその測定で届く画像をすべて書きます。`get_images()` は
到着順にかかわらず、設定した順に保存先を返します。

- 指定した画像が届かなければタイムアウトします。
- 揃う前に対象の測定で指定外の画像や同じ画像名を再度受け取ると `ValueError` になります。
  指定分が先に揃うと、後から届く画像はその結果に入りません。
- 複数回撮像では撮像回の桁数も合わせます。`HEIGHT_1` と `HEIGHT_01` は別の名前です。
  追加のトリガーは自動発行されません。

測定完了後は同じキーで保存先と画像行列を取得できます。

```python
count = len(result["image_paths"])
height_path = result["image_paths"]["HEIGHT"]
last = wi.get_last_measurement()
height = last["images"]["HEIGHT"]
```

## WI の出力順に名前を並べる

本体の［対象選択］で出力を有効にした項目を上から順に書きます。
TCP は `ethernet.fields`、FTP のテキストは `ftp.fields` に設定します。
順番を変えたら名前を移動し、項目を追加したら同じ位置に名前を挿入します。
番号は不要です。設定は Python 側で使い、本体には送信しません。

次は配布例の `ethernet` 内の `fields` です。

```json
{
  "fields": [
    "累積測定回数",
    "累積OK回数",
    "累積NG回数",
    "測定時間",
    "トリガー間隔",
    "日時",
    "実行条件No."
  ]
}
```

測定番号69の受信例では、7項目が12列で届いています。

```text
0000000069,0000000000,0000000069,0000015.3,0000532.0,26,12,16,19,02,27,00
```

本体の［測定回数］［OK回数］［NG回数］は、それぞれ `累積測定回数`、`累積OK回数`、
`累積NG回数` と記載します。3つとも本体のハードウェアパラメーターで、
整数値は `result["hardware"]` の `total_measurements`、`total_ok`、`total_ng` に入ります。
`measurements` には測定ツールの値だけが入ります。

- `result["fields"]["累積測定回数"]` は文字列 `"0000000069"` です。
  整数は `result["hardware"]["total_measurements"]`、画像名の番号は
  `result["measurement_number"]` で取得できます。
- `日時` は1列でも、年・月・日・時・分・秒の2桁ずつの6列でも1項目として書きます。
  この例では `result["fields"]["日時"]` は `"261216190227"` です。
- 末尾の `00` は本体の実行条件番号と一致するため、この例では `実行条件No.` としています。
  本体で総合判定も選んだ場合だけ、その位置に `"総合判定"` を追加します。

自由な名前も使えます。例えば `["累積測定回数", "左端の高さ", null, "右端の高さ"]`
なら、2列目を `result["fields"]["左端の高さ"]` で取り出し、3列目を読み飛ばします。
出力自体を外した場合は配列からも削除します。同じ名前は重複できません。
`fields` の値は文字列です。数値変換が必要なツール値には従来の
`measurements.mean_h` などを使えます。設定変更は次の測定から反映されます。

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

`累積測定回数` または `hardware.total_measurements` を含めると、複数行のファイルから同じ測定番号の1行を選べます。該当行が複数ある場合はエラーです。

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
