import os
import io
import json
import sys
import tempfile
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import delete, select

# SQLite gives each test an isolated database. Set DATABASE_URL only to a dedicated
# test database to run the same checks against MySQL.
if not os.environ.get('DATABASE_URL'):
    os.environ['DATABASE_URL'] = f'sqlite:///{Path(tempfile.gettempdir()) / f"benote-test-{uuid.uuid4().hex}.db"}'
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as app_module
from app import AdminAction, Base, Comment, EmailToken, LoginSession, Post, PostImage, PostPrivacy, PostLike, Report, SessionLocal, User, app, engine

@pytest.fixture
def clients(tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, 'UPLOAD_DIR', tmp_path / 'uploads')
    monkeypatch.setattr(app_module, 'mail_settings', lambda: {})
    outbox = []
    monkeypatch.setattr(app_module, 'send_auth_email', lambda settings, email, purpose, token, language: outbox.append((email, purpose, token)))
    app_module._mail_rate_events.clear()

    class VerifiedClient(TestClient):
        # Existing product tests begin with an already verified signed-in user.
        # Email verification itself is exercised separately in test_email_auth.py.
        def post(self, url, **kwargs):
            if url != '/api/auth/register':
                return super().post(url, **kwargs)
            account = dict(kwargs['json'])
            account.setdefault('password_confirm', account['password'])
            kwargs['json'] = account
            response = super().post(url, **kwargs)
            if response.status_code == 201:
                token = next(token for email, purpose, token in reversed(outbox) if email == account['email'].strip().lower() and purpose == 'verify')
                assert super().post('/api/auth/verify-email', json={'token': token}).status_code == 200
                assert super().post('/api/auth/login', json={'email': account['email'], 'password': account['password']}).status_code == 200
            return response

    Base.metadata.create_all(engine)
    suffix = uuid.uuid4().hex
    with VerifiedClient(app) as owner, VerifiedClient(app) as visitor:
        yield owner, visitor, suffix
    # Remove only accounts and rows created by this test, never existing data.
    with SessionLocal() as db:
        ids = db.scalars(select(User.id).where(User.email.like(f'%@{suffix}.example'))).all()
        if ids:
            db.execute(delete(LoginSession).where(LoginSession.user_id.in_(ids)))
            db.execute(delete(EmailToken).where(EmailToken.user_id.in_(ids)))
            post_ids = select(Post.id).where(Post.user_id.in_(ids))
            db.execute(delete(AdminAction).where(AdminAction.admin_id.in_(ids)))
            db.execute(delete(Report).where((Report.user_id.in_(ids)) | (Report.post_id.in_(post_ids))))
            db.execute(delete(Comment).where((Comment.user_id.in_(ids)) | (Comment.post_id.in_(post_ids))))
            db.execute(delete(PostLike).where((PostLike.user_id.in_(ids)) | (PostLike.post_id.in_(post_ids))))
            db.execute(delete(PostImage).where(PostImage.post_id.in_(post_ids)))
            db.execute(delete(PostPrivacy).where(PostPrivacy.post_id.in_(post_ids)))
            db.execute(delete(Post).where(Post.user_id.in_(ids)))
            db.execute(delete(User).where(User.id.in_(ids)))
            db.commit()

def test_contacts_require_a_real_login(clients):
    owner, visitor, suffix = clients
    account = {'email': f'alice@{suffix}.example', 'password': 'strong-password', 'display_name': 'Alice'}
    assert owner.post('/api/auth/register', json=account).status_code == 201
    assert 'HttpOnly' in owner.cookies.jar._cookies['testserver.local']['/']['benote_session']._rest
    listing = {'title': '自行车', 'body': '九成新 🚲', 'kind': 'secondhand', 'price': 99.99,
               'currency': 'EUR', 'phone': '+357 12345678', 'whatsapp': '+357 87654321', 'telegram': '@alice'}
    result = owner.post('/api/posts', json=listing)
    assert result.status_code == 201
    post_id = result.json()['id']
    for path in ['/api/posts', f'/api/posts/{post_id}']:
        result = visitor.get(path)
        assert result.status_code == 200
        assert result.headers['cache-control'] == 'private, no-store'
        assert '+357' not in result.text and '@alice' not in result.text
        post = result.json()[0] if isinstance(result.json(), list) else result.json()
        assert post['has_contacts'] is True
        assert post['phone'] is None and post['whatsapp'] is None and post['telegram'] is None
        assert post['title'] == '自行车' and post['body'] == '九成新 🚲'
    assert visitor.post('/api/posts', json=listing).status_code == 401
    assert owner.post('/api/posts', content='{}').status_code == 415
    assert visitor.post('/api/auth/login', json={'email': account['email'], 'password': account['password']}).status_code == 200
    post = visitor.get(f'/api/posts/{post_id}').json()
    assert post['has_contacts'] is True
    assert (post['phone'], post['whatsapp'], post['telegram']) == ('+357 12345678', '+357 87654321', '@alice')
    assert visitor.post('/api/auth/logout').status_code == 204
    assert visitor.get(f'/api/posts/{post_id}').json()['phone'] is None
    assert visitor.get('/api/auth/me').status_code == 401

