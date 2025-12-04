"""
Utility functions for image processing and face recognition
"""
import os
import json
import uuid
import shutil
from pathlib import Path
from typing import List, Tuple, Optional
import numpy as np
from PIL import Image
from fastapi import UploadFile, HTTPException
from config import settings


def validate_image_file(file: UploadFile) -> bool:
    """
    Validate uploaded image file.
    
    Args:
        file: Uploaded file object
        
    Returns:
        True if valid, raises HTTPException otherwise
    """
    # Check file extension
    file_ext = Path(file.filename).suffix.lower()
    if file_ext not in settings.ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Allowed types: {', '.join(settings.ALLOWED_EXTENSIONS)}"
        )
    
    # Check file size (if available)
    if hasattr(file, 'size') and file.size and file.size > settings.MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Maximum size: {settings.MAX_UPLOAD_SIZE // (1024*1024)}MB"
        )
    
    return True


async def save_upload_file(upload_file: UploadFile, subdirectory: str = "uploads") -> str:
    """
    Save uploaded file to disk.
    
    Args:
        upload_file: Uploaded file object
        subdirectory: Subdirectory within upload directory
        
    Returns:
        Path to saved file (relative to project root)
    """
    # Validate file
    validate_image_file(upload_file)
    
    # Create subdirectory if needed
    save_dir = settings.UPLOAD_DIR / subdirectory
    save_dir.mkdir(parents=True, exist_ok=True)
    
    # Generate unique filename
    file_ext = Path(upload_file.filename).suffix.lower()
    unique_filename = f"{uuid.uuid4()}{file_ext}"
    file_path = save_dir / unique_filename
    
    # Save file
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(upload_file.file, buffer)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save file: {str(e)}")
    finally:
        upload_file.file.close()
    
    # Return relative path
    return str(file_path.relative_to(settings.BASE_DIR))


def delete_file(file_path: str) -> bool:
    """
    Delete a file from disk.
    
    Args:
        file_path: Path to file (relative to project root)
        
    Returns:
        True if deleted successfully
    """
    try:
        full_path = settings.BASE_DIR / file_path
        if full_path.exists():
            full_path.unlink()
            return True
    except Exception as e:
        print(f"[WARNING] Failed to delete file {file_path}: {e}")
    return False


def get_face_encoding(image_path: str) -> Optional[List[float]]:
    """
    Extract face encoding from an image using DeepFace.
    
    Args:
        image_path: Path to image file (relative to project root)
        
    Returns:
        Face encoding as list of floats, or None if no face found
    """
    try:
        full_path = settings.BASE_DIR / image_path
        
        # Use DeepFace to get face embedding
        from deepface import DeepFace
        
        embedding_objs = DeepFace.represent(
            img_path=str(full_path),
            model_name="Facenet512",
            detector_backend="opencv",
            enforce_detection=False
        )
        
        if embedding_objs and len(embedding_objs) > 0:
            # Return first face encoding as list
            return embedding_objs[0]['embedding']
        else:
            print(f"[WARNING] No face detected in {image_path}")
            return None
            
    except Exception as e:
        print(f"[ERROR] Failed to get face encoding from {image_path}: {e}")
        return None


def encoding_to_json(encoding: List[float]) -> str:
    """
    Convert face encoding to JSON string for database storage.
    
    Args:
        encoding: Face encoding as list of floats
        
    Returns:
        JSON string
    """
    return json.dumps(encoding)


def encoding_from_json(encoding_json: str) -> np.ndarray:
    """
    Convert JSON string back to numpy array.
    
    Args:
        encoding_json: JSON string of face encoding
        
    Returns:
        Numpy array
    """
    return np.array(json.loads(encoding_json))


def compare_faces(known_encoding: str, unknown_image_path: str, tolerance: float = None) -> Tuple[bool, float]:
    """
    Compare a known face encoding with a face in an unknown image.
    
    Args:
        known_encoding: JSON string of known face encoding
        unknown_image_path: Path to image to compare (relative to project root)
        tolerance: Match tolerance (lower is stricter)
        
    Returns:
        Tuple of (is_match, confidence_score)
    """
    if tolerance is None:
        tolerance = settings.FACE_MATCH_TOLERANCE
    
    try:
        # Load known encoding
        known_enc = encoding_from_json(known_encoding)
        
        # Get encoding from unknown image
        unknown_enc = get_face_encoding(unknown_image_path)
        
        if unknown_enc is None:
            return False, 0.0
        
        # Compare using cosine distance
        unknown_enc_array = np.array(unknown_enc)
        
        # Calculate cosine distance
        distance = 1 - np.dot(known_enc, unknown_enc_array) / (
            np.linalg.norm(known_enc) * np.linalg.norm(unknown_enc_array)
        )
        
        # Convert distance to confidence (0-1, higher is better)
        confidence = 1 - distance
        is_match = distance < tolerance
        
        return is_match, float(confidence)
        
    except Exception as e:
        print(f"[ERROR] Face comparison failed: {e}")
        return False, 0.0


def find_matches_in_database(unknown_image_path: str, missing_persons_data: List[dict], 
                             tolerance: float = None, top_k: int = 5) -> List[dict]:
    """
    Find matching faces in the database of missing persons.
    
    Args:
        unknown_image_path: Path to image to search for
        missing_persons_data: List of dicts with 'id', 'name', 'face_encoding', 'status'
        tolerance: Match tolerance
        top_k: Return top K matches
        
    Returns:
        List of match results sorted by confidence (highest first)
    """
    if tolerance is None:
        tolerance = settings.FACE_MATCH_TOLERANCE
    
    # Get encoding from uploaded image
    unknown_encoding = get_face_encoding(unknown_image_path)
    
    if unknown_encoding is None:
        raise HTTPException(status_code=400, detail="No face detected in uploaded image")
    
    matches = []
    unknown_enc_array = np.array(unknown_encoding)
    
    for person in missing_persons_data:
        if not person.get('face_encoding'):
            continue
        
        try:
            known_enc = encoding_from_json(person['face_encoding'])
            
            # Calculate cosine distance
            distance = 1 - np.dot(known_enc, unknown_enc_array) / (
                np.linalg.norm(known_enc) * np.linalg.norm(unknown_enc_array)
            )
            
            confidence = 1 - distance
            is_match = distance < tolerance
            
            if is_match or confidence > 0.5:  
                matches.append({
                    'missing_person_id': person['id'],
                    'person_name': person['name'],
                    'confidence_score': float(confidence),
                    'person_status': person['status']
                })
                
        except Exception as e:
            print(f"[WARNING] Failed to compare with person {person['id']}: {e}")
            continue
    
    # Sort by confidence (highest first) and return top K
    matches.sort(key=lambda x: x['confidence_score'], reverse=True)
    return matches[:top_k]


def optimize_image(image_path: str, max_size: Tuple[int, int] = (1024, 1024)) -> None:
    """
    Optimize image size for storage.
    
    Args:
        image_path: Path to image file (relative to project root)
        max_size: Maximum dimensions (width, height)
    """
    try:
        full_path = settings.BASE_DIR / image_path
        
        with Image.open(full_path) as img:
            # Convert to RGB if necessary
            if img.mode in ('RGBA', 'LA', 'P'):
                img = img.convert('RGB')
            
            # Resize if larger than max_size
            img.thumbnail(max_size, Image.Resampling.LANCZOS)
            
            # Save optimized image
            img.save(full_path, 'JPEG', quality=85, optimize=True)
            
    except Exception as e:
        print(f"[WARNING] Failed to optimize image {image_path}: {e}")
