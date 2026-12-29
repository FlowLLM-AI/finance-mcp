"""Load the application and Tushare archive independently on demand."""


def __getattr__(name: str):
    if name in {"Market", "Snapshot"}:
        from ..plugins.finance.data import tushare

        return getattr(tushare, name)
    if name == "FinanceMcpApp":
        from .application import FinanceMcpApp

        return FinanceMcpApp
    raise AttributeError(f"module 'finance_mcp' has no attribute {name!r}")


def __dir__() -> list[str]:
    import finance_mcp

    return sorted(vars(finance_mcp).keys() | set(finance_mcp.__all__))