@pytest.mark.parametrize('contact_field', ['phone', 'whatsapp', 'telegram'])
def test_contact_presence_is_public_without_exposing_values(clients, contact_field):
    owner, visitor, suffix = clients
    assert owner.post('/api/auth/register', json={
        'email': f'alice@{suffix}.example', 'password': 'strong-password', 'display_name': 'Alice'
    }).status_code == 201
    empty = owner.post('/api/posts', json={
        'title': 'No contact', 'body': 'body', 'phone': '  ', 'whatsapp': '\t', 'telegram': ''
    }).json()
    present = owner.post('/api/posts', json={
        'title': 'Contact', 'body': 'body', contact_field: '  secret-contact  '
    }).json()
    assert empty['has_contacts'] is False
    assert present['has_contacts'] is True
    assert present[contact_field] == 'secret-contact'
    for client in (owner, visitor):
        assert client.get(f"/api/posts/{empty['id']}").json()['has_contacts'] is False
        result = client.get(f"/api/posts/{present['id']}")
        assert result.json()['has_contacts'] is True
        if client is visitor:
            assert result.json()[contact_field] is None
            assert 'secret-contact' not in result.text

def test_register_login_and_validation(clients):
    owner, visitor, suffix = clients
    account = {'email': f'alice@{suffix}.example', 'password': 'strong-password', 'display_name': 'Alice'}
    assert owner.post('/api/auth/register', json=account).status_code == 201
    assert visitor.post('/api/auth/register', json=account).json()['detail']['code'] == 'EMAIL_TAKEN'
    assert visitor.post('/api/auth/login', json={'email': account['email'], 'password': 'wrong'}).json()['detail']['code'] == 'INVALID_CREDENTIALS'
    assert owner.post('/api/posts', json={'title': '  ', 'body': 'body'}).json()['detail']['code'] == 'VALIDATION_ERROR'
    response = owner.post('/api/posts', json={'title': '普通帖子', 'body': '内容', 'kind': 'post'})
    assert response.status_code == 201 and response.json()['phone'] is None

def test_product_filter_applies_before_feed_limit(clients):
    owner, visitor, suffix = clients
    account = {'email': f'alice@{suffix}.example', 'password': 'strong-password', 'display_name': 'Alice'}
    assert owner.post('/api/auth/register', json=account).status_code == 201
    product = owner.post('/api/posts', json={
        'title': 'Bicycle', 'body': 'For sale', 'kind': 'secondhand',
        'price': '99.99', 'currency': 'EUR', 'phone': 'private-contact',
    }).json()
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == account['email']))
        db.add_all([Post(user_id=user.id, title=f'Post {i}', body='Body', kind='post') for i in range(101)])
        db.add(Post(user_id=user.id, title='Hidden product', body='Body', kind='secondhand', is_hidden=True))
        db.commit()

    assert product['id'] not in [post['id'] for post in visitor.get('/api/posts').json()]
    response = visitor.get('/api/posts', params={'kind': 'secondhand'})
    assert response.status_code == 200
    products = response.json()
    assert [post['id'] for post in products] == [product['id']]
    assert products[0]['price'] == 99.99 and products[0]['currency'] == 'EUR'
    assert products[0]['has_contacts'] is True and products[0]['phone'] is None
    assert visitor.get('/api/posts', params={'kind': 'other'}).status_code == 422

@pytest.mark.parametrize('with_images', [False, True])
def test_product_price_is_required(clients, with_images):
    owner, _, suffix = clients
    assert owner.post('/api/auth/register', json={
        'email': f'price@{suffix}.example', 'password': 'strong-password', 'display_name': 'Price'
    }).status_code == 201

    def publish(payload):
        if with_images:
            return owner.post('/api/posts/with-images', data={'post': json.dumps(payload)},
                              headers={'X-Requested-With': 'XMLHttpRequest'})
        return owner.post('/api/posts', json=payload)

    product = {'title': 'Product', 'body': 'For sale', 'kind': 'secondhand'}
    for fields, code in (({}, 'PRICE_REQUIRED'), ({'price': None}, 'PRICE_REQUIRED'),
                         ({'price': ''}, 'VALIDATION_ERROR'), ({'price': '  '}, 'VALIDATION_ERROR'),
                         ({'price': '-1'}, 'VALIDATION_ERROR'), ({'price': '1.234'}, 'VALIDATION_ERROR')):
        response = publish({**product, **fields})
        assert response.status_code == 422
        assert response.json()['detail']['code'] == code
    assert owner.get('/api/me/posts').json() == []
    assert publish({**product, 'price': '0'}).json()['price'] == 0
    assert publish({**product, 'price': '12.34'}).json()['price'] == 12.34
    assert publish({'title': 'Normal post', 'body': 'No price', 'kind': 'post'}).status_code == 201

