"""The local preview must not accidentally enable unsafe private publishing."""
import json
import sys
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import local_preview


class Response:
    status = 200

    def __init__(self, value):
        self.value = value

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def read(self, size):
        return json.dumps(self.value).encode()


class Opener:
    def __init__(self, result):
        self.result = result

    def open(self, *args, **kwargs):
        if isinstance(self.result, Exception):
            raise self.result
        return Response(self.result)


def test_preview_privacy_fails_closed_after_support_is_seen(tmp_path, monkeypatch):
    (tmp_path / 'local-data').mkdir()
    monkeypatch.setattr(local_preview, 'ROOT', tmp_path)

    def check(result):
        monkeypatch.setattr(local_preview.urllib.request, 'build_opener', lambda *args: Opener(result))
        return local_preview.remote_privacy_settings('example.test')

    legacy = urllib.error.HTTPError('https://example.test/api/capabilities', 404, 'Not found', {}, None)
    assert check(legacy) == (False, False)  # Known legacy installation; creation off.
    assert check({'private_posts': False}) == (True, False)
    assert check(legacy) == (True, False)  # Never forget a privacy-aware server.
    assert check({'private_posts': True}) == (True, True)
    assert check(urllib.error.URLError('offline')) == (True, False)
    assert check({'private_posts': 'true'}) == (True, False)
