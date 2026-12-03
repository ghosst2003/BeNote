"""Preview editing must only be enabled when the live backend supports it."""
import json
import sys
import urllib.error
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import local_preview


class Response:
    def __init__(self, value, status=200):
        self.value = value
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def read(self, size):
        return json.dumps(self.value).encode()


@pytest.mark.parametrize(('value', 'expected'), [
    ({'post_edit': True}, True),
    ({'post_edit': False}, False),
    ({}, False),
    ({'post_edit': 'true'}, False),
    ({'post_edit': 1}, False),
    (['post_edit'], False),
])
def test_remote_edit_requires_explicit_boolean_true(monkeypatch, value, expected):
    class Opener:
        def open(self, url, timeout):
            assert url == 'https://example.test/api/capabilities'
            assert timeout == 5
            return Response(value)

    monkeypatch.setattr(local_preview.urllib.request, 'build_opener', lambda *args: Opener())
    assert local_preview.remote_post_edit_enabled('example.test') is expected


@pytest.mark.parametrize('result', [
    urllib.error.URLError('offline'),
    urllib.error.HTTPError('https://example.test/api/capabilities', 404, 'Not found', {}, None),
    ValueError('invalid JSON'),
    Response({'post_edit': True}, status=503),
])
def test_remote_edit_fails_closed(monkeypatch, result):
    class Opener:
        def open(self, url, timeout):
            if isinstance(result, Exception):
                raise result
            return result

    monkeypatch.setattr(local_preview.urllib.request, 'build_opener', lambda *args: Opener())
    assert local_preview.remote_post_edit_enabled('example.test') is False
