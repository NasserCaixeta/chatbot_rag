from chatbot_rag.config import Settings


def test_settings_use_distinct_redis_namespaces() -> None:
    settings = Settings(_env_file=None)

    assert settings.redis_broker_url.endswith("/0")
    assert settings.redis_cache_url.endswith("/1")
    assert settings.idempotency_ttl_seconds == 86_400
    assert settings.upload_max_bytes == 25 * 1024 * 1024


def test_default_jwt_secret_meets_hs256_minimum_length() -> None:
    settings = Settings(_env_file=None)

    assert len(settings.jwt_secret.get_secret_value().encode()) >= 32
