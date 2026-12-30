"""Inspect local ingestion configuration without contacting providers or printing secrets."""

from urllib.parse import urlsplit

from app.config import Settings


def configuration_status(settings: Settings) -> dict[str, str]:
    required = {
        "database_url": settings.database_url,
        "supabase_url": settings.supabase_url,
        "supabase_jwks_url": settings.supabase_jwks_url,
        "supabase_storage_secret": settings.supabase_storage_secret,
        "supabase_storage_bucket": settings.supabase_storage_bucket,
        "gemini_api_key": settings.gemini_api_key,
        "pinecone_api_key": settings.pinecone_api_key,
        "pinecone_index_host": settings.pinecone_index_host,
    }
    results = {name: "configured" if value else "missing" for name, value in required.items()}
    for name in ("supabase_url", "supabase_jwks_url", "pinecone_index_host"):
        if required[name]:
            try:
                parsed = urlsplit(required[name])
                if (
                    parsed.scheme != "https"
                    or not parsed.hostname
                    or parsed.username
                    or parsed.password
                ):
                    results[name] = "invalid"
            except ValueError:
                results[name] = "invalid"
    if required["database_url"] and not required["database_url"].startswith(
        "postgresql+psycopg://"
    ):
        results["database_url"] = "invalid"
    return results


def main() -> int:
    result = configuration_status(Settings())
    for name, state in result.items():
        print(f"{name}: {state}")
    print("Configuration only; provider connections were not tested.")
    return 0 if all(state == "configured" for state in result.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
