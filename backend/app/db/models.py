from sqlalchemy import Column, String, Integer, Float, ForeignKey
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()

class PurchaseRequest(Base):
    __tablename__ = 'purchase_requests'
    
    request_id = Column(String, primary_key=True, index=True) # Ej: REQ-OFI-2026-001
    title = Column(String, nullable=False)
    
    # Relación bidireccional
    items = relationship("PurchaseRequestItem", back_populates="request")

class PurchaseRequestItem(Base):
    __tablename__ = 'purchase_request_items'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    request_id = Column(String, ForeignKey('purchase_requests.request_id'))
    item_id = Column(Integer, nullable=False)
    description = Column(String, nullable=False)
    quantity = Column(Float, nullable=False)
    unit = Column(String, nullable=False)
    
    request = relationship("PurchaseRequest", back_populates="items")