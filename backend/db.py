from logger import get_logger

log = get_logger("db")

_supabase_client = None


def get_supabase_client():
    global _supabase_client
    if _supabase_client is None:
        try:
            from supabase import create_client
            from config import settings

            if not settings.SUPABASE_URL or not settings.SUPABASE_SERVICE_ROLE_KEY:
                log.warning("Supabase credentials not configured, client unavailable")
                return None

            _supabase_client = create_client(
                settings.SUPABASE_URL,
                settings.SUPABASE_SERVICE_ROLE_KEY,
            )
            log.info("Supabase client initialized")
        except Exception as e:
            log.error("Failed to initialize Supabase client", error=str(e))
            return None
    return _supabase_client