def test_my_posts_require_login_and_are_scoped_to_the_current_user(clients):
    owner, visitor, suffix = clients
    response = visitor.get('/api/me/posts')
    assert response.status_code == 401
    assert response.json()['detail']['code'] == 'AUTH_REQUIRED'

    for client, name in ((owner, 'Alice'), (visitor, 'Bob')):
        account = {'email': f'{name.lower()}@{suffix}.example', 'password': 'strong-password', 'display_name': name}
        assert client.post('/api/auth/register', json=account).status_code == 201
        assert client.get('/api/me/posts').json() == []

    alice_one = owner.post('/api/posts', json={'title': 'Alice first', 'body': 'One'}).json()
    bob_post = visitor.post('/api/posts', json={'title': 'Bob post', 'body': 'Two'}).json()
    alice_two = owner.post('/api/posts', json={
        'title': 'Alice second', 'body': 'Three', 'kind': 'secondhand', 'price': '10', 'phone': '+357 12345678'
    }).json()

    response = owner.get('/api/me/posts')
    assert response.status_code == 200
    assert response.headers['cache-control'] == 'private, no-store'
    assert [post['id'] for post in response.json()] == [alice_two['id'], alice_one['id']]
    assert response.json()[0]['phone'] == '+357 12345678'
    assert [post['id'] for post in visitor.get('/api/me/posts').json()] == [bob_post['id']]

    assert owner.post('/api/auth/logout').status_code == 204
    assert owner.get('/api/me/posts').status_code == 401


def make_image(image_format='PNG'):
    content = io.BytesIO()
    Image.new('RGB', (4, 5), 'green').save(content, format=image_format)
    return content.getvalue()


@pytest.mark.parametrize('with_images', [False, True])
def test_selected_contact_component_requires_at_least_one_value(clients, with_images):
    owner, _, suffix = clients
    assert owner.post('/api/auth/register', json={
        'email': f'contacts@{suffix}.example', 'password': 'strong-password', 'display_name': 'Contacts',
    }).status_code == 201

    def publish(payload, *, selected=True, image=False):
        headers = {'X-Benote-Contacts-Enabled': '1'} if selected else {}
        if with_images:
            headers['X-Requested-With'] = 'XMLHttpRequest'
            files = [('images', ('test.png', make_image(), 'image/png'))] if image else []
            return owner.post('/api/posts/with-images', data={'post': json.dumps(payload)}, files=files, headers=headers)
        return owner.post('/api/posts', json=payload, headers=headers)

    basic = {'title': 'Contact test', 'body': 'Test body'}
    for fields in ({}, {'phone': ' ', 'whatsapp': '\t', 'telegram': '\u2003'}):
        response = publish({**basic, **fields}, image=with_images)
        assert response.status_code == 422
        assert response.json()['detail']['code'] == 'CONTACT_REQUIRED'
    assert owner.get('/api/me/posts').json() == []
    assert not app_module.UPLOAD_DIR.exists() or list(app_module.UPLOAD_DIR.iterdir()) == []

    for field in ('phone', 'whatsapp', 'telegram'):
        response = publish({**basic, field: '  example-contact  '})
        assert response.status_code == 201
        assert response.json()[field] == 'example-contact'

    # Older clients omit the marker, and posts without contacts are still valid.
    legacy = publish({**basic, 'phone': ' ', 'whatsapp': None, 'telegram': ''}, selected=False)
    assert legacy.status_code == 201 and legacy.json()['has_contacts'] is False


