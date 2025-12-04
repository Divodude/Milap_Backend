"""
Database models for Missing Person Finding System
"""
from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, ForeignKey, Text, Enum
from sqlalchemy.orm import relationship
from datetime import datetime
import enum
from database import Base


class PersonStatus(str, enum.Enum):
    """Status enum for missing persons"""
    MISSING = "missing"
    FOUND = "found"
    SEARCHING = "searching"
    CLOSED = "closed"


class ScheduleStatus(str, enum.Enum):
    """Status enum for CCTV schedules"""
    PENDING = "pending"
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class MissingPerson(Base):
    """Model for missing person records"""
    __tablename__ = "missing_persons"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, index=True)
    age = Column(Integer, nullable=True)
    gender = Column(String(20), nullable=True)
    description = Column(Text, nullable=True)
    last_seen_location = Column(String(500), nullable=True)
    last_seen_date = Column(DateTime, nullable=True)
    contact_info = Column(String(500), nullable=True)
    
    # Image and face encoding
    image_path = Column(String(500), nullable=True)
    face_encoding = Column(Text, nullable=True)  # Stored as JSON string
    
    # Status tracking
    status = Column(Enum(PersonStatus), default=PersonStatus.MISSING, nullable=False)
    reported_date = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Additional metadata
    reporter_name = Column(String(255), nullable=True)
    reporter_contact = Column(String(100), nullable=True)
    case_number = Column(String(100), unique=True, nullable=True, index=True)
    
    # Relationships
    matches = relationship("MatchRecord", back_populates="missing_person", cascade="all, delete-orphan")
    schedules = relationship("CCTVSchedule", back_populates="missing_person", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<MissingPerson(id={self.id}, name='{self.name}', status='{self.status}')>"


class MatchRecord(Base):
    """Model for face match records"""
    __tablename__ = "match_records"
    
    id = Column(Integer, primary_key=True, index=True)
    missing_person_id = Column(Integer, ForeignKey("missing_persons.id"), nullable=False, index=True)
    
    # Match details
    matched_image_path = Column(String(500), nullable=True)
    confidence_score = Column(Float, nullable=False)
    location = Column(String(500), nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Verification
    verified = Column(Boolean, default=False)
    verified_by = Column(String(255), nullable=True)
    verified_at = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)
    
    # Source information
    source = Column(String(100), nullable=True)  # e.g., "CCTV-CAM-01", "Manual Upload"
    
    # Relationship
    missing_person = relationship("MissingPerson", back_populates="matches")
    
    def __repr__(self):
        return f"<MatchRecord(id={self.id}, person_id={self.missing_person_id}, confidence={self.confidence_score})>"


class CCTVSchedule(Base):
    """Model for CCTV search schedules"""
    __tablename__ = "cctv_schedules"
    
    id = Column(Integer, primary_key=True, index=True)
    missing_person_id = Column(Integer, ForeignKey("missing_persons.id"), nullable=False, index=True)
    
    # Schedule details
    status = Column(Enum(ScheduleStatus), default=ScheduleStatus.PENDING, nullable=False, index=True)
    priority = Column(Integer, default=1)  # 1=low, 2=medium, 3=high
    
    # Time tracking
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    
    # Search parameters
    camera_ids = Column(String(500), nullable=True)  # Comma-separated camera IDs
    search_locations = Column(String(500), nullable=True)
    duration_minutes = Column(Integer, nullable=True)
    
    # Results
    matches_found = Column(Integer, default=0)
    last_checked = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)
    
    # Relationship
    missing_person = relationship("MissingPerson", back_populates="schedules")
    
    def __repr__(self):
        return f"<CCTVSchedule(id={self.id}, person_id={self.missing_person_id}, status='{self.status}')>"
