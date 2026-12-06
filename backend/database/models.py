import os, json
from sqlalchemy import create_engine, Column, String, Text, Float, Integer
from sqlalchemy.orm import declarative_base, sessionmaker
Base = declarative_base()
engine = create_engine(os.getenv("DATABASE_URL", "sqlite:///procura.db"), future=True)   # use postgresql+psycopg://... on Render/Supabase
Session = sessionmaker(engine, expire_on_commit=False)

class RunRecord(Base):
    """Public snapshot of a run. Private business profiles and datasets are never written here."""
    __tablename__ = "runs"; id = Column(String, primary_key=True); created = Column(Float); snapshot = Column(Text)
class AuditRecord(Base):
    __tablename__ = "audit"; pk = Column(Integer, primary_key=True, autoincrement=True); run_id = Column(String, index=True)
    idx = Column(Integer); kind = Column(String); body_hash = Column(String); prev = Column(String); hash = Column(String)
def init(): Base.metadata.create_all(engine)
