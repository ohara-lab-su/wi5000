# 接続と本体設定

[![en](https://img.shields.io/badge/lang-en-red.svg)](https://kengo-nakada.github.io/wi5000/en/setup.html) [![ja](https://img.shields.io/badge/lang-ja-yellow.svg)](https://kengo-nakada.github.io/wi5000/ja/setup.html)

[![GitHub](https://img.shields.io/badge/GitHub-kengo--nakada%2Fwi5000-181717?logo=github)](https://github.com/kengo-nakada/wi5000/) [![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Documentation-222222?logo=githubpages&logoColor=white)](https://kengo-nakada.github.io/wi5000/ja/) [![Ohara Lab](https://img.shields.io/badge/Ohara%20Lab-Home-4B5563?logo=homeassistant&logoColor=white)](https://ohara-lab-su.github.io/index.html)

## 実行環境

v0.0.0 は Python 3.9 以上を対象としています。リポジトリ直下で `python3 -m pip install '.[examples]'` を実行すると、サンプル用の XLogger、状態照会用の pycomm3、表示用の Matplotlib をまとめて導入できます。基本制御だけなら `python3 -m pip install .`、状態照会も使う場合は `python3 -m pip install '.[status]'` を使います。

リポジトリ直下で `export PYTHONPATH=src` を実行します。`python3` が使用する環境で `from x_logger import XLogger` を読み込めることを確認してください。サンプルの確認環境は Python 3.12.11、xlogger-py 0.3.0 です。状態照会には pycomm3、表示には Matplotlib が必要です。

## 通信の向き

| 用途 | 接続元 → 接続先 | サンプルでの役割 |
|---|---|---|
| 無手順コマンド・測定行 | Mac `192.168.10.30` → WI `192.168.10.20:8500` | 同じ TCP 接続に命令応答と測定行が届く |
| FTP 自動転送 | WI → Mac `192.168.10.30:2121` | WI がクライアント。`meas()` が受信サーバーを起動する |
| 本体の保存済みファイル | Mac → WI `192.168.10.20:21` | `list_files()`、`download_file()` を使う場合だけ |

これらはサンプルの設定値です。直接転送には SD2、外付け HDD、Mac の常設 FTP サービスは不要です。FTP は平文通信です。空パスワードは隔離した機器用 LAN だけで使用してください。

## 本体で確認する順序

1. ［撮像設定］→［トリガー］で外部 Ethernet トリガーを選び、［応用設定］で通常撮像にします。内部トリガーでは運転移行で繰り返し撮像が始まります。複数回撮像は1測定に複数の入力が必要です。
2. ［環境設定］→［外部入出力設定］→［FTP］の本機から外部サーバーへ送る設定に、Mac の IP、ポート 2121、パッシブモード、ユーザー `wi`、サンプルと同じパスワードを指定します。WI 自身の待受ポートは別の設定です。
3. ［表示 / 出力設定］→［画像出力］で FTP、毎回出力、自動命名を指定します。高さとコントラストの両画像を送ります。ほかのトリガーと未転送画像がないことを確認します。
4. 数値や判定も受け取る場合は、［Ethernet（無手順）］と［FTP］で使用する項目を選び、[出力書式](format.md) に反映します。設定画面を閉じます。

## 撮像せずに接続を確認する

```python
from x_logger import XLogger

from wi5000 import WI5000Ctrl

logger = XLogger(log_level="info", logger_name="wi5000_client")
wi = WI5000Ctrl(
    wi_ip="192.168.10.20",
    receiver_ip="192.168.10.30",
    logger=logger,
)
wi.connect()
try:
    logger.info(f"Echo = {wi.echo()}, controller time = {wi.get_controller_time()}")
    logger.info(f"Mode = {wi.get_mode()}")
finally:
    wi.close()
```

`echo()` は EC で送った文字列の一致を検査します。既定の返信 `WI5000` は送信文字列です。機種やトリガー受付可否は識別できません。照会できたら [測定と保存](measurement.md) に進みます。

本体ユーザーズマニュアル 96M16364 の 3-4～3-5、6-6、6-13～6-14、8-2～8-4、9-6、9-17、9-20 を参照してください。
