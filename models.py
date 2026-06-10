import datetime
import uuid
from sqlalchemy import Column, String, DateTime, LargeBinary
from database import Base

class ADUser(Base):
    __tablename__ = "ad_users"

    email = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=False)
    manager_email = Column(String, nullable=True)

class QuarantinedEmail(Base):
    __tablename__ = "quarantined_emails"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    sender = Column(String, index=True, nullable=False)
    recipients = Column(String, nullable=False)  # Comma-separated
    subject = Column(String, nullable=True)
    raw_content = Column(LargeBinary, nullable=False)  # Raw MIME bytes
    status = Column(String, default="PENDING", index=True)  # PENDING, APPROVED, REJECTED
    detected_pii = Column(String, nullable=True)  # JSON dump of match details
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)
