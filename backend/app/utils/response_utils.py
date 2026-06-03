from typing import Any


def ok(data: Any = None, msg: str = "查询成功") -> dict[str, Any]:
    return {"code": 200, "msg": msg, "data": data}


def error(msg: str, code: int = 400, data: Any = None) -> dict[str, Any]:
    return {"code": code, "msg": msg, "data": data}
