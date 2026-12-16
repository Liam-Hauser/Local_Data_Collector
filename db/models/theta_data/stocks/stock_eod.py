from db.models.sql_alchemy_base import Base
from sqlalchemy import Column, Integer, String, Float, DateTime, UniqueConstraint, Sequence, Index
from typing import Optional

class StockEODORM(Base):
    __tablename__ = 'stock_eod_entries'

    id = Column(
        Integer,
        Sequence('stock_eod_entries_id_seq'),  # REQUIRED for composite PK autoincrement in PostgreSQL
        primary_key=True,
        autoincrement=True
    )

    created = Column(
        DateTime,
        primary_key=True,
        autoincrement=False
    )
    last_trade = Column(DateTime)

    symbol = Column(String)

    open = Column(Float)
    close = Column(Float)
    high = Column(Float)
    low = Column(Float)

    ask = Column(Float)
    ask_exchange = Column(Float)
    ask_size = Column(Integer)
    ask_condition = Column(Integer)

    bid = Column(Float)
    bid_exchange = Column(Float)
    bid_size = Column(Integer)
    bid_condition = Column(Integer)

    count = Column(Integer)
    volume = Column(Float)

    __table_args__ = (
        # Uniqueness constraint (also creates an index on symbol, created)
        UniqueConstraint("symbol", "created", name="uix_stock_symbol_created"),

        # Single-column indexes
        Index('idx_stock_eod_symbol', 'symbol'),
        Index('idx_stock_eod_created', 'created'),
        Index('idx_stock_eod_last_trade', 'last_trade'),
        Index('idx_stock_eod_volume', 'volume'),

        # Two‑column composites
        Index('idx_stock_eod_symbol_last_trade', 'symbol', 'last_trade'),
        Index('idx_stock_eod_symbol_created_last_trade', 'symbol', 'created', 'last_trade'),
        Index('idx_stock_eod_created_last_trade', 'created', 'last_trade'),
        Index('idx_stock_eod_symbol_volume', 'symbol', 'volume'),
        Index('idx_stock_eod_created_volume', 'created', 'volume'),
    )