def test_private_post_is_only_accessible_to_its_author(clients, monkeypatch):
    owner, visitor, suffix = clients
    monkeypatch.setattr(app_module, 'PRIVATE_POSTS_ENABLED', True)
    for client, name in ((owner, 'Owner'), (visitor, 'Other')):
        assert client.post('/api/auth/register', json={
            'email': f'{name.lower()}@{suffix}.example', 'password': 'strong-password', 'display_name': name,
        }).status_code == 201
    assert owner.get('/api/capabilities').json() == {'private_posts': True}
    result = owner.post('/api/posts/with-images',
                        data={'post': json.dumps({'title': 'Private title', 'body': 'Secret content', 'visibility': 'private'})},
                        files=[('images', ('private.png', make_image(), 'image/png'))],
                        headers={'X-Requested-With': 'XMLHttpRequest'})
    assert result.status_code == 201, result.text
    post = result.json()
    pid, image_url = post['id'], post['images'][0]['url']
    assert post['visibility'] == 'private'
    assert owner.get('/api/me/posts').json()[0]['visibility'] == 'private'
    assert owner.get(f'/api/posts/{pid}').json()['title'] == 'Private title'
    assert owner.get(image_url).content == make_image()
    assert owner.post(f'/api/posts/{pid}/comments', json={'body': 'Private comment'}).status_code == 201
    assert owner.get(f'/api/posts/{pid}/comments').json()[0]['body'] == 'Private comment'
    assert owner.post(f'/api/posts/{pid}/like', json={}).status_code == 200
    assert visitor.get(f'/api/posts/{pid}').status_code == 404
    assert visitor.get(image_url).status_code == 404
    assert visitor.get(f'/api/posts/{pid}/comments').status_code == 404
    assert visitor.post(f'/api/posts/{pid}/comments', json={'body': 'No'}).status_code == 404
    assert visitor.post(f'/api/posts/{pid}/like', json={}).status_code == 404
    assert visitor.post(f'/api/posts/{pid}/reports', json={'reason': 'No'}).status_code == 404
    assert visitor.delete(f'/api/posts/{pid}').status_code == 404
    assert pid not in [p['id'] for p in visitor.get('/api/posts').json()]
    with TestClient(app) as guest:
        assert pid not in [p['id'] for p in guest.get('/api/posts').json()]
        assert guest.get(f'/api/posts/{pid}').status_code == 404
        assert guest.get(image_url).status_code == 404
        assert guest.get(f'/api/posts/{pid}/comments').status_code == 404
    with SessionLocal() as db:
        admin = db.scalar(select(User).where(User.email == f'other@{suffix}.example'))
        admin.is_admin = True
        db.commit()
    assert pid not in [p['id'] for p in visitor.get('/api/admin/posts').json()]
    assert visitor.get(f'/api/admin/posts/{pid}').status_code == 404
    assert visitor.patch(f'/api/admin/posts/{pid}', json={'value': True}).status_code == 404
    assert visitor.get(image_url).status_code == 404
    # Disabling creation must not disable protections on existing private data.
    monkeypatch.setattr(app_module, 'PRIVATE_POSTS_ENABLED', False)
    assert visitor.get(f'/api/posts/{pid}').status_code == 404
    assert visitor.get(image_url).status_code == 404
    assert owner.post('/api/posts', json={'title': 'x', 'body': 'y', 'visibility': 'private'}).status_code == 503
    assert owner.get(f'/api/posts/{pid}').status_code == 200

def test_private_creation_rejects_nontransactional_mysql_storage(clients, monkeypatch):
    owner, _, suffix = clients
    assert owner.post('/api/auth/register', json={
        'email': f'owner@{suffix}.example', 'password': 'strong-password', 'display_name': 'Owner',
    }).status_code == 201
    monkeypatch.setattr(app_module, 'PRIVATE_POSTS_ENABLED', True)
    monkeypatch.setattr(app_module, 'privacy_storage_transactional', lambda db: False)
    response = owner.post('/api/posts', json={'title': 'Private', 'body': 'Secret', 'visibility': 'private'})
    assert response.status_code == 503
    assert owner.get('/api/me/posts').json() == []
    assert owner.post('/api/posts', json={'title': 'Public', 'body': 'Body'}).status_code == 201


def test_mysql_privacy_requires_transactional_tables():
    from types import SimpleNamespace
    class Result:
        def __init__(self, rows): self.rows = rows
        def all(self): return self.rows
    class Database:
        def __init__(self, rows): self.rows = rows
        def get_bind(self): return SimpleNamespace(dialect=SimpleNamespace(name='mysql'))
        def execute(self, query): return Result(self.rows)
    good = [('posts', 'InnoDB'), ('post_images', 'InnoDB'), ('post_privacy', 'InnoDB')]
    assert app_module.privacy_storage_transactional(Database(good)) is True
    assert app_module.privacy_storage_transactional(Database(good[:-1])) is False
    assert app_module.privacy_storage_transactional(Database([('posts', 'MyISAM'), *good[1:]])) is False

