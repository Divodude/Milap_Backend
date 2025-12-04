"""
Pydantic schemas for request/response validation
"""
from pydantic import BaseModel, Field, validator
from datetime import datetime
from typing import Optional, List
from models import PersonStatus, ScheduleStatus


# ============== Missing Person Schemas ==============

class MissingPersonBase(BaseModel):
    """Base schema for missing person"""
    name: str = Field(..., min_length=1, max_length=255)
    age: Optional[int] = Field(None, ge=0, le=150)
    gender: Optional[str] = Field(None, max_length=20)
    description: Optional[str] = None
    last_seen_location: Optional[str] = Field(None, max_length=500)
    last_seen_date: Optional[datetime] = None
    contact_info: Optional[str] = Field(None, max_length=500)
    reporter_name: Optional[str] = Field(None, max_length=255)
    reporter_contact: Optional[str] = Field(None, max_length=100)
    case_number: Optional[str] = Field(None, max_length=100)


class MissingPersonCreate(MissingPersonBase):
    """Schema for creating a missing person record"""
    pass


class MissingPersonUpdate(BaseModel):
    """Schema for updating a missing person record"""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    age: Optional[int] = Field(None, ge=0, le=150)
    gender: Optional[str] = Field(None, max_length=20)
    description: Optional[str] = None
    last_seen_location: Optional[str] = Field(None, max_length=500)
    last_seen_date: Optional[datetime] = None
    contact_info: Optional[str] = Field(None, max_length=500)
    status: Optional[PersonStatus] = None
    reporter_name: Optional[str] = Field(None, max_length=255)
    reporter_contact: Optional[str] = Field(None, max_length=100)


class MissingPersonResponse(MissingPersonBase):
    """Schema for missing person response"""
    id: int
    status: PersonStatus
    image_path: Optional[str]
    reported_date: datetime
    updated_at: datetime
    has_face_encoding: bool = Field(default=False)
    
    class Config:
        from_attributes = True


class MissingPersonDetail(MissingPersonResponse):
    """Detailed schema including related records"""
    matches_count: int = 0
    active_schedules_count: int = 0


# ============== Match Record Schemas ==============

class MatchRecordBase(BaseModel):
    """Base schema for match record"""
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    location: Optional[str] = Field(None, max_length=500)
    source: Optional[str] = Field(None, max_length=100)
    notes: Optional[str] = None


class MatchRecordCreate(MatchRecordBase):
    """Schema for creating a match record"""
    missing_person_id: int


class MatchRecordResponse(MatchRecordBase):
    """Schema for match record response"""
    id: int
    missing_person_id: int
    matched_image_path: Optional[str]
    timestamp: datetime
    verified: bool
    verified_by: Optional[str]
    verified_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class MatchRecordVerify(BaseModel):
    """Schema for verifying a match"""
    verified: bool
    verified_by: Optional[str] = Field("Unknown", max_length=255)
    notes: Optional[str] = None


# ============== CCTV Schedule Schemas ==============

class CCTVScheduleBase(BaseModel):
    """Base schema for CCTV schedule"""
    priority: int = Field(1, ge=1, le=3)
    camera_ids: Optional[str] = Field(None, max_length=500)
    search_locations: Optional[str] = Field(None, max_length=500)
    duration_minutes: Optional[int] = Field(None, ge=1)
    notes: Optional[str] = None


class CCTVScheduleCreate(CCTVScheduleBase):
    """Schema for creating a CCTV schedule"""
    missing_person_id: int


class CCTVScheduleUpdate(BaseModel):
    """Schema for updating a CCTV schedule"""
    status: Optional[ScheduleStatus] = None
    priority: Optional[int] = Field(None, ge=1, le=3)
    camera_ids: Optional[str] = Field(None, max_length=500)
    search_locations: Optional[str] = Field(None, max_length=500)
    duration_minutes: Optional[int] = Field(None, ge=1)
    matches_found: Optional[int] = Field(None, ge=0)
    notes: Optional[str] = None


class CCTVScheduleResponse(CCTVScheduleBase):
    """Schema for CCTV schedule response"""
    id: int
    missing_person_id: int
    status: ScheduleStatus
    created_at: datetime
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    matches_found: int
    last_checked: Optional[datetime]
    
    class Config:
        from_attributes = True


# ============== Search and Match Schemas ==============

class FaceMatchRequest(BaseModel):
    """Schema for face matching request"""
    location: Optional[str] = Field(None, max_length=500)
    source: Optional[str] = Field(None, max_length=100)


class FaceMatchResult(BaseModel):
    """Schema for face match result"""
    missing_person_id: int
    person_name: str
    confidence_score: float
    person_status: PersonStatus
    match_record_id: Optional[int] = None
    person: Optional[MissingPersonResponse] = None


class FaceMatchResponse(BaseModel):
    """Schema for face matching response"""
    matches: List[FaceMatchResult]
    total_matches: int
    search_timestamp: datetime


# ============== Pagination ==============

class PaginatedResponse(BaseModel):
    """Generic paginated response"""
    items: List[dict]
    total: int
    page: int
    page_size: int
    total_pages: int


# ============== Status Response ==============

class StatusResponse(BaseModel):
    """Generic status response"""
    success: bool
    message: str
    data: Optional[dict] = None
