"""外部トリガー（Ethernet）・通常撮像で1回測定し、結果を1行受信する。"""

import logging

from wi5000 import WI5000Driver

try:
    from pycomm3 import CIPDriver
except ImportError:
    CIPDriver = None


def _main() -> int:
    check_status = False  # EtherNet/IP で状態を確認する場合は True
    stop_input = False  # TG 受付後も全入力を禁止したままにする場合は True
    if check_status and CIPDriver is None:
        raise SystemExit("状態確認には pycomm3 が必要です")

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    host = "192.168.10.20"
    wi = WI5000Driver(
        host=host,
        port=8500,
        local_ip="192.168.10.30",
        timeout=30.0,
    )
    cip = None
    step = "接続"
    try:
        wi.connect()
        if check_status:
            step = "EtherNet/IP 接続"
            cip = CIPDriver(host)
            if not cip.open():
                raise ConnectionError("EtherNet/IP 接続失敗")
            print(f"開始時 {wi.get_measurement_status(cip)}")

        step = "モード確認"
        mode = wi.get_mode()
        print(f"開始時 RM={mode}")
        if mode == 0:
            step = "運転モード移行"
            wi.run_mode()
            mode = wi.get_mode()
        print(f"測定前 RM={mode}")
        if mode != 1:
            raise RuntimeError("運転モードに移行できませんでした")

        step = "検査設定確認"
        card, number = wi.get_program()
        print(f"検査設定 SD{card} No.{number:03d}")
        step = "実行条件確認"
        current = wi.get_execution_condition()
        print(f"現在の実行条件番号 {current}")
        if cip is not None:
            step = "測定前の状態確認"
            status = wi.get_measurement_status(cip)
            print(f"測定前 {status}")
            if not status["ready"] or status["busy"] or status["exposure_busy"]:
                raise RuntimeError("測定開始を見送りました")

        # TG の正常応答は受付のみ。結果待ちでタイムアウトしても再発行しない。
        step = "トリガー発行"
        wi.trigger()
        print("TG 受付成功")
        if stop_input:
            step = "以降のトリガー入力禁止"
            wi.set_trigger_enabled(False)
            print("トリガー入力禁止を維持します")

        # 状態照会が失敗しても、受付済みの測定の結果は受信する。
        status_failed = False
        if cip is not None:
            try:
                print(f"TG 受付後 {wi.get_measurement_status(cip)}")
            except Exception as exc:
                logging.error(f"Status read failed: {exc}")
                status_failed = True

        step = "測定結果受信"
        result = wi.read_result()
        print(f"受信データ {result!r}")
        if not result.strip():
            raise ValueError("測定結果が空です")
        if cip is not None:
            step = "受信後の状態確認"
            print(f"受信後 {wi.get_measurement_status(cip)}")
        if status_failed:
            return 1
        return 0
    except Exception as exc:
        logging.error(f"{step}失敗 ({type(exc).__name__}) {exc}")
        return 1
    finally:
        try:
            wi.close()
        finally:
            if cip is not None:
                cip.close()


if __name__ == "__main__":
    raise SystemExit(_main())
