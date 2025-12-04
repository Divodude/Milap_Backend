"""
API-Integrated CCTV Tracking System for Missing Persons
This version uses DeepFace for both detection and recognition, with async processing.
"""
import cv2
import numpy as np
import os
import requests
import json
import threading
import time
from deepface import DeepFace
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from datetime import datetime
from config import settings

# --- Configuration ---
API_BASE_URL = "http://localhost:8000/api"  # Change this to your API server URL
CCTV_SOURCE_ID = "CCTV-WEBCAM-01"  # Identifier for this camera
SYNC_INTERVAL = 30  # Seconds between API syncs

# DeepFace Settings
MODEL_NAME = "Facenet512"
DETECTOR_BACKEND = "opencv"
FRAME_PROCESS_INTERVAL = 0.3  # Seconds between processing frames
FRAME_SKIP = 2  # Skip frames for display performance
DISTANCE_THRESHOLD = 0.6  # Cosine distance threshold (lower is better match)

# Global state for async processing
processed_results = None
frame_lock = threading.Lock()
processing = False


class MissingPersonTracker:
    """Manages missing person data and API communication"""
    
    def __init__(self):
        self.active_searches = []  # List of {person_id, name, embedding, ...}
        self.last_sync = None
        self.match_cooldown = {}  # {person_id: timestamp}
        
    def sync_with_api(self):
        """Fetch active searches from API"""
        try:
            response = requests.get(f"{API_BASE_URL}/cctv/active", timeout=5)
            
            if response.status_code == 200:
                searches = response.json()
                
                new_searches = []
                for search in searches:
                    try:
                        # Convert encoding from JSON string to numpy array
                        encoding_list = json.loads(search['face_encoding'])
                        encoding_array = np.array(encoding_list)
                        
                        new_searches.append({
                            'person_id': search['person_id'],
                            'name': search['person_name'],
                            'embedding': encoding_array,
                            'schedule_id': search['schedule_id'],
                            'priority': search.get('priority', 1),
                            'image_path': search.get('image_path')
                        })
                    except Exception as e:
                        print(f"[WARNING] Failed to parse search data for {search.get('person_name')}: {e}")
                
                self.active_searches = new_searches
                self.last_sync = datetime.now()
                print(f"[INFO] Synced with API: {len(self.active_searches)} active searches")
                
                # Update last_checked timestamp for all schedules
                for search in searches:
                    self._update_schedule_check(search['schedule_id'])
                
            else:
                print(f"[WARNING] Failed to sync with API: {response.status_code}")
                
        except requests.exceptions.RequestException as e:
            print(f"[ERROR] API connection error: {e}")
    
    def _update_schedule_check(self, schedule_id):
        """Update the last_checked timestamp for a schedule"""
        try:
            requests.put(
                f"{API_BASE_URL}/cctv/schedule/{schedule_id}",
                json={"last_checked": datetime.utcnow().isoformat()},
                timeout=5
            )
        except Exception as e:
            # Silently fail for minor updates
            pass
    
    def report_match(self, person_id, confidence_score, frame_image=None):
        """Report a match to the API"""
        
        # Cooldown check - don't report same person within 60 seconds
        current_time = time.time()
        if person_id in self.match_cooldown:
            if current_time - self.match_cooldown[person_id] < 60:
                return  # Skip duplicate report
        
        try:
            # Find person info
            person_info = next((p for p in self.active_searches if p['person_id'] == person_id), None)
            if not person_info:
                return
            
            # Save frame image if provided
            image_path = None
            if frame_image is not None:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                image_filename = f"match_{person_id}_{timestamp}.jpg"
                image_dir = settings.UPLOAD_DIR / "cctv_matches"
                image_dir.mkdir(parents=True, exist_ok=True)
                image_path = image_dir / image_filename
                cv2.imwrite(str(image_path), frame_image)
            
            # Prepare match data
            files = {}
            if image_path and image_path.exists():
                files['image'] = open(str(image_path), 'rb')
            
            data = {
                'location': f"CCTV Camera: {CCTV_SOURCE_ID}",
                'source': CCTV_SOURCE_ID,
                'save_matches': True
            }
            
            # Report to API
            response = requests.post(
                f"{API_BASE_URL}/match",
                data=data,
                files=files if files else None,
                timeout=10
            )
            
            if files:
                files['image'].close()
            
            if response.status_code == 200:
                result = response.json()
                print(f"[SUCCESS] Match reported for {person_info['name']}")
                print(f"         Confidence: {confidence_score:.2%}")
                
                # Update cooldown
                self.match_cooldown[person_id] = current_time
                
                # Update schedule matches count
                schedule_id = person_info['schedule_id']
                self._increment_schedule_matches(schedule_id)
            else:
                print(f"[WARNING] Failed to report match: {response.status_code}")
                
        except Exception as e:
            print(f"[ERROR] Failed to report match: {e}")
    
    def _increment_schedule_matches(self, schedule_id):
        """Increment the matches_found counter for a schedule"""
        try:
            response = requests.get(f"{API_BASE_URL}/cctv/schedule/{schedule_id}", timeout=5)
            if response.status_code == 200:
                schedule = response.json()
                current_count = schedule.get('matches_found', 0)
                
                requests.put(
                    f"{API_BASE_URL}/cctv/schedule/{schedule_id}",
                    json={"matches_found": current_count + 1},
                    timeout=5
                )
        except Exception:
            pass


