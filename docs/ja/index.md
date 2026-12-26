# wi5000 利用ガイド

[![en](https://img.shields.io/badge/lang-en-red.svg)](https://ohara-lab-su.github.io/wi5000/en/) [![ja](https://img.shields.io/badge/lang-ja-yellow.svg)](https://ohara-lab-su.github.io/wi5000/ja/)

[![GitHub](https://img.shields.io/badge/GitHub-ohara--lab--su%2Fwi5000-181717?logo=github)](https://github.com/ohara-lab-su/wi5000/) [![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Documentation-222222?logo=githubpages&logoColor=white)](https://ohara-lab-su.github.io/wi5000/ja/) [![Ohara Lab](https://img.shields.io/badge/Ohara%20Lab-Home-4B5563?logo=homeassistant&logoColor=white)](https://ohara-lab-su.github.io/index.html)

KEYENCE WI-5000 で1回の検査を行い、合否・測定情報・画像を対応付けて保存する Python ライブラリです。

| やりたいこと | 最初に確認すること |
|---|---|
| [接続を試す](setup.md) | トリガーを送らずに本体のモードと時計を確認する |
| [検査する](measurement.md) | 測定条件を指定し、`result["result"]` で合否を読む |
| [出力項目を登録する](format.md) | FTP と Ethernet の列順をそれぞれ `format.json` に転記する |
| [API を選ぶ](api.md) | 自動受信を含む測定、トリガーだけの操作、保存結果の再読込を区別する |

**初めて使う場合は、まず本体のトリガー設定を確認してください。** 実機の信号割付・結果ファイル形式・検査条件は接続先で確認が必要です。

## gRPC クライアントの生成

[接続例](setup.md)では、`wi5000.server_grpc` を読み込んで機器を登録し、
`device_proxy_factory` から `DeviceProxy` を読み込みます。
IDE の補完は[セットアップ](setup.md)に従い、`python -m wi5000.install-pyi` で更新します。

## 出力設定

[受信書式](format.md) で2種類の名前を確認してください。
テキストの `fields` には WI の出力順で好きな列名を書けます。
画像の `image_names` には WI の自動命名に含まれる `HEIGHT`、`CONTRAST` などを転記します。
配布例では1回の検査で画像2枚とテキスト1行を受け取り、12列を7項目に整理します。

## 測定と結果の取得

直接接続の例は `example/local/`、同期 gRPC の例は `example/` にあります。別 PC から操作する場合は装置 PC で `python3 example/run_server.py` を起動してください。接続先は `example/config_wi5000.yml`、画像名と結果の列順は `example/local/format.json` で指定します。

| 目的 | 呼び出し | トリガー |
|---|---|---|
| 新しい検査を行い保存 | `wi.meas(save_dir)` | 1回 |
| 別スレッドで検査を開始 | `worker = WI5000ThreadCtrl(wi, logger=logger)` を作り `future = worker.meas(save_dir)` | 1回 |
| 直前の画像を行列で取得 | `wi.get_last_measurement()` | なし |
| 最新の保存記録を取得 | `wi.get_measurement_results(save_dir)` | なし |
| 保存済み画像のパスを確認 | `wi.get_images(result=result)` | なし |

同期版とスレッド版の測定はどちらか一方を実行します。スレッド版の結果は `future.result()` で取得します。
[測定結果の読み分け](measurement.md) と [同期クライアントの設定](setup.md) にコード例があります。

```{toctree}
:maxdepth: 2

setup
measurement
format
api
自動生成 API 一覧 </autoapi/wi5000/index>
```

[サンプル](https://github.com/ohara-lab-su/wi5000/tree/main/example) · [変更履歴](https://github.com/ohara-lab-su/wi5000/blob/main/CHANGELOG.ja.md)

## 対応バージョン

gRPC クライアントの接続例は v0.2.3 に対応する。
