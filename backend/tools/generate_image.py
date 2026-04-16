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
    """Generate a branded image using Gemini generate_content with IMAGE modality."""
    supabase = get_supabase_client()

    if not settings.GOOGLE_API_KEY:
        return {"error": "not_configured", "message": "GOOGLE_API_KEY not set."}

    try:
        import google.genai as genai
        from google.genai import types

        # Fetch business info
        biz_name = ""
        try:
            biz = supabase.table("businesses").select("name, config").eq(
                "id", str(business_id)).single().execute()
            if biz.data:
                biz_name = biz.data.get("name", "")
        except Exception:
            pass

        aspect = {
            "status_9x16": "9:16 portrait",
            "square_1x1": "1:1 square",
            "landscape_16x9": "16:9 landscape",
        }.get(format, "9:16 portrait")

        prompt_parts = [
            f"Create a beautiful, professional {occasion} poster image.",
            f"Aspect ratio: {aspect}.",
            f"Style: {style_hint or 'festive, vibrant, clean, modern Indian aesthetic'}.",
            "High quality, suitable for WhatsApp Status sharing.",
            "No real human faces or photographs of people.",
            "No brand logos, no copyrighted characters.",
        ]
        if include_business_branding and biz_name:
            prompt_parts.append(
                f"Include the text '{biz_name}' prominently as a business name overlay.")
            prompt_parts.append(
                f"Include the greeting text for {occasion}.")

        prompt = "\n".join(prompt_parts)
        logger.info("generate_image_start", prompt=prompt[:200], occasion=occasion)

        client = genai.Client(api_key=settings.GOOGLE_API_KEY)

        response = client.models.generate_content(
            model=settings.GEMINI_IMAGE_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_modalities=["IMAGE", "TEXT"],
            ),
        )

        # Extract image bytes from response
        image_bytes = None
        for part in response.candidates[0].content.parts:
            if part.inline_data and part.inline_data.mime_type.startswith("image/"):
                image_bytes = part.inline_data.data
                break

        if not image_bytes:
            logger.error("generate_image_no_image_in_response",
                         response_text=str(getattr(response, 'text', ''))[:200])
            return {
                "error": "no_image_generated",
                "message": "Image generate nahi ho paya. Thoda alag prompt try karein.",
            }

        logger.info("generate_image_got_bytes", size=len(image_bytes))

        # Upload to Supabase Storage
        img_id = str(uuid4())
        storage_path = f"{business_id}/drafted/{img_id}.png"

        try:
            supabase.storage.from_("business-media").upload(
                storage_path, image_bytes,
                file_options={"content-type": "image/png"})
        except Exception as e:
            logger.error("image_storage_upload_failed", error=str(e))
            return {"error": "upload_failed", "message": f"Image upload failed: {str(e)[:100]}"}

        # Generate signed URL (7 days)
        try:
            signed = supabase.storage.from_("business-media").create_signed_url(
                storage_path, 604800)
            signed_url = signed.get("signedURL") or signed.get("signedUrl") or ""
        except Exception as e:
            logger.error("signed_url_failed", error=str(e))
            signed_url = ""

        # Save as drafted message
        drafted_id = None
        try:
            row = supabase.table("drafted_messages").insert({
                "business_id": str(business_id),
                "purpose": "custom",
                "language": language or "hi-en",
                "body": occasion,
                "storage_bucket": "business-media",
                "storage_path": storage_path,
            }).execute()
            drafted_id = row.data[0]["id"]
        except Exception as e:
            logger.warning("drafted_message_insert_failed", error=str(e))

        logger.info("generate_image_success", storage_path=storage_path)

        return {
            "status": "generated",
            "drafted_message_id": drafted_id,
            "signed_url": signed_url,
            "occasion": occasion,
        }

    except ImportError:
        return {"error": "not_configured", "message": "google-genai library not installed"}
    except Exception as e:
        logger.error("generate_image_failed", error=str(e), error_type=type(e).__name__)
        return {
            "error": "generation_failed",
            "message": f"Image generation failed: {str(e)[:200]}. Try a simpler prompt.",
        }
