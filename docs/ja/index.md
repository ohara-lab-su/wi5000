# wi5000 利用ガイド v0.0.0

[![en](https://img.shields.io/badge/lang-en-red.svg)](https://kengo-nakada.github.io/wi5000/en/) [![ja](https://img.shields.io/badge/lang-ja-yellow.svg)](https://kengo-nakada.github.io/wi5000/ja/)

[![GitHub](https://img.shields.io/badge/GitHub-kengo--nakada%2Fwi5000-181717?logo=github)](https://github.com/kengo-nakada/wi5000/) [![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Documentation-222222?logo=githubpages&logoColor=white)](https://kengo-nakada.github.io/wi5000/ja/) [![Ohara Lab](https://img.shields.io/badge/Ohara%20Lab-Home-4B5563?logo=homeassistant&logoColor=white)](https://ohara-lab-su.github.io/index.html)

KEYENCE WI-5000 で1回の検査を行い、合否・測定情報・画像を対応付けて保存する Python ライブラリです。

| やりたいこと | 最初に確認すること |
|---|---|
| [接続を試す](setup.md) | トリガーを送らずに本体のモードと時計を確認する |
| [検査する](measurement.md) | 測定条件を指定し、`result["result"]` で合否を読む |
| [出力項目を登録する](format.md) | FTP と Ethernet の列順をそれぞれ `format.json` に転記する |
| [API を選ぶ](api.md) | 自動受信を含む測定、トリガーだけの操作、保存結果の再読込を区別する |

**初めて使う場合は、まず本体のトリガー設定を確認してください。** 現行版は模擬通信で検証しています。実機の信号割付・結果ファイル形式・検査条件は接続先で確認が必要です。

```{toctree}
:maxdepth: 2

setup
measurement
format
api
```

[サンプル](https://github.com/kengo-nakada/wi5000/tree/main/example) · [変更履歴](https://github.com/kengo-nakada/wi5000/blob/main/CHANGELOG.ja.md)
