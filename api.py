"""
FastAPI Application - Missing Person Finding System API
"""
from fastapi import FastAPI, HTTPException, Depends, UploadFile, File, Form, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from sqlalchemy import text
from typing import List, Optional
from datetime import datetime
import math

from config import settings
from database import get_db, init_db
from models import MissingPerson, MatchRecord, CCTVSchedule, PersonStatus, ScheduleStatus
from schemas import (
    MissingPersonCreate, MissingPersonUpdate, MissingPersonResponse, MissingPersonDetail,
    MatchRecordCreate, MatchRecordResponse, MatchRecordVerify,
    CCTVScheduleCreate, CCTVScheduleUpdate, CCTVScheduleResponse,
    FaceMatchRequest, FaceMatchResponse, FaceMatchResult,
    StatusResponse
)
import utils

# Initialize FastAPI app
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="API for managing missing person records and face recognition matching"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files
app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")


# ============== Startup/Shutdown Events ==============

@app.on_event("startup")
async def startup_event():
    """Initialize database on startup"""
    init_db()
    print(f"[INFO] {settings.APP_NAME} started successfully")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    print(f"[INFO] {settings.APP_NAME} shutting down")


# ============== Root Endpoint ==============

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": f"Welcome to {settings.APP_NAME}",
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "api_prefix": settings.API_PREFIX
    }


# ============== Missing Person Endpoints ==============

