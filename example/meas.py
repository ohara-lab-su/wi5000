"""現行条件で1回測定し、自動転送される画像と測定テキストを保存する。"""

from pathlib import Path

from wi5000 import WI5000Ctrl


def check_settings(wi: WI5000Ctrl) -> None:
    """測定せず、接続、本体時刻、モード、運転時の測定条件を確認する。"""
    wi.connect()
    try:
        print("無手順コマンドのエコー応答", wi.echo())
        print("本体時刻", wi.get_controller_time())
        mode = wi.get_mode()
        print("本体モード", mode)
        if mode == wi.RUN_MODE:
            print("SD番号、検査設定番号、実行条件番号", wi.configure_measurement())
            print("メンテナンス中", wi.is_maintenance_running())
    finally:
        wi.close()


if __name__ == "__main__":
    wi = WI5000Ctrl(
        wi_ip="192.168.10.20",
        receiver_ip="192.168.10.30",
        receiver_user="wi",
        receiver_password="",
        receiver_port=2121,
        format_file=Path(__file__).with_name("format.json"),
    )
    # 測定前に現在の設定を確認する場合に使用する。
    # check_settings(wi)
    # 両経路を有効にした場合、採用元だけを変更できる。
    # wi.set_result_source("ftp")
    save_dir = Path(__file__).parent / "results"
    # 条件を変更する場合は下の呼び出しを置き換える。両方実行すると2回測定する。
    # result = wi.meas(save_dir, condition=1, delay_ms=10)
    result = wi.meas(save_dir)

    print(result["condition"], result["completion"], result["verdict"])
    print(wi.get_images(result=result))
