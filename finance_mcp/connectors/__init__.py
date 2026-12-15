"""Data connectors available to standalone and embedded hosts."""

from .cls_news import ClsNewsConnector
from .market_bars import MarketBarsConnector
from .tushare_daily import TushareDailyConnector

__all__ = ["ClsNewsConnector", "MarketBarsConnector", "TushareDailyConnector"]
