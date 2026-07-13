"""LLM service using OpenRouter API."""
import httpx
from app.config import settings


async def call_openrouter(prompt: str, max_tokens: int = 500) -> str:
    """Call OpenRouter API with given prompt."""
    if not settings.openrouter_api_key:
        raise ValueError("OpenRouter API key not configured")
    
    headers = {
        "Authorization": f"Bearer {settings.openrouter_api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "http://localhost:8000",
        "X-Title": "Medicine Interaction Checker"
    }
    
    base_payload = {
        "messages": [
            {"role": "user", "content": prompt}
        ],
        "max_tokens": max_tokens,
        "temperature": 0.3
    }

    models_to_try = []
    for candidate in (settings.openrouter_model, settings.openrouter_fallback_model):
        if candidate and candidate not in models_to_try:
            models_to_try.append(candidate)
    
    async with httpx.AsyncClient(timeout=60.0) as client:
        errors = []
        for model_name in models_to_try:
            payload = dict(base_payload)
            payload["model"] = model_name
            try:
                response = await client.post(
                    f"{settings.openrouter_base_url.rstrip('/')}/chat/completions",
                    headers=headers,
                    json=payload
                )
                response.raise_for_status()
            except httpx.HTTPStatusError as exc:
                detail = exc.response.text
                errors.append(f"{model_name}: {exc.response.status_code} {detail}")
                continue
            except httpx.RequestError as exc:
                errors.append(f"{model_name}: request error {exc}")
                continue

            data = response.json()

            if "choices" in data and len(data["choices"]) > 0:
                return data["choices"][0]["message"]["content"].strip()
            errors.append(f"{model_name}: empty response")

        joined_errors = "; ".join(errors) if errors else "unknown error"
        raise RuntimeError(f"OpenRouter API call failed. Attempts -> {joined_errors}")


async def extract_medicine_name_llm(ocr_text: str) -> str:
    """Use LLM to extract medicine name from OCR text."""
    prompt = f"""You are a medical assistant that reads imperfect OCR text from medicine packaging.
From this text, identify and extract ONLY the main medicine name (generic name or brand name).
Ignore company names, dosages, instructions, and other information.
Output ONLY the medicine name, nothing else.

OCR Text: {ocr_text}

Medicine name:"""
    
    try:
        result = await call_openrouter(prompt, max_tokens=100)
    except Exception as exc:  # noqa: BLE001
        print(f"LLM extraction error: {exc}")
        return ""
    # Clean up the result - get first line, remove quotes
    medicine_name = result.split('\n')[0].strip().strip('"\'')
    return medicine_name


async def generate_interaction_description(drug_a: str, drug_b: str, probability: float) -> str:
    """Generate a clinical description of the drug interaction."""
    severity = "significant" if probability > 0.8 else "moderate" if probability > 0.6 else "potential"
    
    prompt = f"""You are a clinical pharmacist. Provide a brief, professional description of the potential drug interaction between {drug_a} and {drug_b}.

The interaction probability is {probability:.1%}, indicating a {severity} interaction.
Give a brief overview of the interaction of the potential effects which is understandable for a general audience. Keep it simple and brief."""
#     prompt = f"""You are a clinical pharmacist. Provide a brief, professional description of the potential drug interaction between {drug_a} and {drug_b}.

# The interaction probability is {probability:.1%}, indicating a {severity} interaction.

# Include:
# 1. Type of interaction (pharmacokinetic/pharmacodynamic)
# 2. Potential clinical effects
# 3. Brief recommendation

# Keep the response under 100 words and professional."""
    
    try:
        return await call_openrouter(prompt, max_tokens=200)
    except Exception as exc:  # noqa: BLE001
        print(f"LLM description error: {exc}")
        return (
            "We could not retrieve an AI-generated explanation at this time. "
            "Please review the interaction manually and try again later."
        )
