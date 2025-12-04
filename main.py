import cv2
import os
import time
import numpy as np
from deepface import DeepFace
from concurrent.futures import ThreadPoolExecutor
import threading

REFERENCE_IMAGES_DIR = "reference_images"
MODEL_NAME = "Facenet512"
DETECTOR_BACKEND = "opencv"
FRAME_PROCESS_INTERVAL = 0.3  
FRAME_SKIP = 2  
DISTANCE_THRESHOLD = 0.6 
latest_frame = None
processed_results = None
frame_lock = threading.Lock()
processing = False

def check_reference_images(reference_dir):
    if not os.path.exists(reference_dir):
        print(f"[ERROR] Reference images directory not found at: {reference_dir}")
        print("[INFO] Please create it and add at least one image of the person to find.")
        return False
    
    image_files = [f for f in os.listdir(reference_dir) 
                   if f.lower().endswith(('.png', '.jpg', '.jpeg'))]
    if not image_files:
        print(f"[ERROR] No images found in the reference directory: {reference_dir}")
        return False
        
    print(f"[INFO] Found {len(image_files)} reference images.")
    return True

def precompute_reference_embeddings(reference_dir, model_name):
    print("[INFO] Pre-computing reference embeddings...")
    reference_embeddings = []
    image_files = [f for f in os.listdir(reference_dir) 
                   if f.lower().endswith(('.png', '.jpg', '.jpeg'))]
    
    for img_file in image_files:
        img_path = os.path.join(reference_dir, img_file)
        try:
            embedding_objs = DeepFace.represent(
                img_path=img_path,
                model_name=model_name,
                detector_backend=DETECTOR_BACKEND,
                enforce_detection=False
            )
            if embedding_objs:
                reference_embeddings.append({
                    'embedding': embedding_objs[0]['embedding'],
                    'filename': img_file
                })
                print(f"[INFO] Loaded embedding for {img_file}")
        except Exception as e:
            print(f"[WARNING] Could not process {img_file}: {e}")
    
    return reference_embeddings

def cosine_distance(embedding1, embedding2):
    return 1 - np.dot(embedding1, embedding2) / (
        np.linalg.norm(embedding1) * np.linalg.norm(embedding2)
    )

def process_frame_async(frame, reference_embeddings, model_name):
    global processed_results, processing
    
    processing = True
    results = []
    
    try:
        small_frame = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5)
        
        face_objs = DeepFace.represent(
            img_path=small_frame,
            model_name=model_name,
            detector_backend=DETECTOR_BACKEND,
            enforce_detection=False
        )
        
        for face_obj in face_objs:
            face_embedding = face_obj['embedding']
            facial_area = face_obj['facial_area']
            
            x = facial_area['x'] * 2
            y = facial_area['y'] * 2
            w = facial_area['w'] * 2
            h = facial_area['h'] * 2
            
            min_distance = float('inf')
            matched_file = None
            
            for ref in reference_embeddings:
                distance = cosine_distance(face_embedding, ref['embedding'])
                if distance < min_distance:
                    min_distance = distance
                    matched_file = ref['filename']
            
            if min_distance < DISTANCE_THRESHOLD:
                results.append({
                    'box': (int(x), int(y), int(w), int(h)),
                    'distance': min_distance,
                    'matched_file': matched_file
                })
    
    except Exception as e:
        pass 
    
    with frame_lock:
        processed_results = results
        processing = False

def draw_results(frame, results):
    if results:
        for result in results:
            x, y, w, h = result['box']
            distance = result['distance']
            matched_file = result['matched_file']
            
            cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 3)
            
            confidence = int((1 - distance) * 100)
            label = f"TARGET FOUND ({confidence}%)"
            
            (label_w, label_h), _ = cv2.getTextSize(
                label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2
            )
            cv2.rectangle(frame, (x, y - label_h - 10), 
                         (x + label_w, y), (0, 255, 0), cv2.FILLED)
            
            cv2.putText(frame, label, (x, y - 5), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
            
            print(f"[MATCH] Found target person (Confidence: {confidence}%, "
                  f"Match: {matched_file})")
    
    return frame

def main():
    global latest_frame, processed_results, processing
    
    if not check_reference_images(REFERENCE_IMAGES_DIR):
        return

    print(f"[INFO] Initializing the '{MODEL_NAME}' model...")
    try:
        DeepFace.build_model(MODEL_NAME)
        print("[INFO] Model initialized successfully.")
    except Exception as e:
        print(f"[ERROR] Could not build the model: {e}")
        return
    
    reference_embeddings = precompute_reference_embeddings(
        REFERENCE_IMAGES_DIR, MODEL_NAME
    )
    
    if not reference_embeddings:
        print("[ERROR] Could not load any reference embeddings.")
        return
    
    print(f"[INFO] Loaded {len(reference_embeddings)} reference embeddings.")

    print("[INFO] Starting video stream...")
    video_capture = cv2.VideoCapture(0)
    
    video_capture.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    video_capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    video_capture.set(cv2.CAP_PROP_FPS, 30)

    if not video_capture.isOpened():
        print("[ERROR] Could not open webcam.")
        return

    last_process_time = 0
    frame_count = 0
    executor = ThreadPoolExecutor(max_workers=1)
    fps_start_time = time.time()
    fps_frame_count = 0
    current_fps = 0

    print("[INFO] Press 'q' to quit.")
    
    while True:
        ret, frame = video_capture.read()
        if not ret:
            print("[ERROR] Failed to grab frame.")
            break

        frame_count += 1
        current_time = time.time()
        
        fps_frame_count += 1
        if current_time - fps_start_time > 1.0:
            current_fps = fps_frame_count / (current_time - fps_start_time)
            fps_frame_count = 0
            fps_start_time = current_time
        
        if (frame_count % FRAME_SKIP == 0 and 
            current_time - last_process_time > FRAME_PROCESS_INTERVAL and 
            not processing):
            
            last_process_time = current_time
            executor.submit(process_frame_async, frame.copy(), 
                          reference_embeddings, MODEL_NAME)
        
        with frame_lock:
            if processed_results is not None:
                frame = draw_results(frame, processed_results)
        
        cv2.putText(frame, f"FPS: {current_fps:.1f}", (10, 30),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
        
        status = "Processing..." if processing else "Ready"
        cv2.putText(frame, status, (10, 60),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
        
        cv2.imshow('Face Recognition - Press Q to Quit', frame)

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    print("[INFO] Shutting down...")
    executor.shutdown(wait=True)
    video_capture.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()
