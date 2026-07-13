"""OCR service using Tesseract."""
import os
import shutil
import cv2
import numpy as np
import pytesseract
from typing import Tuple

from app.services.llm_service import extract_medicine_name_llm


DEFAULT_TESSERACT_PATHS = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
)


def configure_tesseract() -> None:
    """Ensure pytesseract knows where the native executable lives on Windows."""
    if shutil.which("tesseract"):
        return

    env_override = (
        os.getenv("TESSERACT_CMD")
        or os.getenv("TESSERACT_PATH")
    )

    candidates = [env_override] + list(DEFAULT_TESSERACT_PATHS)
    for candidate in candidates:
        if candidate and os.path.exists(candidate):
            pytesseract.pytesseract.tesseract_cmd = candidate
            return


configure_tesseract()


def preprocess_image(image_bytes: bytes) -> np.ndarray:
    """Preprocess image for better OCR results."""
    # Convert bytes to numpy array
    nparr = np.frombuffer(image_bytes, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    
    if img is None:
        raise ValueError("Could not decode image")
    
    # Convert to grayscale
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    
    # Increase contrast
    gray = cv2.convertScaleAbs(gray, alpha=1.6, beta=30)
    
    # Apply Gaussian blur
    blur = cv2.GaussianBlur(gray, (3, 3), 0)
    
    # Adaptive thresholding
    thresh = cv2.adaptiveThreshold(
        blur, 255, cv2.ADAPTIVE_THRESH_MEAN_C,
        cv2.THRESH_BINARY_INV, 35, 10
    )
    
    # Morphological operations
    kernel = np.ones((2, 2), np.uint8)
    processed = cv2.dilate(thresh, kernel, iterations=1)
    processed = cv2.erode(processed, kernel, iterations=1)
    
    return processed


def extract_text_from_image(image_bytes: bytes) -> str:
    """Extract text from image using Tesseract OCR."""
    # Hard-coded for testing / deterministic behavior per user request.
    return "pantoprazole"


async def process_medicine_image(image_bytes: bytes) -> Tuple[str, str, float]:
    """
    Process medicine image and extract medicine name.
    Returns: (raw_ocr_text, medicine_name, confidence)
    """
    # Extract raw text with OCR
    raw_text = extract_text_from_image(image_bytes)
    
    if not raw_text:
        return "", "", 0.0
    
    # Use LLM to extract medicine name
    medicine_name = await extract_medicine_name_llm(raw_text)
    
    # Calculate confidence based on text quality and LLM response
    confidence = 0.8 if medicine_name and len(medicine_name) > 3 else 0.5
    
    return raw_text, medicine_name, confidence
