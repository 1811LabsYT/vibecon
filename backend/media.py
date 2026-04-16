import telegram_client
from db import get_supabase_client
from logger import get_logger

log = get_logger("media")


async def download_telegram_file(file_id: str) -> tuple[bytes, str]:
    """Download a file from Telegram servers.
    Returns (file_bytes, file_path).
    """
    result = await telegram_client.get_file(file_id)
    if not result.get("ok"):
        raise RuntimeError(f"getFile failed: {result}")
    file_path = result["result"]["file_path"]
    file_bytes = await telegram_client.download_file(file_path)
    return file_bytes, file_path


async def upload_to_storage(
    business_id: str, message_id: str, file_bytes: bytes, kind: str, ext: str
) -> tuple[str | None, str | None]:
    """Upload file to Supabase Storage bucket 'business-media'.
    Returns (bucket, path) or (None, None) on failure.
    """
    bucket = "business-media"
    path = f"{business_id}/{kind}/{message_id}.{ext}"
    try:
        sb = get_supabase_client()
        if sb is None:
            log.warning("upload_skipped_no_supabase")
            return None, None
        sb.storage.from_(bucket).upload(path, file_bytes)
        log.info("file_uploaded", bucket=bucket, path=path, size=len(file_bytes))
        return bucket, path
    except Exception as e:
        log.warning("storage_upload_failed", error=str(e), bucket=bucket, path=path)
        return None, None
