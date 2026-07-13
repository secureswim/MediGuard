"""Medication management routes."""
from fastapi import APIRouter, Depends, HTTPException, status
from typing import List
from bson import ObjectId
from datetime import datetime

from app.database import get_database
from app.routes.auth import get_current_user
from app.models.user import UserInDB
from app.models.medication import (
    MedicationCreate, MedicationResponse, MedicationInDB
)

router = APIRouter(prefix="/api/medications", tags=["Medications"])


@router.get("", response_model=List[MedicationResponse])
async def get_medications(current_user: UserInDB = Depends(get_current_user)):
    """Get all medications for current user."""
    db = get_database()
    
    medications = []
    async for med in db.medications.find({"user_id": current_user.id}):
        medications.append(MedicationResponse(
            id=str(med["_id"]),
            name=med["name"],
            brand_name=med.get("brand_name"),
            ingredients=med.get("ingredients", []),
            drugbank_ids=med.get("drugbank_ids", []),
            created_at=med.get("created_at", datetime.utcnow())
        ))
    
    return medications


@router.post("", response_model=MedicationResponse)
async def add_medication(
    medication: MedicationCreate,
    current_user: UserInDB = Depends(get_current_user)
):
    """Add a new medication."""
    db = get_database()
    
    # Check if medication already exists for user
    existing = await db.medications.find_one({
        "user_id": current_user.id,
        "name": {"$regex": f"^{medication.name}$", "$options": "i"}
    })
    
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Medication already exists in your list"
        )
    
    # Create medication document
    med_doc = {
        "user_id": current_user.id,
        "name": medication.name,
        "brand_name": medication.brand_name,
        "ingredients": medication.ingredients,
        "drugbank_ids": medication.drugbank_ids,
        "created_at": datetime.utcnow()
    }
    
    result = await db.medications.insert_one(med_doc)
    
    # Update user's medication list
    await db.users.update_one(
        {"_id": ObjectId(current_user.id)},
        {"$push": {"medications": str(result.inserted_id)}}
    )
    
    return MedicationResponse(
        id=str(result.inserted_id),
        name=medication.name,
        brand_name=medication.brand_name,
        ingredients=medication.ingredients,
        drugbank_ids=medication.drugbank_ids,
        created_at=med_doc["created_at"]
    )


@router.delete("/{medication_id}")
async def delete_medication(
    medication_id: str,
    current_user: UserInDB = Depends(get_current_user)
):
    """Delete a medication."""
    db = get_database()
    
    # Verify ownership
    medication = await db.medications.find_one({
        "_id": ObjectId(medication_id),
        "user_id": current_user.id
    })
    
    if not medication:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Medication not found"
        )
    
    # Delete medication
    await db.medications.delete_one({"_id": ObjectId(medication_id)})
    
    # Remove from user's list
    await db.users.update_one(
        {"_id": ObjectId(current_user.id)},
        {"$pull": {"medications": medication_id}}
    )
    
    return {"message": "Medication deleted successfully"}