def cosine_distance(embedding1, embedding2):
    """Calculate cosine distance between two embeddings"""
    return 1 - np.dot(embedding1, embedding2) / (
        np.linalg.norm(embedding1) * np.linalg.norm(embedding2)
    )


def process_frame_async(frame, tracker):
    """Process frame for face detection and recognition in background thread"""
    global processed_results, processing
    
    processing = True
    results = []
    
    try:
        # Resize for faster processing
        small_frame = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5)
        
        # Detect and represent faces
        # enforce_detection=False prevents error if no face found
        face_objs = DeepFace.represent(
            img_path=small_frame,
            model_name=MODEL_NAME,
            detector_backend=DETECTOR_BACKEND,
            enforce_detection=False
        )
        
        for face_obj in face_objs:
            face_embedding = face_obj['embedding']
            facial_area = face_obj['facial_area']
            
            # Scale coordinates back to original frame size
            x = facial_area['x'] * 2
            y = facial_area['y'] * 2
            w = facial_area['w'] * 2
            h = facial_area['h'] * 2
            
            min_distance = float('inf')
            best_match_person = None
            
            # Compare with active searches
            for person in tracker.active_searches:
                distance = cosine_distance(face_embedding, person['embedding'])
                if distance < min_distance:
                    min_distance = distance
                    best_match_person = person
            
            # Check if match is good enough
            if min_distance < DISTANCE_THRESHOLD and best_match_person:
                confidence = 1 - min_distance
                results.append({
                    'box': (int(x), int(y), int(w), int(h)),
                    'distance': min_distance,
                    'confidence': confidence,
                    'person': best_match_person
                })
                
                # Report match (will handle cooldown internally)
                # We need to pass the face region or full frame
                # Here we pass full frame, report_match can crop if needed or save full
                # But report_match in this version expects frame_image to be saved directly
                # Let's crop the face for the report
                face_img = frame[int(y):int(y+h), int(x):int(x+w)]
                if face_img.size > 0:
                    tracker.report_match(best_match_person['person_id'], confidence, face_img)
    
    except Exception as e:
        # DeepFace raises exception if no face found and enforce_detection=True
        # With enforce_detection=False, it might still raise generic errors
        pass
    
    with frame_lock:
        processed_results = results
        processing = False


def sync_worker(tracker):
    """Background thread to periodically sync with API"""
    while True:
        tracker.sync_with_api()
        time.sleep(SYNC_INTERVAL)


