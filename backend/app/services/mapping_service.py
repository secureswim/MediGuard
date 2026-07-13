"""Medicine mapping service - maps medicine names to ingredients and DrugBank IDs."""
import httpx
import pandas as pd
from typing import List, Dict, Optional, Tuple
import os
import re

from app.config import settings

# Cache for Indian medicine dataset
_indian_medicine_df: Optional[pd.DataFrame] = None


def load_indian_medicine_dataset() -> pd.DataFrame:
    """Load Indian Medicine Dataset (cached)."""
    global _indian_medicine_df
    
    if _indian_medicine_df is not None:
        return _indian_medicine_df
    
    csv_path = settings.indian_medicine_csv
    if not os.path.exists(csv_path):
        print(f"Warning: Indian Medicine Dataset not found at {csv_path}")
        return pd.DataFrame()
    
    _indian_medicine_df = pd.read_csv(csv_path, low_memory=False)
    print(f"Loaded Indian Medicine Dataset: {len(_indian_medicine_df)} medicines")
    return _indian_medicine_df


def extract_ingredient_name(composition: str) -> str:
    """Extract ingredient name from composition string like 'Amoxycillin (500mg)'."""
    if pd.isna(composition) or not composition:
        return ""
    # Remove dosage in parentheses
    name = re.sub(r'\s*\([^)]*\)', '', str(composition))
    return name.strip()


def search_indian_medicine(medicine_name: str) -> Dict:
    """Search Indian Medicine Dataset for a medicine."""
    df = load_indian_medicine_dataset()
    if df.empty:
        return {"found": False, "ingredients": [], "data": None}
    
    # Case-insensitive search
    medicine_lower = medicine_name.lower()
    
    # Try exact match first
    matches = df[df['name'].str.lower() == medicine_lower]
    
    # If no exact match, try partial match
    if matches.empty:
        matches = df[df['name'].str.lower().str.contains(medicine_lower, na=False)]
    
    if matches.empty:
        return {"found": False, "ingredients": [], "data": None}
    
    # Get first match
    match = matches.iloc[0]
    
    # Extract ingredients
    ingredients = []
    if pd.notna(match.get('short_composition1')):
        ing = extract_ingredient_name(match['short_composition1'])
        if ing:
            ingredients.append(ing)
    if pd.notna(match.get('short_composition2')):
        ing = extract_ingredient_name(match['short_composition2'])
        if ing:
            ingredients.append(ing)
    
    return {
        "found": True,
        "ingredients": ingredients,
        "data": {
            "name": match.get('name', ''),
            "manufacturer": match.get('manufacturer_name', ''),
            "price": match.get('price(₹)', ''),
            "type": match.get('type', '')
        }
    }


async def get_rxcui(medicine_name: str) -> Optional[str]:
    """Get RxCUI (RxNorm identifier) for a medicine name."""
    url = f"https://rxnav.nlm.nih.gov/REST/rxcui.json?name={medicine_name}"
    
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url)
            data = response.json()
            rxcui = data.get("idGroup", {}).get("rxnormId", [None])[0]
            return rxcui
    except Exception as e:
        print(f"RxNorm API error: {e}")
        return None


async def get_ingredients_from_rxnorm(rxcui: str) -> List[str]:
    """Get ingredients from RxNorm API."""
    if not rxcui:
        return []
    
    url = f"https://rxnav.nlm.nih.gov/REST/rxcui/{rxcui}/related.json?tty=IN"
    
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url)
            data = response.json()
            
            ingredients = set()
            related_group = data.get("relatedGroup", {})
            
            if "conceptGroup" in related_group:
                for group in related_group["conceptGroup"]:
                    if group.get("tty") == "IN":
                        concepts = group.get("conceptProperties", [])
                        for concept in concepts:
                            name = concept.get("name")
                            if name:
                                ingredients.add(name)
            
            return sorted(list(ingredients))
    except Exception as e:
        print(f"RxNorm ingredients error: {e}")
        return []


# DrugBank ID mapping (common drugs)
# This is a simplified mapping - in production, use a proper database
DRUGBANK_MAPPING = {
    # Common painkillers
    "acetaminophen": "DB00316",
    "paracetamol": "DB00316",
    "ibuprofen": "DB01050",
    "aspirin": "DB00945",
    "acetylsalicylic acid": "DB00945",
    "naproxen": "DB00788",
    "diclofenac": "DB00586",
    
    # Antibiotics
    "amoxicillin": "DB01060",
    "amoxycillin": "DB01060",
    "azithromycin": "DB00207",
    "ciprofloxacin": "DB00537",
    "metronidazole": "DB00916",
    "clavulanic acid": "DB00766",
    
    # Cardiovascular
    "atorvastatin": "DB01076",
    "simvastatin": "DB00641",
    "lisinopril": "DB00722",
    "amlodipine": "DB00381",
    "metoprolol": "DB00264",
    "warfarin": "DB00682",
    "clopidogrel": "DB00758",
    
    # Diabetes
    "metformin": "DB00331",
    "glimepiride": "DB00222",
    "insulin": "DB00030",
    
    # GI
    "omeprazole": "DB00338",
    "pantoprazole": "DB00213",
    "ranitidine": "DB00863",
    "esomeprazole": "DB00736",
    
    # Antihistamines
    "cetirizine": "DB00341",
    "loratadine": "DB00455",
    "fexofenadine": "DB00950",
    
    # Others
    "levothyroxine": "DB00451",
    "prednisone": "DB00635",
    "montelukast": "DB00471",
    "salbutamol": "DB01001",
    "albuterol": "DB01001",
    "levosalbutamol": "DB01001",
    "ambroxol": "DB06742",
}


def get_drugbank_id(ingredient: str) -> Optional[str]:
    """Get DrugBank ID for an ingredient."""
    ingredient_lower = ingredient.lower().strip()
    
    # Direct lookup
    if ingredient_lower in DRUGBANK_MAPPING:
        return DRUGBANK_MAPPING[ingredient_lower]
    
    # Partial match
    for name, db_id in DRUGBANK_MAPPING.items():
        if name in ingredient_lower or ingredient_lower in name:
            return db_id
    
    return None


async def map_medicine_to_drugbank(medicine_name: str) -> Tuple[List[str], List[str]]:
    """
    Map a medicine name to ingredients and DrugBank IDs.
    Uses RxNorm API and Indian Medicine Dataset as fallback.
    Returns: (ingredients, drugbank_ids)
    """
    ingredients = []
    drugbank_ids = []
    
    # Try RxNorm first
    rxcui = await get_rxcui(medicine_name)
    if rxcui:
        ingredients = await get_ingredients_from_rxnorm(rxcui)
    
    # If no ingredients from RxNorm, try Indian Medicine Dataset
    if not ingredients:
        indian_result = search_indian_medicine(medicine_name)
        if indian_result["found"]:
            ingredients = indian_result["ingredients"]
    
    # Map ingredients to DrugBank IDs
    for ing in ingredients:
        db_id = get_drugbank_id(ing)
        if db_id:
            drugbank_ids.append(db_id)
    
    # If we found the ingredient name but no DrugBank ID, try direct lookup
    if not drugbank_ids and not ingredients:
        db_id = get_drugbank_id(medicine_name)
        if db_id:
            drugbank_ids.append(db_id)
            ingredients = [medicine_name]
    
    return ingredients, list(set(drugbank_ids))
