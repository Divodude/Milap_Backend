# Quick Start Guide - Missing Person API System

## Installation (Windows)

### 1. Install dlib (Required for face recognition)

```powershell
# Download and install pre-built dlib wheel
pip install https://github.com/z-mahmud22/Dlib_Windows_Python3.x/raw/main/dlib-19.24.1-cp311-cp311-win_amd64.whl

# If Python 3.10, use:
# pip install https://github.com/z-mahmud22/Dlib_Windows_Python3.x/raw/main/dlib-19.24.1-cp310-cp310-win_amd64.whl

# If Python 3.9, use:
# pip install https://github.com/z-mahmud22/Dlib_Windows_Python3.x/raw/main/dlib-19.24.1-cp39-cp39-win_amd64.whl
```

### 2. Install Dependencies

```powershell
cd "d:\Missing person"
.\venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Start API Server

```powershell
python api.py
```

### 4. Access API Documentation

Open browser: **http://localhost:8000/docs**

---

## Common Commands

### Start API Server
```powershell
python api.py
```

### Start CCTV System (Standalone)
```powershell
python main.py
```

### Start CCTV System (API-Integrated)
```powershell
# First start API server in another terminal
python main_api_integrated.py
```

---

## Quick API Test

### Using Python

```python
import requests

# 1. Add a missing person
with open("photo.jpg", "rb") as img:
    response = requests.post(
        "http://localhost:8000/api/missing-persons",
        data={"name": "John Doe", "age": 25},
        files={"image": img}
    )
    person = response.json()
    print(f"Added: {person['name']} (ID: {person['id']})")

# 2. List all missing persons
persons = requests.get("http://localhost:8000/api/missing-persons").json()
for p in persons:
    print(f"- {p['name']}: {p['status']}")

# 3. Search for a match
with open("search.jpg", "rb") as img:
    response = requests.post(
        "http://localhost:8000/api/match",
        files={"image": img}
    )
    matches = response.json()
    print(f"Found {matches['total_matches']} matches")

# 4. Schedule CCTV search
schedule = requests.post(
    "http://localhost:8000/api/cctv/schedule",
    json={"missing_person_id": 1, "priority": 3}
).json()

# 5. Activate schedule
requests.put(
    f"http://localhost:8000/api/cctv/schedule/{schedule['id']}", 
    json={"status": "active"}
)
```

### Using curl

```bash
# Add missing person
curl -X POST "http://localhost:8000/api/missing-persons" \
  -F "name=John Doe" \
  -F "age=25" \
  -F "image=@photo.jpg"

# List missing persons
curl http://localhost:8000/api/missing-persons

# Search for match
curl -X POST "http://localhost:8000/api/match" \
  -F "image=@search.jpg"
```

---

## Project Files

| File | Purpose |
|------|---------|
| `api.py` | Main FastAPI application - start this first |
| `main_api_integrated.py` | CCTV system with API integration |
| `main.py` | Original standalone CCTV system |
| `config.py` | Configuration settings |
| `models.py` | Database models |
| `schemas.py` | Request/response validation |
| `utils.py` | Helper functions |

---

## Troubleshooting

### Error: "Failed to build dlib"
**Solution**: Install pre-built wheel (see Installation step 1)

### Error: "No face detected"
**Solution**: 
- Use clear, well-lit photos
- Face must be visible and facing camera
- Minimum 200x200 pixels

### Error: "Could not connect to database"
**Solution**: Database auto-creates on first run. Check file permissions.

### API not starting
**Solution**: 
```powershell
# Check if port 8000 is in use
netstat -ano | findstr :8000

# Use different port
python api.py --port 8001
```

---

## Next Steps

1. Install dlib using pre-built wheel
2. Start API server: `python api.py`
3. Open http://localhost:8000/docs
4. Test endpoints using Swagger UI
5. Connect your frontend application
6. Start CCTV system for automated monitoring

**Full Documentation**: See [README.md](file:///d:/Missing%20person/README.md)
