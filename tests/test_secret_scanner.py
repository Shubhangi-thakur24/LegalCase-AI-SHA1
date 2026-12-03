from scripts.check_secrets import SECRET_PATTERNS


def test_secret_scanner_detects_openai_compatible_keys_without_echoing_them():
    label, pattern = next(item for item in SECRET_PATTERNS if item[0] == "OpenAI-compatible API key")
    sample_key = "sk-proj-" + "abcdefghijklmnopqrstuvwxyz123456"

    assert pattern.search(sample_key)
    assert label == "OpenAI-compatible API key"
    assert not pattern.search('API_KEY = "replace-with-your-key"')
