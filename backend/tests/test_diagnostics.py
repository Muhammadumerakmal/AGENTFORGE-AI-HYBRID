from app.config import Settings
from app.diagnostics import configuration_status


def test_configuration_diagnostic_never_includes_secret_values():
    settings = Settings(
        _env_file=None, gemini_api_key="sensitive-test-value", supabase_url="http://example.test"
    )
    result = configuration_status(settings)
    assert result["gemini_api_key"] == "configured"
    assert result["supabase_url"] == "invalid"
    assert "sensitive-test-value" not in str(result)