def test_private_post_audit_records_are_hidden_from_other_admins(clients, monkeypatch):
    owner, other, suffix = clients
    monkeypatch.setattr(app_module, 'PRIVATE_POSTS_ENABLED', True)
    for client, name in ((owner, 'Owner'), (other, 'Other')):
        assert client.post('/api/auth/register', json={
            'email': f'{name.lower()}@{suffix}.example', 'password': 'strong-password', 'display_name': name,
        }).status_code == 201
    with SessionLocal() as db:
        for user in db.scalars(select(User).where(User.email.like(f'%@{suffix}.example'))):
            user.is_admin = True
        db.commit()
    private = owner.post('/api/posts', json={'title': 'Private', 'body': 'Secret', 'visibility': 'private'}).json()
    pid = private['id']
    report = owner.post(f'/api/posts/{pid}/reports', json={'reason': 'Private report'}).json()
    rid = report['id']
    assert owner.patch(f'/api/admin/posts/{pid}', json={'value': True}).status_code == 200
    assert owner.patch(f'/api/admin/posts/{pid}', json={'value': False}).status_code == 200
    assert owner.patch(f'/api/admin/reports/{rid}', json={'value': True}).status_code == 200
    assert owner.patch(f'/api/admin/reports/{rid}', json={'value': False}).status_code == 200
    assert other.get(f'/api/admin/reports/{rid}').status_code == 405  # No detail route is exposed.
    assert other.patch(f'/api/admin/reports/{rid}', json={'value': True}).status_code == 404
    assert rid not in [r['id'] for r in other.get('/api/admin/reports').json()]
    own_actions = owner.get('/api/admin/actions').json()
    owner_actions = {a['action'] for a in own_actions if a['target_id'] in (pid, rid)}
    assert {'hide_post', 'restore_post', 'resolve_report', 'reopen_report'} <= owner_actions
    actions = other.get('/api/admin/actions').json()
    assert not any(a['target_id'] == pid and a['action'] in {'hide_post', 'restore_post'} for a in actions)
    assert not any(a['target_id'] == rid and a['action'] in {'resolve_report', 'reopen_report'} for a in actions)

def test_private_creation_fails_closed_on_legacy_schema(clients, monkeypatch):
    owner, visitor, suffix = clients
    assert owner.post('/api/auth/register', json={
        'email': f'owner@{suffix}.example', 'password': 'strong-password', 'display_name': 'Owner',
    }).status_code == 201
    class LegacySchema:
        def has_table(self, name):
            assert name == 'post_privacy'
            return False
    monkeypatch.setattr(app_module, 'inspect', lambda bind: LegacySchema())
    monkeypatch.setattr(app_module, 'PRIVATE_POSTS_ENABLED', False)
    monkeypatch.setattr(app_module, 'PRIVATE_POSTS_ENFORCED', False)
    assert owner.get('/api/capabilities').json() == {'private_posts': False}
    public = owner.post('/api/posts', json={'title': 'Public', 'body': 'Body'})
    assert public.status_code == 201 and public.json()['visibility'] == 'public'
    assert visitor.get(f"/api/posts/{public.json()['id']}").status_code == 200
    assert owner.post('/api/posts', json={'title': 'Private', 'body': 'Body', 'visibility': 'private'}).status_code == 503
    assert owner.post('/api/posts/with-images', data={'post': json.dumps({'title': 'Private', 'body': 'Body', 'visibility': 'private'})},
                      headers={'X-Requested-With': 'XMLHttpRequest'}).status_code == 503
    monkeypatch.setattr(app_module, 'PRIVATE_POSTS_ENABLED', True)
    assert visitor.get('/api/posts').status_code == 503
    # After enabling privacy, pausing creation must still fail closed if the table disappears.
    monkeypatch.setattr(app_module, 'PRIVATE_POSTS_ENABLED', False)
    monkeypatch.setattr(app_module, 'PRIVATE_POSTS_ENFORCED', True)
    assert visitor.get('/api/posts').status_code == 503
    assert owner.get('/api/capabilities').status_code == 503
    assert owner.post('/api/posts', json={'title': 'Public', 'body': 'Body'}).status_code == 503