@app.post(f"{settings.API_PREFIX}/missing-persons", response_model=MissingPersonResponse, status_code=201)
async def create_missing_person(
    name: str = Form(...),
    age: Optional[int] = Form(None),
    gender: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    last_seen_location: Optional[str] = Form(None),
    last_seen_date: Optional[str] = Form(None),
    contact_info: Optional[str] = Form(None),
    reporter_name: Optional[str] = Form(None),
    reporter_contact: Optional[str] = Form(None),
    case_number: Optional[str] = Form(None),
    image: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """Create a new missing person record with image upload"""
    
    # Save uploaded image
    image_path = await utils.save_upload_file(image, "missing_persons")
    
    # Optimize image
    utils.optimize_image(image_path)
    
    # Extract face encoding
    face_encoding = utils.get_face_encoding(image_path)
    
    if face_encoding is None:
        # Delete the uploaded image if no face detected
        utils.delete_file(image_path)
        raise HTTPException(status_code=400, detail="No face detected in the uploaded image")
    
    # Convert face encoding to JSON for storage
    face_encoding_json = utils.encoding_to_json(face_encoding)
    
    # Parse last_seen_date if provided
    parsed_last_seen_date = None
    if last_seen_date:
        try:
            parsed_last_seen_date = datetime.fromisoformat(last_seen_date)
        except ValueError:
            pass
    
    # Create missing person record
    db_person = MissingPerson(
        name=name,
        age=age,
        gender=gender,
        description=description,
        last_seen_location=last_seen_location,
        last_seen_date=parsed_last_seen_date,
        contact_info=contact_info,
        reporter_name=reporter_name,
        reporter_contact=reporter_contact,
        case_number=case_number,
        image_path=image_path,
        face_encoding=face_encoding_json,
        status=PersonStatus.MISSING
    )
    
    db.add(db_person)
    db.commit()
    db.refresh(db_person)
    
    # Build response
    response = MissingPersonResponse.model_validate(db_person)
    response.has_face_encoding = True
    
    return response


@app.get(f"{settings.API_PREFIX}/missing-persons", response_model=List[MissingPersonResponse])
async def list_missing_persons(
    status: Optional[PersonStatus] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """List all missing persons with optional filtering and pagination"""
    
    query = db.query(MissingPerson)
    
    # Filter by status if provided
    if status:
        query = query.filter(MissingPerson.status == status)
    
    # Get total count
    total = query.count()
    
    # Apply pagination
    persons = query.order_by(MissingPerson.reported_date.desc()).offset(skip).limit(limit).all()
    
    # Build response with face encoding flag
    results = []
    for person in persons:
        response = MissingPersonResponse.model_validate(person)
        response.has_face_encoding = bool(person.face_encoding)
        results.append(response)
    
    return results


@app.get(f"{settings.API_PREFIX}/missing-persons/{{person_id}}", response_model=MissingPersonDetail)
async def get_missing_person(person_id: int, db: Session = Depends(get_db)):
    """Get details of a specific missing person"""
    
    person = db.query(MissingPerson).filter(MissingPerson.id == person_id).first()
    
    if not person:
        raise HTTPException(status_code=404, detail="Missing person not found")
    
    # Build detailed response
    response_dict = MissingPersonResponse.model_validate(person).model_dump()
    response_dict['has_face_encoding'] = bool(person.face_encoding)
    response_dict['matches_count'] = len(person.matches)
    response_dict['active_schedules_count'] = len([s for s in person.schedules if s.status == ScheduleStatus.ACTIVE])
    
    return MissingPersonDetail(**response_dict)


@app.put(f"{settings.API_PREFIX}/missing-persons/{{person_id}}", response_model=MissingPersonResponse)
async def update_missing_person(
    person_id: int,
    person_update: MissingPersonUpdate,
    db: Session = Depends(get_db)
):
    """Update a missing person record"""
    
    db_person = db.query(MissingPerson).filter(MissingPerson.id == person_id).first()
    
    if not db_person:
        raise HTTPException(status_code=404, detail="Missing person not found")
    
    # Update fields
    update_data = person_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(db_person, field, value)
    
    db.commit()
    db.refresh(db_person)
    
    response = MissingPersonResponse.model_validate(db_person)
    response.has_face_encoding = bool(db_person.face_encoding)
    
    return response


@app.delete(f"{settings.API_PREFIX}/missing-persons/{{person_id}}", response_model=StatusResponse)
async def delete_missing_person(person_id: int, db: Session = Depends(get_db)):
    """Delete a missing person record"""
    
    db_person = db.query(MissingPerson).filter(MissingPerson.id == person_id).first()
    
    if not db_person:
        raise HTTPException(status_code=404, detail="Missing person not found")
    
    # Delete associated image file
    if db_person.image_path:
        utils.delete_file(db_person.image_path)
    
    # Delete from database (cascades to matches and schedules)
    db.delete(db_person)
    db.commit()
    
    return StatusResponse(success=True, message="Missing person record deleted successfully")


@app.get(f"{settings.API_PREFIX}/missing-persons/{{person_id}}/image")
async def get_person_image(person_id: int, db: Session = Depends(get_db)):
    """Get the image of a missing person"""
    
    person = db.query(MissingPerson).filter(MissingPerson.id == person_id).first()
    
    if not person or not person.image_path:
        raise HTTPException(status_code=404, detail="Image not found")
    
    full_path = settings.BASE_DIR / person.image_path
    
    if not full_path.exists():
        raise HTTPException(status_code=404, detail="Image file not found on server")
    
    return FileResponse(full_path)


# ============== Face Matching Endpoints ==============

@app.post(f"{settings.API_PREFIX}/match", response_model=FaceMatchResponse)
async def match_face(
    image: UploadFile = File(...),
    location: Optional[str] = Form(None),
    source: Optional[str] = Form(None),
    save_matches: bool = Form(True),
    db: Session = Depends(get_db)
):
    """Upload an image to find matching missing persons"""
    
    # Save uploaded image
    image_path = await utils.save_upload_file(image, "search_images")
    
    # Optimize image
    utils.optimize_image(image_path)
    
    # Get all missing persons with face encodings
    missing_persons = db.query(MissingPerson).filter(
        MissingPerson.face_encoding.isnot(None),
        MissingPerson.status.in_([PersonStatus.MISSING, PersonStatus.SEARCHING])
    ).all()
    
    # Prepare data for matching
    persons_data = [
        {
            'id': p.id,
            'name': p.name,
            'face_encoding': p.face_encoding,
            'status': p.status
        }
        for p in missing_persons
    ]
    
    # Create lookup map for detailed response
    persons_map = {p.id: p for p in missing_persons}
    
    # Find matches
    try:
        matches = utils.find_matches_in_database(image_path, persons_data)
    except HTTPException as e:
        # Delete uploaded image if face detection failed
        utils.delete_file(image_path)
        raise e
    
    # Save match records if requested
    match_results = []
    for match in matches:
        match_result = FaceMatchResult(**match)
        
        # Add full person details
        person = persons_map.get(match['missing_person_id'])
        if person:
            person_response = MissingPersonResponse.model_validate(person)
            person_response.has_face_encoding = bool(person.face_encoding)
            match_result.person = person_response
        
        if save_matches and match['confidence_score'] >= 0.5:  # Only save high-confidence matches
            # Create match record
            db_match = MatchRecord(
                missing_person_id=match['missing_person_id'],
                matched_image_path=image_path,
                confidence_score=match['confidence_score'],
                location=location,
                source=source or "API Upload"
            )
            db.add(db_match)
            db.commit()
            db.refresh(db_match)
            
            match_result.match_record_id = db_match.id
        
        match_results.append(match_result)
    
    return FaceMatchResponse(
        matches=match_results,
        total_matches=len(match_results),
        search_timestamp=datetime.utcnow()
    )


@app.get(f"{settings.API_PREFIX}/matches", response_model=List[MatchRecordResponse])
async def list_matches(
    person_id: Optional[int] = Query(None),
    verified: Optional[bool] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """List all match records with optional filtering"""
    
    query = db.query(MatchRecord)
    
    if person_id:
        query = query.filter(MatchRecord.missing_person_id == person_id)
    
    if verified is not None:
        query = query.filter(MatchRecord.verified == verified)
    
    matches = query.order_by(MatchRecord.timestamp.desc()).offset(skip).limit(limit).all()
    
    return [MatchRecordResponse.model_validate(m) for m in matches]


@app.get(f"{settings.API_PREFIX}/matches/{{match_id}}", response_model=MatchRecordResponse)
async def get_match(match_id: int, db: Session = Depends(get_db)):
    """Get details of a specific match record"""
    
    match = db.query(MatchRecord).filter(MatchRecord.id == match_id).first()
    
    if not match:
        raise HTTPException(status_code=404, detail="Match record not found")
    
    return MatchRecordResponse.model_validate(match)


@app.put(f"{settings.API_PREFIX}/matches/{{match_id}}/verify", response_model=MatchRecordResponse)
async def verify_match(match_id: int, verify_data: MatchRecordVerify, db: Session = Depends(get_db)):
    """Verify or reject a match record"""
    
    db_match = db.query(MatchRecord).filter(MatchRecord.id == match_id).first()
    
    if not db_match:
        raise HTTPException(status_code=404, detail="Match record not found")
    
    # Update verification status
    db_match.verified = verify_data.verified
    db_match.verified_by = verify_data.verified_by
    db_match.verified_at = datetime.utcnow()
    if verify_data.notes:
        db_match.notes = verify_data.notes
    
    # If verified as true match, update person status to FOUND and complete schedules
    if verify_data.verified:
        person = db.query(MissingPerson).filter(MissingPerson.id == db_match.missing_person_id).first()
        if person:
            person.status = PersonStatus.FOUND
            
            # Also mark active CCTV schedules as COMPLETED
            active_schedules = db.query(CCTVSchedule).filter(
                CCTVSchedule.missing_person_id == person.id,
                CCTVSchedule.status == ScheduleStatus.ACTIVE
            ).all()
            
            for schedule in active_schedules:
                schedule.status = ScheduleStatus.COMPLETED
                schedule.completed_at = datetime.utcnow()
                schedule.notes = (schedule.notes or "") + f" [Auto-completed: Match verified by {verify_data.verified_by}]"
    
    db.commit()
    db.refresh(db_match)
    
    return MatchRecordResponse.model_validate(db_match)


@app.delete(f"{settings.API_PREFIX}/matches/{{match_id}}", response_model=StatusResponse)
async def delete_match(match_id: int, db: Session = Depends(get_db)):
    """Delete a match record"""
    
    db_match = db.query(MatchRecord).filter(MatchRecord.id == match_id).first()
    
    if not db_match:
        raise HTTPException(status_code=404, detail="Match record not found")
    
    # Delete associated image file if it exists
    if db_match.matched_image_path:
        utils.delete_file(db_match.matched_image_path)
    
    # Delete from database
    db.delete(db_match)
    db.commit()
    
    return StatusResponse(success=True, message="Match record deleted successfully")


# ============== CCTV Schedule Endpoints ==============

@app.post(f"{settings.API_PREFIX}/cctv/schedule", response_model=CCTVScheduleResponse, status_code=201)
async def create_cctv_schedule(schedule: CCTVScheduleCreate, db: Session = Depends(get_db)):
    """Create a new CCTV search schedule"""
    
    # Verify missing person exists
    person = db.query(MissingPerson).filter(MissingPerson.id == schedule.missing_person_id).first()
    if not person:
        raise HTTPException(status_code=404, detail="Missing person not found")
    
    # Create schedule
    db_schedule = CCTVSchedule(**schedule.model_dump())
    
    db.add(db_schedule)
    db.commit()
    db.refresh(db_schedule)
    
    return CCTVScheduleResponse.model_validate(db_schedule)


@app.get(f"{settings.API_PREFIX}/cctv/schedule", response_model=List[CCTVScheduleResponse])
async def list_cctv_schedules(
    status: Optional[ScheduleStatus] = Query(None),
    person_id: Optional[int] = Query(None),
    db: Session = Depends(get_db)
):
    """List all CCTV schedules with optional filtering"""
    
    query = db.query(CCTVSchedule)
    
    if status:
        query = query.filter(CCTVSchedule.status == status)
    
    if person_id:
        query = query.filter(CCTVSchedule.missing_person_id == person_id)
    
    schedules = query.order_by(CCTVSchedule.priority.desc(), CCTVSchedule.created_at.desc()).all()
    
    return [CCTVScheduleResponse.model_validate(s) for s in schedules]


@app.get(f"{settings.API_PREFIX}/cctv/schedule/{{schedule_id}}", response_model=CCTVScheduleResponse)
async def get_cctv_schedule(schedule_id: int, db: Session = Depends(get_db)):
    """Get details of a specific CCTV schedule"""
    
    schedule = db.query(CCTVSchedule).filter(CCTVSchedule.id == schedule_id).first()
    
    if not schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")
    
    return CCTVScheduleResponse.model_validate(schedule)


@app.put(f"{settings.API_PREFIX}/cctv/schedule/{{schedule_id}}", response_model=CCTVScheduleResponse)
async def update_cctv_schedule(
    schedule_id: int,
    schedule_update: CCTVScheduleUpdate,
    db: Session = Depends(get_db)
):
    """Update a CCTV schedule (start, pause, complete, etc.)"""
    
    db_schedule = db.query(CCTVSchedule).filter(CCTVSchedule.id == schedule_id).first()
    
    if not db_schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")
    
    # Update fields
    update_data = schedule_update.model_dump(exclude_unset=True)
    
    for field, value in update_data.items():
        setattr(db_schedule, field, value)
    
    # Auto-set timestamps based on status changes
    if 'status' in update_data:
        if update_data['status'] == ScheduleStatus.ACTIVE and not db_schedule.started_at:
            db_schedule.started_at = datetime.utcnow()
        elif update_data['status'] == ScheduleStatus.COMPLETED and not db_schedule.completed_at:
            db_schedule.completed_at = datetime.utcnow()
    
    db.commit()
    db.refresh(db_schedule)
    
    return CCTVScheduleResponse.model_validate(db_schedule)


@app.get(f"{settings.API_PREFIX}/cctv/active", response_model=List[dict])
async def get_active_searches(db: Session = Depends(get_db)):
    """Get all active CCTV searches with person details (for CCTV system integration)"""
    
    active_schedules = db.query(CCTVSchedule).filter(
        CCTVSchedule.status == ScheduleStatus.ACTIVE
    ).all()
    
    results = []
    for schedule in active_schedules:
        person = db.query(MissingPerson).filter(MissingPerson.id == schedule.missing_person_id).first()
        if person and person.face_encoding:
            results.append({
                'schedule_id': schedule.id,
                'person_id': person.id,
                'person_name': person.name,
                'face_encoding': person.face_encoding,
                'image_path': person.image_path,
                'priority': schedule.priority,
                'search_locations': schedule.search_locations
            })
    
    return results


# ============== Health Check ==============

@app.get(f"{settings.API_PREFIX}/health")
async def health_check(db: Session = Depends(get_db)):
    """Health check endpoint"""
    
    try:
        # Test database connection
        db.execute(text("SELECT 1"))
        db_status = "healthy"
    except Exception as e:
        db_status = f"unhealthy: {str(e)}"
    
    return {
        "status": "healthy" if db_status == "healthy" else "degraded",
        "database": db_status,
        "timestamp": datetime.utcnow().isoformat()
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=settings.DEBUG)
