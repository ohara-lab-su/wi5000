# 変更履歴

[![en](https://img.shields.io/badge/lang-en-red.svg)](CHANGELOG.md) [![ja](https://img.shields.io/badge/lang-ja-yellow.svg)](CHANGELOG.ja.md)

[![GitHub](https://img.shields.io/badge/GitHub-kengo--nakada%2Fwi5000-181717?logo=github)](https://github.com/kengo-nakada/wi5000/) [![GitHub Pages](https://img.shields.io/badge/GitHub%20Pages-Documentation-222222?logo=githubpages&logoColor=white)](https://kengo-nakada.github.io/wi5000/ja/) [![Ohara Lab](https://img.shields.io/badge/Ohara%20Lab-Home-4B5563?logo=homeassistant&logoColor=white)](https://ohara-lab-su.github.io/index.html)

## v0.0.0

### 追加

- `WI5000Ctrl.meas()` で受信開始、条件設定、トリガー発行、画像ペアの照合、結果保存を行えるようにしました。`set_meas_defaults()` で測定時の既定値を設定できます。
- `get_judgment_limits()` と `set_judgment_limits()` で項目別の公差を読み書きし、変更後に読み戻して照合します。
- FTP 結果ファイルと Ethernet 無手順の測定行に別々の列定義を適用し、採用した経路の値と出力設定を保存します。
- 状態照会、保存結果の再表示、XLogger による操作記録、日英の利用手順と API リファレンスを追加しました。
- `plot.py` 単独でも保存結果を描画できるようにし、測定番号、合否、取得済みの測定値を表示。各クラスから XLogger を直接呼び出す構成に変更しました。

### 移行時の注意

- `WI5000Ctrl` の接続引数は `host` から `wi_ip`、`local_ip` から `receiver_ip` に変更しました。ドライバーの引数は従来どおりです。
- 上位の `get_mode()` は整数 0/1 に代わり `"SETUP_MODE"` または `"RUN_MODE"` を返します。`set_mode()` にも同じ名前を使います。
- 検査の合否は `result["result"]` で取得します。保存済みの旧 `verdict` は読込時に変換し、元のファイルは変更しません。
- `get_images()` は受信中の画像ペアと保存済みの画像の両方に対応します。後者では `result=` を指定してください。
- 各サンプルの起動時に生成したロガーを各クラスで共有し、既定を INFO に変更しました。保存結果はインスタンスの `wi.get_measurement_results(save_dir)` で読み込みます。クラスからの直接呼び出しは廃止しました。

[利用手順](README.ja.md)
