from uuid import uuid4

from tools.registry import register
from db import get_supabase_client
from config import settings
from logger import get_logger

logger = get_logger("tools.generate_image")


@register("generate_image")
async def generate_image(
    business_id: str,
    source_message_id: str,
    occasion: str,
    format: str = "status_9x16",
    include_business_branding: bool = True,
    style_hint: str = None,
    attach_product_id: str = None,
    language: str = None,
    **_,
) -> dict:
    """Generate a branded image for the owner to forward."""
    supabase = get_supabase_client()

    if not settings.GOOGLE_API_KEY:
        return {
            "status": "not_configured",
            "message": "GOOGLE_API_KEY not set. Image generation unavailable.",
        }

    # Fetch business info
    biz_name = ""
    try:
        biz = (
            supabase.table("businesses")
            .select("name,config")
            .eq("id", str(business_id))
            .single()
            .execute()
        )
        if biz.data:
            biz_name = biz.data.get("name", "")
    except Exception:
        pass

    aspect = {
        "status_9x16": "9:16",
        "square_1x1": "1:1",
        "landscape_16x9": "16:9",
    }.get(format, "9:16")

    prompt_parts = [
        f"Create a {occasion} greeting image",
        f"Aspect ratio: {aspect}",
        f"Style: {style_hint or 'festive, vibrant, professional'}",
        "Clean design, no text except what I specify below.",
        "No brand logos, no celebrity faces, no copyrighted characters.",
    ]
    if include_business_branding and biz_name:
        prompt_parts.append(
            f"Include text overlay: '{biz_name}' prominently, "
            f"and the occasion greeting '{occasion}'"
        )

    try:
        import google.genai as genai

        genai_client = genai.Client(api_key=settings.GOOGLE_API_KEY)
        response = genai_client.models.generate_images(
            model="gemini-2.0-flash-exp",
            prompt="\n".join(prompt_parts),
            config=genai.types.GenerateImagesConfig(number_of_images=1),
        )

        if not response.generated_images:
            return {"status": "failed", "message": "Image generation returned no images"}

        image_bytes = response.generated_images[0].image.image_bytes
        img_id = str(uuid4())
        storage_path = f"{business_id}/drafted/{img_id}.png"

        supabase.storage.from_("business-media").upload(
            storage_path, image_bytes,
            file_options={"content-type": "image/png"},
        )

        signed = supabase.storage.from_("business-media").create_signed_url(
            storage_path, 3600,
        )

        # Store drafted message reference
        try:
            row = (
                supabase.table("drafted_messages")
                .insert({
                    "business_id": str(business_id),
                    "purpose": "custom",
                    "language": language or "hi-en",
                    "body": occasion,
                    "storage_bucket": "business-media",
                    "storage_path": storage_path,
                })
                .execute()
            )
            drafted_id = row.data[0]["id"]
        except Exception as e:
            logger.warning("drafted_message_insert_failed", error=str(e))
            drafted_id = None

        return {
            "status": "generated",
            "drafted_message_id": drafted_id,
            "signed_url": signed.get("signedURL") or signed.get("signedUrl", ""),
        }
    except ImportError:
        return {"status": "not_configured", "message": "google-genai library not installed"}
    except Exception as e:
        logger.error("generate_image_failed", error=str(e))
        return {"error": f"Image generation failed: {str(e)}"}
