# Missing Person Finding System API

A comprehensive system for managing missing person records with face recognition capabilities and CCTV integration.

## Features

- 📝 **Missing Person Management**: CRUD operations for missing person records
- 🔍 **Face Recognition**: Upload images to search for matches in the database
- 📹 **CCTV Integration**: Schedule and manage automated CCTV searches
- ✅ **Match Verification**: Verify and track potential matches
- 🖼️ **Image Processing**: Automatic face detection and encoding
- 📊 **API Documentation**: Auto-generated Swagger UI documentation

## System Architecture

```
┌─────────────────┐         ┌──────────────────┐         ┌─────────────────┐
│   Web/Mobile    │ ◄─────► │   FastAPI REST   │ ◄─────► │    Database     │
│   Interface     │  HTTP   │      API         │         │   (SQLite/PG)   │
└─────────────────┘         └──────────────────┘         └─────────────────┘
                                     ▲
                                     │ HTTP
                                     ▼
                            ┌──────────────────┐
                            │   CCTV System    │
                            │   (main.py)      │
                            └──────────────────┘
```

## Installation

### 1. Prerequisites

- Python 3.8 or higher
- Webcam (for CCTV system)
- At least 4GB RAM

### 2. Clone or Download the Project

```bash
cd "d:\Missing person"
```

### 3. Create Virtual Environment

```bash
python -m venv venv
venv\Scripts\activate
```

### 4. Install Dependencies

```bash
pip install -r requirements.txt
```

### 5. Setup Environment Variables

```bash
copy .env.example .env
```

Edit `.env` file if you need to customize settings.

### 6. Initialize Database

The database will be automatically created when you first run the API.

## Usage

### Starting the API Server

```bash
# Option 1: Using Python directly
python api.py

# Option 2: Using Uvicorn
uvicorn api:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at: **http://localhost:8000**

API Documentation (Swagger UI): **http://localhost:8000/docs**

### Starting the CCTV System

```bash
python main.py
```

The CCTV system will:
- Load active searches from the API
- Monitor webcam feed for matching faces
- Report matches back to the API

## API Endpoints

### Missing Persons

- `POST /api/missing-persons` - Add new missing person with image
- `GET /api/missing-persons` - List all missing persons
- `GET /api/missing-persons/{id}` - Get specific person details
- `PUT /api/missing-persons/{id}` - Update person information
- `DELETE /api/missing-persons/{id}` - Delete person record
- `GET /api/missing-persons/{id}/image` - Get person's image

### Face Matching

- `POST /api/match` - Upload image to search for matches
- `GET /api/matches` - List all match records
- `GET /api/matches/{id}` - Get specific match details
- `PUT /api/matches/{id}/verify` - Verify a match

### CCTV Scheduling

- `POST /api/cctv/schedule` - Schedule a CCTV search
- `GET /api/cctv/schedule` - List all schedules
- `GET /api/cctv/schedule/{id}` - Get schedule details
- `PUT /api/cctv/schedule/{id}` - Update schedule status
- `GET /api/cctv/active` - Get active searches (used by CCTV system)

### Health Check

- `GET /api/health` - Check API and database health

## API Usage Examples

### 1. Add a Missing Person

```bash
curl -X POST "http://localhost:8000/api/missing-persons" \
  -H "Content-Type: multipart/form-data" \
  -F "name=John Doe" \
  -F "age=25" \
  -F "gender=Male" \
  -F "description=Last seen wearing blue jacket" \
  -F "last_seen_location=Central Park, New York" \
  -F "contact_info=Contact: +1-555-0123" \
  -F "reporter_name=Jane Doe" \
  -F "reporter_contact=+1-555-0124" \
  -F "image=@path/to/photo.jpg"
```

### 2. List Missing Persons

```bash
curl -X GET "http://localhost:8000/api/missing-persons?status=missing&limit=10"
```

### 3. Search for a Face Match

```bash
curl -X POST "http://localhost:8000/api/match" \
  -H "Content-Type: multipart/form-data" \
  -F "image=@path/to/search_image.jpg" \
  -F "location=Times Square" \
  -F "source=Security Camera 01"
