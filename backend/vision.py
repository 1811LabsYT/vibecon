from google import genai
from google.genai import types

from config import settings
from logger import get_logger

log = get_logger("vision")

VISION_PROMPT = """Analyze this image sent by a small business owner on WhatsApp/Telegram.
Identify what the image contains from these categories:
- bill (printed invoice / receipt)
- payment_screenshot (UPI/bank transfer screenshot)
- product_photo (product or stock photo)
- other

Extract and return a JSON object with exactly these keys:
{
  "type": "bill|payment_screenshot|product_photo|other",
  "description": "one-line human description",
  "ocr_text": "all readable text from the image, verbatim",
  "extracted": {
    "amount": <number or null>,
    "currency": "INR",
    "date": "YYYY-MM-DD or null",
    "from": "payer name or null",
    "to": "payee name or null",
    "items": ["list of line items if visible"],
    "upi_id": "if visible, else null",
    "ref_number": "transaction ref if visible, else null"
  }
}
Output ONLY valid JSON. No markdown fences, no extra text."""


async def extract_from_image(image_bytes: bytes, business_context: str = "") -> dict:
    """Use Gemini 2.5 Flash to analyze an image.
    Returns dict with type, description, ocr_text, extracted fields.
    """
    prompt = VISION_PROMPT
    if business_context:
        prompt += f"\n\nBusiness context: {business_context}"

    client = genai.Client(api_key=settings.GOOGLE_API_KEY)
    response = client.models.generate_content(
        model="gemini-2.5-flash-preview-05-20",
        contents=[
            types.Part.from_bytes(data=image_bytes, mime_type="image/jpeg"),
            prompt,
        ],
    )

    raw = response.text.strip() if response.text else ""
    log.info("vision_raw_response", preview=raw[:500])

    # Parse JSON from response
    import json
    try:
        # Strip markdown fences if present
        cleaned = raw
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[1] if "\n" in cleaned else cleaned[3:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        cleaned = cleaned.strip()
        result = json.loads(cleaned)
    except json.JSONDecodeError:
        log.warning("vision_json_parse_failed", raw_preview=raw[:300])
        result = {
            "type": "other",
            "description": raw[:200] if raw else "Could not analyze image",
            "ocr_text": raw,
            "extracted": {},
        }

    return result
