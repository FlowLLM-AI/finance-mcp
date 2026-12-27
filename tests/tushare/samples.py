"""Synthetic provider rows shared by multiple datasets."""

DAY = "20240103"


CODE = "600000.SH"


def page(fields, row, more=False):
    return {"code": 0, "data": {"fields": list(fields), "items": [row], "has_more": more}}


def daily_quote(code, day):
    return {
        "ts_code": code,
        "trade_date": day,
        "open": 10,
        "high": 12,
        "low": 9,
        "close": 11,
        "vol": 123,
        "amount": 135,
    }