```

Response:
```json
{
  "matches": [
    {
      "missing_person_id": 1,
      "person_name": "John Doe",
      "confidence_score": 0.85,
      "person_status": "missing",
      "match_record_id": 5
    }
  ],
  "total_matches": 1,
  "search_timestamp": "2025-12-01T10:30:00"
}
```

### 4. Schedule a CCTV Search

```bash
curl -X POST "http://localhost:8000/api/cctv/schedule" \
  -H "Content-Type: application/json" \
  -d '{
    "missing_person_id": 1,
    "priority": 3,
    "search_locations": "Downtown area",
    "duration_minutes": 120
  }'
```

### 5. Update Schedule to Active

```bash
curl -X PUT "http://localhost:8000/api/cctv/schedule/1" \
  -H "Content-Type: application/json" \
  -d '{"status": "active"}'
```

## Python Client Example

```python
import requests

API_BASE = "http://localhost:8000/api"

# Add a missing person
with open("person_photo.jpg", "rb") as img:
    response = requests.post(
        f"{API_BASE}/missing-persons",
        data={
            "name": "John Doe",
            "age": 25,
            "description": "Missing since Dec 1, 2025"
        },
        files={"image": img}
    )
    person = response.json()
    print(f"Added person: {person['name']} (ID: {person['id']})")

# Search for a match
with open("cctv_capture.jpg", "rb") as img:
    response = requests.post(
        f"{API_BASE}/match",
        data={"location": "Main Street", "source": "CCTV-01"},
        files={"image": img}
    )
    matches = response.json()
    
    if matches['total_matches'] > 0:
        best_match = matches['matches'][0]
        print(f"Found match: {best_match['person_name']}")
        print(f"Confidence: {best_match['confidence_score']:.2%}")
```

## CCTV System Integration

The CCTV system (`main.py`) can be enhanced to:

1. Fetch active searches from the API
2. Monitor for multiple missing persons simultaneously
3. Automatically report matches to the API

Example integration code is provided in the updated `main.py`.

## Configuration

Edit `config.py` or `.env` file to customize:

- **Database**: Switch between SQLite and PostgreSQL
- **Face Recognition**: Adjust matching tolerance and detection confidence
- **File Storage**: Configure upload directories and size limits
- **CCTV Integration**: Set sync intervals and API endpoints

## Database Schema

### Missing Persons Table
- Personal information (name, age, gender, description)
- Last seen details (location, date)
- Contact information (reporter details)
- Face encoding (for matching)
- Status tracking (missing, found, searching, closed)

### Match Records Table
- Reference to missing person
- Match confidence score
- Location and timestamp
- Verification status
- Source information

### CCTV Schedules Table
- Search scheduling and prioritization
- Status tracking (pending, active, paused, completed)
- Time tracking (created, started, completed)
- Results tracking (matches found)

## Production Deployment

### Using PostgreSQL

1. Install PostgreSQL
2. Create database: `createdb missing_persons`
3. Update `.env`:
   ```
   DATABASE_URL=postgresql://username:password@localhost:5432/missing_persons
   ```
4. Install psycopg2: `pip install psycopg2-binary`

### Security Considerations

- Change `CORS_ORIGINS` in production
- Use HTTPS for API communication
- Implement authentication/authorization
- Secure file upload directory
- Regular database backups

## Troubleshooting

### No face detected in image
- Ensure image is clear and face is visible
- Try different lighting conditions
- Image should be at least 200x200 pixels

### Database connection errors
- Check DATABASE_URL in .env
- Ensure database server is running (if using PostgreSQL)
- Check file permissions for SQLite database

### Import errors
- Activate virtual environment: `venv\Scripts\activate`
- Reinstall dependencies: `pip install -r requirements.txt`

## License

This project is for educational and non-commercial use.

## Support

For issues or questions, please check the API documentation at `/docs` or review the code comments.
