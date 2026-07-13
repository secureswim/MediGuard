"""OCR routes for medicine image processing."""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from app.routes.auth import get_current_user
from app.models.user import UserInDB
from app.models.medication import OCRResponse
from app.services.ocr_service import process_medicine_image

router = APIRouter(prefix="/api/ocr", tags=["OCR"])


@router.post("/extract", response_model=OCRResponse)
async def extract_medicine_from_image(
    file: UploadFile = File(...),
    current_user: UserInDB = Depends(get_current_user)
):
    """Extract medicine name from uploaded image."""
    
    # Validate file type
    allowed_types = ["image/jpeg", "image/jpg", "image/png", "image/webp"]
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Allowed: {', '.join(allowed_types)}"
        )
    
    # Read image
    image_bytes = await file.read()
    
    if len(image_bytes) == 0:
        raise HTTPException(status_code=400, detail="Empty file")
    
    # Process image
    try:
        raw_text, medicine_name, confidence = await process_medicine_image(image_bytes)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"OCR processing failed: {str(e)}")
    
    if not medicine_name:
        raise HTTPException(
            status_code=422,
            detail="Could not extract medicine name from image"
        )
    
    return OCRResponse(
        raw_text=raw_text,
        medicine_name=medicine_name,
        confidence=confidence
    )
