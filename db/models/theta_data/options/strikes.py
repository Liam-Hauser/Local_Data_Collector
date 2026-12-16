from db.models.sql_alchemy_base import Base
from sqlalchemy import Column, Integer, String, Float, Sequence

class StrikesORM(Base):
    __tablename__ = 'strikes'

    id = Column(
        Integer,
        Sequence('strikes_id_seq'),  # REQUIRED for composite PK autoincrement in PostgreSQL
        primary_key=True,
        autoincrement=True
    )

    symbol = Column(String)
    strike = Column(Float)