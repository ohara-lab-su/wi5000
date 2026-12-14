"""運転中の検査設定と実行条件を確認し、指定された条件だけを変更する。"""

import logging

from wi5000 import WI5000Driver


def _main() -> int:
    # 変更する項目だけ数値を指定する。None の項目は変更しない。
    condition = None  # 実行条件番号（0～99）
    delay_ms = None  # 撮像遅延（0～999 ms）
    if condition is not None and not 0 <= condition <= 99:
        raise ValueError("実行条件番号は 0～99 です")
    if delay_ms is not None and not 0 <= delay_ms <= 999:
        raise ValueError("撮像遅延は 0～999 ms です")

    logging.basicConfig(level=logging.INFO)
    wi = WI5000Driver(local_ip="192.168.10.30")
    step = "接続"
    try:
        wi.connect()
        step = "モード確認"
        if wi.get_mode() != 1:
            raise RuntimeError("検査設定の照会には運転モードが必要です")
        step = "検査設定確認"
        card, number = wi.get_program()
        print(f"検査設定 SD{card} No.{number:03d}")
        step = "実行条件確認"
        current = wi.get_execution_condition()
        print(f"現在の実行条件番号 {current}")
        if condition is not None and current != condition:
            step = "実行条件変更"
            wi.set_execution_condition(condition)
            if wi.get_execution_condition() != condition:
                raise RuntimeError("実行条件番号が一致しません")
            print(f"変更後の実行条件番号 {condition}")
        if delay_ms is not None:
            step = "トリガー遅延設定"
            wi.set_trigger_delay(delay_ms)
        return 0
    except (OSError, RuntimeError, ValueError) as exc:
        logging.error(f"{step}失敗 ({type(exc).__name__}) {exc}")
        return 1
    finally:
        wi.close()


if __name__ == "__main__":
    raise SystemExit(_main())
