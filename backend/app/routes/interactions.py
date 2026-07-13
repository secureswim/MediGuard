"""Drug interaction checking routes."""
from fastapi import APIRouter, Depends, HTTPException
from typing import List
from bson import ObjectId

from app.database import get_database
from app.routes.auth import get_current_user
from app.models.user import UserInDB
from app.models.medication import (
    InteractionCheckRequest, InteractionCheckResponse, InteractionResult
)
from app.services.mapping_service import map_medicine_to_drugbank
from app.services.interaction_service import predict_interaction, check_drug_exists
from app.services.llm_service import generate_interaction_description

router = APIRouter(prefix="/api/interactions", tags=["Interactions"])


@router.post("/check", response_model=InteractionCheckResponse)
async def check_interactions(
    request: InteractionCheckRequest,
    current_user: UserInDB = Depends(get_current_user)
):
    """
    Check a medicine for interactions with user's existing medications.
    Flow:
    1. Map medicine name to ingredients and DrugBank IDs
    2. Get user's existing medications with their DrugBank IDs
    3. Predict interactions using GNN model
    4. Generate LLM descriptions for significant interactions
    """
    db = get_database()
    
    # Step 1: Map the new medicine to DrugBank IDs
    ingredients, drugbank_ids = await map_medicine_to_drugbank(request.medicine_name)
    
    # Also include any provided DrugBank IDs
    if request.drugbank_ids:
        drugbank_ids = list(set(drugbank_ids + request.drugbank_ids))
    
    if not drugbank_ids:
        return InteractionCheckResponse(
            medicine_name=request.medicine_name,
            ingredients=ingredients,
            drugbank_ids=[],
            interactions=[],
            can_add=True
        )
    
    # Step 2: Get user's existing medications
    existing_meds = []
    async for med in db.medications.find({"user_id": current_user.id}):
        for db_id in med.get("drugbank_ids", []):
            existing_meds.append({
                "name": med["name"],
                "drugbank_id": db_id
            })
    
    if not existing_meds:
        return InteractionCheckResponse(
            medicine_name=request.medicine_name,
            ingredients=ingredients,
            drugbank_ids=drugbank_ids,
            interactions=[],
            can_add=True
        )
    
    # Step 3: Check interactions with GNN model
    interactions = []
    has_serious_interaction = False
    
    for new_drug_id in drugbank_ids:
        # Check if drug exists in model
        if not check_drug_exists(new_drug_id):
            continue
        
        for existing_med in existing_meds:
            existing_drug_id = existing_med["drugbank_id"]
            
            if not check_drug_exists(existing_drug_id):
                continue
            
            if new_drug_id == existing_drug_id:
                continue  # Same drug
            
            # Predict interaction
            result = predict_interaction(new_drug_id, existing_drug_id)
            
            if result.get("error"):
                continue
            
            # Only include if there's a potential interaction
            if result["has_interaction"] or result["probability"] > 0.3:
                # Generate LLM description for significant interactions
                description = None
                if result["probability"] > 0.5:
                    try:
                        description = await generate_interaction_description(
                            request.medicine_name,
                            existing_med["name"],
                            result["probability"]
                        )
                    except Exception as e:
                        print(f"LLM description error: {e}")
                        description = f"Potential interaction detected between {request.medicine_name} and {existing_med['name']}. Consult your healthcare provider."
                
                if result["probability"] > 0.7:
                    has_serious_interaction = True
                
                interactions.append(InteractionResult(
                    drug_a=new_drug_id,
                    drug_b=existing_drug_id,
                    drug_a_name=request.medicine_name,
                    drug_b_name=existing_med["name"],
                    probability=result["probability"],
                    has_interaction=result["has_interaction"],
                    confidence_level=result["confidence_level"],
                    description=description
                ))
    
    # Sort by probability descending
    interactions.sort(key=lambda x: x.probability, reverse=True)
    
    return InteractionCheckResponse(
        medicine_name=request.medicine_name,
        ingredients=ingredients,
        drugbank_ids=drugbank_ids,
        interactions=interactions,
        can_add=not has_serious_interaction  # Allow adding if no serious interactions
    )


@router.post("/check-manual")
async def check_interactions_manual(
    medicine_name: str,
    current_user: UserInDB = Depends(get_current_user)
):
    """
    Simplified endpoint to check interactions by medicine name.
    Automatically maps and checks against existing medications.
    """
    request = InteractionCheckRequest(medicine_name=medicine_name)
    return await check_interactions(request, current_user)
