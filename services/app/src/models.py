from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, JSON, Boolean, Text
from sqlalchemy.orm import declarative_base

Base = declarative_base()

class Event(Base):
    __tablename__ = 'events'
    
    id = Column(String, primary_key=True)
    title = Column(String)
    slug = Column(String)
    volume = Column(Float)
    raw_data = Column(JSON)
    embedding_status = Column(String, default="PENDING") # PENDING, DONE
    embedded_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class EventCluster(Base):
    __tablename__ = 'event_clusters'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    cluster_id = Column(String) # anchor_event_id
    event_id = Column(String)
    similarity_score = Column(Float)
    created_at = Column(DateTime, default=datetime.utcnow)

class Market(Base):
    __tablename__ = 'markets'
    
    id = Column(String, primary_key=True)  # This is the condition_id usually, or asset_id
    event_id = Column(String)
    question = Column(Text)
    outcomes = Column(JSON) # e.g. ["Yes", "No"]
    active = Column(Boolean, default=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class TradeLog(Base):
    __tablename__ = 'trade_logs'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=datetime.utcnow)
    market_id = Column(String)
    cluster_id = Column(String, nullable=True)
    condition_id = Column(String)
    question = Column(String)
    
    # Detected State
    yes_price = Column(Float)
    no_price = Column(Float)
    total_price = Column(Float)
    expected_edge = Column(Float)
    
    # Execution
    intended_size = Column(Float)
    filled_size = Column(Float)
    status = Column(String) # FILLED_BOTH, ONE_LEG, PARTIAL, NO_FILL, SKIPPED
    failure_reason = Column(Text, nullable=True)
    skip_reason = Column(Text, nullable=True)
    
    # PnL
    realized_pnl = Column(Float)
