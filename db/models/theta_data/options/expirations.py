from db.models.sql_alchemy_base import Base
from sqlalchemy import Column, Integer, String, DateTime, Sequence

class ExpirationsORM(Base):
    __tablename__ = 'expirations'

    id = Column(
        Integer,
        Sequence('expirations_id_seq'),  # REQUIRED for composite PK autoincrement in PostgreSQL
        primary_key=True,
        autoincrement=True
    )

    symbol = Column(String)
    expiration = Column(DateTime)