def test_physically_legacy_database_remains_compatible(tmp_path):
    import subprocess
    script = r"""
from fastapi.testclient import TestClient
from sqlalchemy import inspect
import app as module
module.Base.metadata.create_all(module.engine, tables=[
    table for table in module.Base.metadata.sorted_tables if table.name != 'post_privacy'
])
assert not inspect(module.engine).has_table('post_privacy')
with module.SessionLocal() as db:
    db.add(module.User(email='legacy@example.test', display_name='Legacy',
        password_hash=module.hash_password('legacy-test-password'), email_verified=True))
    db.commit()
with TestClient(module.app) as client:
    assert client.get('/api/posts').status_code == 200
    assert client.get('/api/capabilities').json() == {'private_posts': False}
    assert client.post('/api/auth/login', json={'email': 'legacy@example.test', 'password': 'legacy-test-password'}).status_code == 200
    public = client.post('/api/posts', json={'title': 'Legacy public', 'body': 'Body'})
    assert public.status_code == 201 and public.json()['visibility'] == 'public'
    assert client.get('/api/posts/' + str(public.json()['id'])).status_code == 200
    assert client.post('/api/posts', json={'title': 'Private', 'body': 'Body', 'visibility': 'private'}).status_code == 503
    module.PRIVATE_POSTS_ENFORCED = True
    assert client.get('/api/posts').status_code == 503
    assert client.get('/api/capabilities').status_code == 503
assert not inspect(module.engine).has_table('post_privacy')
"""
    env = dict(os.environ, DATABASE_URL=f'sqlite:///{tmp_path / "legacy.db"}',
               PRIVATE_POSTS_ENABLED='false', PRIVATE_POSTS_ENFORCED='false', COOKIE_NAME='benote_session')
    result = subprocess.run([sys.executable, '-c', script], cwd=Path(__file__).resolve().parents[1],
                            env=env, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr

def test_publish_images_are_public_but_contacts_remain_private(clients):
    owner, visitor, suffix = clients
    assert owner.post('/api/auth/register', json={'email': f'a@{suffix}.example', 'password': 'strong-password', 'display_name': 'A'}).status_code == 201
    payload = {'title': 'title', 'body': 'body', 'phone': 'secret'}
    files = [('images', ('../../evil.png', make_image(), 'image/png')), ('images', ('two.jpg', make_image('JPEG'), 'image/jpeg'))]
    response = owner.post('/api/posts/with-images', data={'post': json.dumps(payload)}, files=files, headers={'X-Requested-With': 'XMLHttpRequest'})
    assert response.status_code == 201, response.text
    created = response.json()
    assert len(created['images']) == 2
    assert visitor.get(f"/api/posts/{created['id']}").json()['phone'] is None
    for post in [visitor.get(f"/api/posts/{created['id']}").json(), owner.get('/api/me/posts').json()[0]]:
        assert post['images'] == created['images']
    image = visitor.get(created['images'][0]['url'])
    assert image.status_code == 200 and image.content == make_image()
    assert image.headers['content-type'] == 'image/png'
    assert image.headers['x-content-type-options'] == 'nosniff'
    assert visitor.get('/api/images/999999999').status_code == 404
    assert len(list(app_module.UPLOAD_DIR.iterdir())) == 2
    assert all('evil' not in path.name for path in app_module.UPLOAD_DIR.iterdir())
    with SessionLocal() as db:
        admin = db.scalar(select(User).where(User.email == f'a@{suffix}.example'))
        admin.is_admin = True
        db.commit()
    assert owner.patch(f"/api/admin/posts/{created['id']}", json={'value': True}).status_code == 200
    assert visitor.get(created['images'][0]['url']).status_code == 404
    assert owner.get(created['images'][0]['url']).status_code == 200
    assert owner.get(f"/api/admin/posts/{created['id']}").json()['is_hidden'] is True

def test_image_upload_rejects_invalid_requests_without_creating_posts(clients):
    owner, visitor, suffix = clients
    assert owner.post('/api/auth/register', json={'email': f'a@{suffix}.example', 'password': 'strong-password', 'display_name': 'A'}).status_code == 201
    post = json.dumps({'title': 'title', 'body': 'body'})
    headers = {'X-Requested-With': 'XMLHttpRequest'}
    files = [('images', ('a.png', make_image(), 'image/png'))]
    assert visitor.post('/api/posts/with-images', data={'post': post}, files=files, headers=headers).status_code == 401
    assert owner.post('/api/posts/with-images', data={'post': post}, files=files).status_code == 403
    for bad_files, code in [
        ([('images', ('fake.png', b'not an image', 'image/png'))], 'INVALID_IMAGE'),
        ([('images', ('bad.gif', make_image('GIF'), 'image/gif'))], 'INVALID_IMAGE'),
        ([('images', ('truncated.png', make_image()[:30], 'image/png'))], 'INVALID_IMAGE'),
        (files + [('images', ('fake.png', b'not an image', 'image/png'))], 'INVALID_IMAGE'),
    ]:
        response = owner.post('/api/posts/with-images', data={'post': post}, files=bad_files, headers=headers)
        assert response.status_code == 422 and response.json()['detail']['code'] == code
    assert owner.get('/api/me/posts').json() == []
    assert not app_module.UPLOAD_DIR.exists() or list(app_module.UPLOAD_DIR.iterdir()) == []

def test_more_than_three_images_and_previously_oversized_images_are_accepted(clients):
    owner, visitor, suffix = clients
    assert owner.post('/api/auth/register', json={'email': f'a@{suffix}.example', 'password': 'strong-password', 'display_name': 'A'}).status_code == 201
    # Both images are valid: one exceeds the old 5 MiB cap, the other 20 MP.
    large_bytes = io.BytesIO()
    Image.frombytes('RGB', (1400, 1400), os.urandom(1400 * 1400 * 3)).save(large_bytes, format='PNG')
    assert len(large_bytes.getvalue()) > 5 * 1024 * 1024
    large_pixels = io.BytesIO()
    Image.new('RGB', (4500, 4500), 'green').save(large_pixels, format='PNG')
    files = [('images', (f'{n}.png', make_image(), 'image/png')) for n in range(4)]
    files += [('images', ('large-bytes.png', large_bytes.getvalue(), 'image/png')),
              ('images', ('large-pixels.png', large_pixels.getvalue(), 'image/png'))]
    response = owner.post('/api/posts/with-images', data={'post': json.dumps({'title': 'Many', 'body': 'Images'})}, files=files, headers={'X-Requested-With': 'XMLHttpRequest'})
    assert response.status_code == 201, response.text
    images = response.json()['images']
    assert len(images) == 6
    assert visitor.get(images[4]['url']).content == large_bytes.getvalue()
    assert visitor.get(images[5]['url']).content == large_pixels.getvalue()

def test_old_json_post_and_optional_image_post(clients):
    owner, visitor, suffix = clients
    assert owner.post('/api/auth/register', json={'email': f'a@{suffix}.example', 'password': 'strong-password', 'display_name': 'A'}).status_code == 201
    old = owner.post('/api/posts', json={'title': 'old', 'body': 'body'}).json()
    assert old['images'] == []
    response = owner.post('/api/posts/with-images', data={'post': json.dumps({'title': 'new', 'body': 'body'})}, headers={'X-Requested-With': 'XMLHttpRequest'})
    assert response.status_code == 201 and response.json()['images'] == []
    assert visitor.get(f"/api/posts/{old['id']}").json()['images'] == []


def test_failed_commit_cleans_files_and_rolls_back_post(clients, monkeypatch):
    owner, visitor, suffix = clients
    assert owner.post('/api/auth/register', json={'email': f'a@{suffix}.example', 'password': 'strong-password', 'display_name': 'A'}).status_code == 201
    from sqlalchemy.orm import Session
    def failed_commit(self):
        raise RuntimeError('simulated failure')
    with monkeypatch.context() as patch:
        patch.setattr(Session, 'commit', failed_commit)
        with pytest.raises(RuntimeError, match='simulated failure'):
            owner.post('/api/posts/with-images', data={'post': json.dumps({'title': 'title', 'body': 'body'})},
                       files=[('images', ('a.png', make_image(), 'image/png'))], headers={'X-Requested-With': 'XMLHttpRequest'})
    assert list(app_module.UPLOAD_DIR.iterdir()) == []
    assert owner.get('/api/me/posts').json() == []


def test_existing_database_is_extended_without_changing_posts(tmp_path):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    old_engine = create_engine(f'sqlite:///{tmp_path / "existing.db"}')
    User.__table__.create(old_engine)
    Post.__table__.create(old_engine)
    with Session(old_engine) as db:
        user = User(email='old@example.test', display_name='old', password_hash='stored')
        db.add(user)
        db.flush()
        db.add(Post(user_id=user.id, title='old post', body='old body', kind='post'))
        db.commit()
    Base.metadata.create_all(old_engine)
    with Session(old_engine) as db:
        old_post = db.scalar(select(Post))
        assert old_post.title == 'old post' and old_post.images == []
    old_engine.dispose()


def test_interactions_moderation_and_language(clients):
    owner, visitor, suffix = clients
    owner_data = {'email': f'owner@{suffix}.example', 'password': 'strong-password', 'display_name': 'Owner'}
    visitor_data = {'email': f'visitor@{suffix}.example', 'password': 'strong-password', 'display_name': 'Visitor'}
    assert owner.post('/api/auth/register', json=owner_data).json()['verification_required'] is True
    assert owner.get('/api/auth/me').json()['language'] == 'zh'
    post = owner.post('/api/posts', json={'title': 'title', 'body': 'body', 'phone': 'private'}).json()
    pid = post['id']
    assert visitor.post(f'/api/posts/{pid}/like', json={}).status_code == 401
    assert visitor.post('/api/auth/register', json=visitor_data).status_code == 201
    assert visitor.patch('/api/auth/me', json={'language': 'en'}).json()['language'] == 'en'
    assert visitor.post(f'/api/posts/{pid}/like', json={}).json() == {'like_count': 1, 'liked': True}
    assert visitor.post(f'/api/posts/{pid}/like', json={}).json()['like_count'] == 1
    assert visitor.get(f'/api/posts/{pid}').json()['liked'] is True
    assert visitor.post(f'/api/posts/{pid}/comments', json={'body': 'hello'}).status_code == 201
    assert owner.get(f'/api/posts/{pid}/comments').json()[0]['body'] == 'hello'
    report = visitor.post(f'/api/posts/{pid}/reports', json={'reason': 'test'}).json()
    assert visitor.delete(f'/api/posts/{pid}').status_code == 403
    assert visitor.get('/api/admin/reports').status_code == 403
    assert visitor.post(f'/api/posts/{pid}/like').status_code == 415
    assert visitor.post(f'/api/posts/{pid}/like', json={}, headers={'Origin': 'https://evil.example'}).status_code == 403
    with SessionLocal() as db:
        admin = db.scalar(select(User).where(User.email == owner_data['email']))
        admin.is_admin = True
        db.commit()
    assert owner.get('/api/admin/reports').json()[0]['id'] == report['id']
    assert owner.patch(f"/api/admin/reports/{report['id']}", json={'value': True}).json()['status'] == 'resolved'
    assert owner.patch(f'/api/admin/posts/{pid}', json={'value': True}).status_code == 200
    assert visitor.get(f'/api/posts/{pid}').status_code == 404
    assert visitor.get(f'/api/posts/{pid}/comments').status_code == 404
    assert owner.patch(f'/api/admin/posts/{pid}', json={'value': False}).status_code == 200
    visitor_id = visitor.get('/api/auth/me').json()['id']
    assert owner.patch(f'/api/admin/users/{visitor_id}', json={'value': True}).status_code == 200
    assert visitor.get('/api/auth/me').status_code == 401
    assert visitor.post('/api/auth/login', json={'email': visitor_data['email'], 'password': visitor_data['password']}).status_code == 401
    assert owner.patch(f'/api/admin/users/{visitor_id}', json={'value': False}).status_code == 200
    assert visitor.post('/api/auth/login', json={'email': visitor_data['email'], 'password': visitor_data['password']}).json()['language'] == 'en'
    assert visitor.delete(f'/api/posts/{pid}/like').json()['like_count'] == 0
    assert len(owner.get('/api/admin/actions').json()) == 5
    assert owner.delete(f'/api/posts/{pid}').status_code == 204
    assert visitor.get(f'/api/posts/{pid}').status_code == 404
    assert owner.get('/api/me/posts').json() == []


def test_upgrade_existing_schema_twice_preserves_data(tmp_path):
    import subprocess
    from sqlalchemy import create_engine, text
    path = tmp_path / 'old.db'
    old = create_engine(f'sqlite:///{path}')
    with old.begin() as db:
        db.execute(text('CREATE TABLE users (id INTEGER PRIMARY KEY, email VARCHAR(254), display_name VARCHAR(80), password_hash VARCHAR(256))'))
        db.execute(text('CREATE TABLE posts (id INTEGER PRIMARY KEY, user_id INTEGER, title VARCHAR(80), body TEXT, kind VARCHAR(16), price NUMERIC(12,2), currency VARCHAR(3), phone VARCHAR(100), whatsapp VARCHAR(100), telegram VARCHAR(100), created_at DATETIME)'))
        db.execute(text("INSERT INTO users VALUES (1, 'old@example.com', 'Old', 'stored')"))
        db.execute(text("INSERT INTO posts (id,user_id,title,body,kind,created_at) VALUES (1,1,'Old title','Old body','post','2026-01-01')"))
    env = dict(os.environ, DATABASE_URL=f'sqlite:///{path}')
    script = str(Path(__file__).resolve().parents[1] / 'init_db.py')
    for _ in range(2):
        subprocess.run([sys.executable, script], env=env, check=True, capture_output=True, text=True)
    with old.connect() as db:
        assert db.execute(text('SELECT title, is_hidden, is_deleted FROM posts')).one() == ('Old title', 0, 0)
        assert db.execute(text('SELECT language, is_admin, is_disabled, email_verified FROM users')).one() == (None, 0, 0, 1)
    old.dispose()
