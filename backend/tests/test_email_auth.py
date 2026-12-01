import os
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi import BackgroundTasks
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

if not os.environ.get('DATABASE_URL'):
    os.environ['DATABASE_URL'] = f'sqlite:///{Path(tempfile.gettempdir()) / f"benote-test-{uuid.uuid4().hex}.db"}'
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as mod


@pytest.fixture
def email_clients(monkeypatch):
    mod.Base.metadata.create_all(mod.engine)
    mod._mail_rate_events.clear()
    outbox = []
    monkeypatch.setattr(mod, 'mail_settings', lambda: {})
    monkeypatch.setattr(mod, 'send_auth_email', lambda settings, email, purpose, token, language: outbox.append((email, purpose, token, language)))
    suffix = uuid.uuid4().hex
    with TestClient(mod.app) as first, TestClient(mod.app) as second:
        yield first, second, outbox, suffix
    with mod.SessionLocal() as db:
        ids = db.scalars(select(mod.User.id).where(mod.User.email.like(f'%@{suffix}.example'))).all()
        if ids:
            db.execute(delete(mod.LoginSession).where(mod.LoginSession.user_id.in_(ids)))
            db.execute(delete(mod.EmailToken).where(mod.EmailToken.user_id.in_(ids)))
            db.execute(delete(mod.User).where(mod.User.id.in_(ids)))
            db.commit()


def account(suffix):
    return {'email':f'user@{suffix}.example', 'display_name':'Alice', 'password':'password123',
            'password_confirm':'password123', 'language':'en'}


def test_registration_requires_verification_and_token_is_single_use(email_clients):
    client, _, outbox, suffix = email_clients
    data = account(suffix)
    assert client.post('/api/auth/register', json={**data, 'password_confirm':'different'}).json()['detail']['code'] == 'PASSWORD_MISMATCH'
    response = client.post('/api/auth/register', json=data)
    assert response.status_code == 201 and response.json() == {'verification_required': True}
    assert client.get('/api/auth/me').status_code == 401
    assert client.post('/api/auth/login', json={'email':data['email'], 'password':data['password']}).json()['detail']['code'] == 'EMAIL_NOT_VERIFIED'
    token = outbox[-1][2]
    with mod.SessionLocal() as db:
        stored = db.scalar(select(mod.EmailToken))
        assert stored.token_hash == mod.token_hash(token) and token not in stored.token_hash
    assert client.post('/api/auth/verify-email', json={'token':token}).status_code == 200
    assert client.post('/api/auth/verify-email', json={'token':token}).json()['detail']['code'] == 'INVALID_TOKEN'
    assert client.post('/api/auth/login', json={'email':data['email'], 'password':data['password']}).status_code == 200


def test_resend_cooldown_and_expired_or_replaced_links(email_clients):
    client, _, outbox, suffix = email_clients
    data = account(suffix)
    assert client.post('/api/auth/register', json=data).status_code == 201
    first = outbox[-1][2]
    assert client.post('/api/auth/resend-verification', json={'email':data['email']}).status_code == 200
    assert len(outbox) == 1
    with mod.SessionLocal() as db:
        row = db.get(mod.EmailToken, mod.token_hash(first))
        row.created_at = mod.utc_now() - timedelta(seconds=61)
        row.expires_at = mod.utc_now() - timedelta(seconds=1)
        db.commit()
    assert client.post('/api/auth/verify-email', json={'token':first}).json()['detail']['code'] == 'INVALID_TOKEN'
    assert client.post('/api/auth/resend-verification', json={'email':data['email']}).status_code == 200
    second = outbox[-1][2]
    assert second != first
    assert client.post('/api/auth/verify-email', json={'token':first}).status_code == 400
    assert client.post('/api/auth/verify-email', json={'token':second}).status_code == 200


def test_forgot_password_is_generic_and_revokes_sessions(email_clients):
    client, other, outbox, suffix = email_clients
    data = account(suffix)
    assert client.post('/api/auth/register', json=data).status_code == 201
    assert client.post('/api/auth/verify-email', json={'token':outbox[-1][2]}).status_code == 200
    assert client.post('/api/auth/login', json={'email':data['email'], 'password':data['password']}).status_code == 200
    assert other.post('/api/auth/login', json={'email':data['email'], 'password':data['password']}).status_code == 200
    unknown = client.post('/api/auth/forgot-password', json={'email':f'unknown@{suffix}.example'})
    known = client.post('/api/auth/forgot-password', json={'email':data['email'], 'language':'en'})
    assert unknown.status_code == known.status_code == 200 and unknown.json() == known.json() == {'ok':True}
    token = outbox[-1][2]
    assert client.post('/api/auth/reset-password', json={'token':token, 'password':'newpassword123', 'password_confirm':'wrongpass'}).json()['detail']['code'] == 'PASSWORD_MISMATCH'
    assert client.post('/api/auth/reset-password', json={'token':token, 'password':'newpassword123', 'password_confirm':'newpassword123'}).status_code == 200
    assert client.get('/api/auth/me').status_code == other.get('/api/auth/me').status_code == 401
    assert client.post('/api/auth/reset-password', json={'token':token, 'password':'newpassword123', 'password_confirm':'newpassword123'}).status_code == 400
    assert client.post('/api/auth/login', json={'email':data['email'], 'password':data['password']}).status_code == 401
    assert client.post('/api/auth/login', json={'email':data['email'], 'password':'newpassword123'}).status_code == 200


