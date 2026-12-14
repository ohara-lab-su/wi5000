"""撮像中または処理中かを1回照会する。"""

from wi5000 import WI5000Ctrl

if __name__ == "__main__":
    wi = WI5000Ctrl(wi_ip="192.168.10.20")
    # 信号の内訳が必要なら、下の1行を print(wi.get_measurement_status()) に置き換える。
    print(wi.is_busy())
