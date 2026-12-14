class WI5000Error(RuntimeError):
    """コントローラーが返した ER 応答。code は先頭のゼロを含む。"""

    def __init__(self, command: str, code: str):
        self.command = command
        self.code = code
        reason = {
            "02": "コマンドエラー",
            "03": "コマンド動作禁止",
            "22": "パラメーターエラー",
            "91": "タイムアウト",
        }.get(code, "不明なエラー")
        super().__init__(f"ER,{command},{code} ({reason})")
