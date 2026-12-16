from db.models.sql_alchemy_base import Base
from sqlalchemy import Column, Integer, String, Float, DateTime, UniqueConstraint, Sequence, Index

class OptionEODORM(Base):
    __tablename__ = 'option_eod_entries'

    id = Column(
        Integer,
        Sequence('option_eod_entries_id_seq'),  # REQUIRED for composite PK autoincrement in PostgreSQL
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

    strike = Column(Float)
    expiration = Column(DateTime)
    right = Column(String)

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
        UniqueConstraint("symbol", "strike", "expiration", "created", "right",
                         name="uix_underlying_strike_exp_date_right"),

        # Single-column indexes
        Index('idx_option_eod_symbol', 'symbol'),
        Index('idx_option_eod_created', 'created'),
        Index('idx_option_eod_expiration', 'expiration'),
        Index('idx_option_eod_strike', 'strike'),
        Index('idx_option_eod_right', 'right'),
        Index('idx_option_eod_last_trade_created', 'last_trade'),

        # Two‑column composites
        Index('idx_option_eod_underlying_created', 'symbol', 'created'),
        Index('idx_option_eod_underlying_expiration', 'symbol', 'expiration'),
        Index('idx_option_eod_expiration_created', 'expiration', 'created'),
    )