def draw_results(frame, results):
    """Draw bounding boxes and labels on frame"""
    if results:
        for result in results:
            x, y, w, h = result['box']
            confidence = result['confidence']
            person_name = result['person']['name']
            
            # Green box for match
            color = (0, 255, 0)
            
            cv2.rectangle(frame, (x, y), (x + w, y + h), color, 3)
            
            label = f"{person_name} ({confidence:.0%})"
            
            (label_w, label_h), _ = cv2.getTextSize(
                label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2
            )
            cv2.rectangle(frame, (x, y - label_h - 10), 
                         (x + label_w, y), color, cv2.FILLED)
            
            cv2.putText(frame, label, (x, y - 5), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
            
    return frame


def main():
    global processed_results, processing
    
    print("="*60)
    print("Missing Person CCTV Tracking System (DeepFace Integrated)")
    print("="*60)
    
    # Initialize tracker
    tracker = MissingPersonTracker()
    
    # Initial sync
    print("[INFO] Performing initial API sync...")
    tracker.sync_with_api()
    
    if not tracker.active_searches:
        print("[WARNING] No active searches found in API")
        print("[INFO] Add missing persons and create CCTV schedules via API")
    
    # Start background sync thread
    sync_thread = threading.Thread(target=sync_worker, args=(tracker,), daemon=True)
    sync_thread.start()
    print(f"[INFO] Background sync started (interval: {SYNC_INTERVAL}s)")
    
    # Initialize DeepFace model (warmup)
    print(f"[INFO] Initializing {MODEL_NAME} model...")
    try:
        DeepFace.build_model(MODEL_NAME)
        print("[INFO] Model initialized successfully.")
    except Exception as e:
        print(f"[ERROR] Could not build model: {e}")
        return

    # Start video capture
    print("[INFO] Starting video stream...")
    video_capture = cv2.VideoCapture(0)
    
    # Set resolution
    video_capture.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    video_capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    video_capture.set(cv2.CAP_PROP_FPS, 30)
    
    if not video_capture.isOpened():
        print("[ERROR] Could not open webcam.")
        return
    
    print("[INFO] System ready. Press 'q' to quit.")
    print("="*60)
    
    last_process_time = 0
    frame_count = 0
    executor = ThreadPoolExecutor(max_workers=1)
    
    # FPS calculation
    fps_start_time = time.time()
    fps_frame_count = 0
    current_fps = 0
    
    try:
        while True:
            ret, frame = video_capture.read()
            if not ret:
                print("[ERROR] Failed to grab frame.")
                break
            
            frame_count += 1
            current_time = time.time()
            
            # FPS Calculation
            fps_frame_count += 1
            if current_time - fps_start_time > 1.0:
                current_fps = fps_frame_count / (current_time - fps_start_time)
                fps_frame_count = 0
                fps_start_time = current_time
            
            # Async processing
            if (frame_count % FRAME_SKIP == 0 and 
                current_time - last_process_time > FRAME_PROCESS_INTERVAL and 
                not processing and 
                tracker.active_searches):
                
                last_process_time = current_time
                executor.submit(process_frame_async, frame.copy(), tracker)
            
            # Draw results
            with frame_lock:
                if processed_results:
                    frame = draw_results(frame, processed_results)
            
            # Draw UI overlays
            cv2.putText(frame, f"FPS: {current_fps:.1f}", (10, 30),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
            
            status = "Scanning..." if processing else "Ready"
            cv2.putText(frame, status, (10, 60),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
            
            active_count = len(tracker.active_searches)
            cv2.putText(frame, f"Targets: {active_count}", (10, 90),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
            
            cv2.imshow('CCTV - Missing Person Tracker', frame)
            
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
                
    finally:
        print("[INFO] Shutting down...")
        executor.shutdown(wait=False)
        video_capture.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