def test_mail_failure_does_not_create_new_user(email_clients, monkeypatch):
    client, _, _, suffix = email_clients
    def broken(*args):
        raise OSError('simulated mail failure')
    monkeypatch.setattr(mod, 'send_auth_email', broken)
    data = account(suffix)
    response = client.post('/api/auth/register', json=data)
    assert response.status_code == 503 and response.json()['detail']['code'] == 'MAIL_UNAVAILABLE'
    with mod.SessionLocal() as db:
        assert not db.scalar(select(mod.User).where(mod.User.email == data['email']))


def test_missing_smtp_configuration_fails_closed(email_clients, monkeypatch):
    client, _, _, suffix = email_clients
    monkeypatch.undo()
    monkeypatch.delenv('MAIL_HOST', raising=False)
    for path, data in [('/api/auth/register', account(suffix)), ('/api/auth/forgot-password', {'email':f'unknown@{suffix}.example'})]:
        response = client.post(path, json=data)
        assert response.status_code == 503 and response.json()['detail']['code'] == 'MAIL_UNAVAILABLE'


def test_email_auth_rejects_cross_origin_and_non_json(email_clients):
    client, _, _, suffix = email_clients
    for path in ['/api/auth/forgot-password', '/api/auth/resend-verification', '/api/auth/verify-email', '/api/auth/reset-password']:
        assert client.post(path, content='{}', headers={'Content-Type':'text/plain'}).status_code == 415
        assert client.post(path, json={}, headers={'Origin':'https://attacker.example'}).status_code == 403


@pytest.mark.parametrize('security', ['starttls', 'ssl'])
def test_auth_email_uses_verified_tls_and_keeps_token_in_fragment(monkeypatch, security):
    events = []
    class FakeSMTP:
        def __init__(self, host, port, timeout, context=None):
            events.append(('connect', host, port, context))
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def ehlo(self): events.append(('ehlo',))
        def starttls(self, context): events.append(('starttls', context))
        def login(self, username, password): events.append(('login', username, password))
        def send_message(self, message): events.append(('send', message))
    monkeypatch.setattr(mod.smtplib, 'SMTP', FakeSMTP)
    monkeypatch.setattr(mod.smtplib, 'SMTP_SSL', FakeSMTP)
    settings = {'host':'smtp.example.test', 'port':587, 'username':'account', 'password':'fake',
                'sender':'noreply@example.test', 'security':security, 'base':'https://example.test/'}
    mod.send_auth_email(settings, 'user@example.test', 'verify', 'safe-test-token', 'en')
    context = events[0][3] if security == 'ssl' else next(item[1] for item in events if item[0] == 'starttls')
    assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
    assert [item[0] for item in events].index('login') < [item[0] for item in events].index('send')
    message = next(item[1] for item in events if item[0] == 'send')
    assert 'https://example.test/#verify_email=safe-test-token' in message.get_content()


def test_forgot_password_defers_lookup_and_delivery_until_after_response(email_clients, monkeypatch):
    client, _, outbox, suffix = email_clients
    data = account(suffix)
    assert client.post('/api/auth/register', json=data).status_code == 201
    assert client.post('/api/auth/verify-email', json={'token':outbox[-1][2]}).status_code == 200
    queued = []
    monkeypatch.setattr(BackgroundTasks, 'add_task', lambda self, fn, *args, **kwargs: queued.append((fn, args, kwargs)))
    before = len(outbox)
    assert client.post('/api/auth/forgot-password', json={'email':data['email']}).json() == {'ok':True}
    assert len(outbox) == before and len(queued) == 1
    fn, args, kwargs = queued.pop()
    fn(*args, **kwargs)
    assert outbox[-1][1] == 'reset'


@pytest.mark.skipif(mod.engine.dialect.name != 'mysql', reason='requires MySQL row locks')
def test_password_reset_revokes_a_concurrent_old_password_login(email_clients, monkeypatch):
    client, reset_client, outbox, suffix = email_clients
    data = account(suffix)
    assert client.post('/api/auth/register', json=data).status_code == 201
    assert client.post('/api/auth/verify-email', json={'token':outbox[-1][2]}).status_code == 200
    assert client.post('/api/auth/forgot-password', json={'email':data['email']}).status_code == 200
    token = outbox[-1][2]
    verified = threading.Event()
    release = threading.Event()
    completed = threading.Event()
    results = {}
    original_verify = mod.verify_password

    def blocked_verify(password, stored):
        result = original_verify(password, stored)
        if password == data['password'] and result:
            verified.set()
            if not release.wait(10):
                raise TimeoutError('login was not released')
        return result

    monkeypatch.setattr(mod, 'verify_password', blocked_verify)
    login_thread = threading.Thread(target=lambda: results.update(login=client.post('/api/auth/login', json={'email':data['email'], 'password':data['password']})))
    def reset():
        try:
            results['reset'] = reset_client.post('/api/auth/reset-password', json={'token':token, 'password':'newpassword123', 'password_confirm':'newpassword123'})
        finally:
            completed.set()
    login_thread.start()
    try:
        assert verified.wait(10)
        reset_thread = threading.Thread(target=reset)
        reset_thread.start()
        time.sleep(0.3)
        assert not completed.is_set(), 'reset must wait for the in-flight login row lock'
    finally:
        release.set()
        login_thread.join(10)
    reset_thread.join(10)
    assert not login_thread.is_alive() and not reset_thread.is_alive()
    assert results['login'].status_code == results['reset'].status_code == 200
    assert client.get('/api/auth/me').status_code == 401
    assert client.post('/api/auth/login', json={'email':data['email'], 'password':data['password']}).status_code == 401
    assert client.post('/api/auth/login', json={'email':data['email'], 'password':'newpassword123'}).status_code == 200
