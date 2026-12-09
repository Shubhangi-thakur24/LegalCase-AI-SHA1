from backend.api.legal_news import _canonical_image_url, _canonical_url


def test_canonical_url_removes_tracking_and_fragments():
    assert _canonical_url("HTTPS://Example.com/news/?utm_source=feed&id=2#case") == "https://example.com/news?id=2"


def test_canonical_url_rejects_non_web_urls():
    assert _canonical_url("javascript:alert(1)") is None
    assert _canonical_url("/relative/path") is None


def test_news_image_must_be_a_credential_free_https_url():
    assert _canonical_image_url("https://cdn.example.com/story.jpg?utm_source=news") == "https://cdn.example.com/story.jpg"
    assert _canonical_image_url("http://cdn.example.com/story.jpg") is None
    assert _canonical_image_url("https://user:secret@cdn.example.com/story.jpg") is None
    assert _canonical_image_url("javascript:alert(1)") is None
