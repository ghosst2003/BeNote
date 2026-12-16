import os
import io
import json
import sys
import tempfile
import uuid
from datetime import datetime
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
from app import AdminAction, Base, Comment, CommentDeletion, CommentImage, CommentReply, EmailToken, LoginSession, Post, PostImage, PostPrivacy, PostPublicId, PostTextFormat, PostLike, Report, SessionLocal, User, app, engine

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
            comment_ids = select(Comment.id).where((Comment.user_id.in_(ids)) | (Comment.post_id.in_(post_ids)))
            db.execute(delete(CommentImage).where(CommentImage.comment_id.in_(comment_ids)))
            db.execute(delete(CommentReply).where((CommentReply.comment_id.in_(comment_ids)) | (CommentReply.parent_id.in_(comment_ids))))
            db.execute(delete(CommentDeletion).where(CommentDeletion.comment_id.in_(comment_ids)))
            db.execute(delete(Comment).where((Comment.user_id.in_(ids)) | (Comment.post_id.in_(post_ids))))
            db.execute(delete(PostLike).where((PostLike.user_id.in_(ids)) | (PostLike.post_id.in_(post_ids))))
            db.execute(delete(PostImage).where(PostImage.post_id.in_(post_ids)))
            db.execute(delete(PostPublicId).where(PostPublicId.post_id.in_(post_ids)))
            db.execute(delete(PostPrivacy).where(PostPrivacy.post_id.in_(post_ids)))
            db.execute(delete(PostTextFormat).where(PostTextFormat.post_id.in_(post_ids)))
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

def test_feed_cursor_paginates_tied_timestamps_without_duplicates(clients):
    owner, visitor, suffix = clients
    email = f'alice@{suffix}.example'
    assert owner.post('/api/auth/register', json={
        'email': email, 'password': 'strong-password', 'display_name': 'Alice'
    }).status_code == 201
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        rows = [Post(user_id=user.id, title=f'Post {i}', body='Body', kind='post',
                     created_at=datetime(2026, 1, 1)) for i in range(103)]
        db.add_all(rows)
        db.commit()
        ids = [row.id for row in rows]

    first = visitor.get('/api/posts')
    assert first.status_code == 200
    assert [post['id'] for post in first.json()] == ids[::-1][:100]
    # A new item at the top after page one must not repeat or skip an older item.
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        db.add(Post(user_id=user.id, title='New', body='Body', kind='post', created_at=datetime(2026, 1, 2)))
        db.commit()
    second = visitor.get('/api/posts', params={'before_id': first.json()[-1]['id']})
    assert second.status_code == 200
    assert [post['id'] for post in second.json()] == ids[::-1][100:]
    assert visitor.get('/api/posts', params={'before_id': second.json()[-1]['id']}).json() == []

def test_feed_cursor_cannot_expose_private_or_hidden_posts(clients, monkeypatch):
    owner, visitor, suffix = clients
    monkeypatch.setattr(app_module, 'PRIVATE_POSTS_ENABLED', True)
    for client, name in ((owner, 'Owner'), (visitor, 'Other')):
        assert client.post('/api/auth/register', json={
            'email': f'{name.lower()}@{suffix}.example', 'password': 'strong-password', 'display_name': name
        }).status_code == 201
    private = owner.post('/api/posts', json={'title': 'Private', 'body': 'Body', 'visibility': 'private'}).json()
    hidden = owner.post('/api/posts', json={'title': 'Hidden', 'body': 'Body'}).json()
    with SessionLocal() as db:
        db.get(Post, hidden['id']).is_hidden = True
        db.commit()
    for anchor in (private['id'], hidden['id'], 2_000_000_000):
        response = visitor.get('/api/posts', params={'before_id': anchor})
        assert response.status_code == 404
        assert response.json()['detail']['code'] == 'POST_NOT_FOUND'
    assert owner.get('/api/posts', params={'before_id': private['id']}).status_code == 200
    assert owner.get('/api/posts', params={'before_id': hidden['id']}).status_code == 404
    assert visitor.get('/api/posts', params={'before_id': 0}).status_code == 422

def test_search_matches_title_or_body_and_treats_wildcards_as_literals(clients):
    owner, visitor, suffix = clients
    email = f'search@{suffix}.example'
    assert owner.post('/api/auth/register', json={
        'email': email, 'password': 'strong-password', 'display_name': 'Search'
    }).status_code == 201
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        rows = [
            Post(user_id=user.id, title='出售二手自行车', body='状态很好', kind='post'),
            Post(user_id=user.id, title='Used item', body='A Bicycle for sale', kind='post'),
            Post(user_id=user.id, title='Special 100%_\\ deal', body='Sale', kind='post'),
            Post(user_id=user.id, title='Special 100AB deal', body='Sale', kind='post'),
            Post(user_id=user.id, title='Contact only', body='Nothing here', kind='post',
                 phone='secret-phone', whatsapp='secret-whatsapp', telegram='secret-telegram'),
        ]
        db.add_all(rows)
        db.commit()
        chinese, english, special, decoy, contact = [post.id for post in rows]

    def search(query):
        response = visitor.get('/api/posts', params={'q': query})
        assert response.status_code == 200
        return [post['id'] for post in response.json()]

    assert search(' 自行车 ') == [chinese]
    assert search('bicy') == [english]
    assert search('%') == [special]
    assert search('_') == [special]
    assert search('\\') == [special]
    assert search('%_\\') == [special]
    assert search('100AB') == [decoy]
    for query in ('secret-phone', 'secret-whatsapp', 'secret-telegram', "' OR 1=1 --"):
        assert search(query) == []
    assert contact in search('Contact')
    assert search('  ') == [post['id'] for post in visitor.get('/api/posts').json()]
    assert visitor.get('/api/posts', params={'q': 'x' * 101}).status_code == 422

def test_search_respects_private_hidden_deleted_and_disabled_authors(clients):
    owner, visitor, suffix = clients
    owner_email = f'owner@{suffix}.example'
    other_email = f'other@{suffix}.example'
    for client, email in ((owner, owner_email), (visitor, other_email)):
        assert client.post('/api/auth/register', json={
            'email': email, 'password': 'strong-password', 'display_name': 'Member'
        }).status_code == 201
    with SessionLocal() as db:
        owner_user = db.scalar(select(User).where(User.email == owner_email))
        disabled_user = User(email=f'disabled@{suffix}.example', display_name='Disabled',
                             password_hash='unused', is_disabled=True)
        db.add(disabled_user)
        db.flush()
        rows = [
            Post(user_id=owner_user.id, title='target public', body='Text', kind='post'),
            Post(user_id=owner_user.id, title='target private', body='Text', kind='post'),
            Post(user_id=owner_user.id, title='target hidden', body='Text', kind='post', is_hidden=True),
            Post(user_id=owner_user.id, title='target deleted', body='Text', kind='post', is_deleted=True),
            Post(user_id=disabled_user.id, title='target disabled', body='Text', kind='post'),
        ]
        db.add_all(rows)
        db.flush()
        public, private, hidden, deleted, disabled = [row.id for row in rows]
        db.add(PostPrivacy(post_id=private))
        db.commit()

    with TestClient(app) as guest:
        assert [p['id'] for p in guest.get('/api/posts', params={'q': 'target'}).json()] == [public]
        assert guest.get('/api/posts', params={'q': 'target', 'before_id': private}).status_code == 404
    assert [p['id'] for p in visitor.get('/api/posts', params={'q': 'target'}).json()] == [public]
    assert visitor.get('/api/posts', params={'q': 'target', 'before_id': private}).status_code == 404
    assert [p['id'] for p in owner.get('/api/posts', params={'q': 'target'}).json()] == [private, public]
    for anchor in (hidden, deleted, disabled):
        assert owner.get('/api/posts', params={'q': 'target', 'before_id': anchor}).status_code == 404
    assert owner.get('/api/posts', params={'q': 'private', 'before_id': public}).status_code == 404

def test_search_paginates_matching_posts_before_limit(clients):
    owner, visitor, suffix = clients
    email = f'pages@{suffix}.example'
    assert owner.post('/api/auth/register', json={
        'email': email, 'password': 'strong-password', 'display_name': 'Pages'
    }).status_code == 201
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        matching = [Post(user_id=user.id, title=f'needle {i}', body='Text', kind='post',
                         created_at=datetime(2026, 1, 1)) for i in range(103)]
        # Newer unrelated posts must not consume the 100-result search limit.
        unrelated = [Post(user_id=user.id, title=f'other {i}', body='Text', kind='post',
                          created_at=datetime(2026, 1, 2)) for i in range(101)]
        db.add_all(matching + unrelated)
        db.commit()
        ids = [row.id for row in matching]

    first = visitor.get('/api/posts', params={'q': 'needle'})
    assert first.status_code == 200
    assert [post['id'] for post in first.json()] == ids[::-1][:100]
    second = visitor.get('/api/posts', params={'q': 'needle', 'before_id': first.json()[-1]['id']})
    assert second.status_code == 200
    assert [post['id'] for post in second.json()] == ids[::-1][100:]
    assert visitor.get('/api/posts', params={'q': 'needle', 'before_id': second.json()[-1]['id']}).json() == []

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
    assert owner.get('/api/capabilities').json() == {'private_posts': True, 'post_edit': True, 'rich_text': False, 'comment_threads': True, 'comment_images': False}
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
            assert name in {'post_privacy', 'post_public_ids', 'post_text_formats', 'comments', 'comment_replies', 'comment_deletions', 'comment_images'}
            return False
    monkeypatch.setattr(app_module, 'inspect', lambda bind: LegacySchema())
    monkeypatch.setattr(app_module, 'PRIVATE_POSTS_ENABLED', False)
    monkeypatch.setattr(app_module, 'PRIVATE_POSTS_ENFORCED', False)
    assert owner.get('/api/capabilities').json() == {'private_posts': False, 'post_edit': False, 'rich_text': False, 'comment_threads': False, 'comment_images': False}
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
    assert client.get('/api/capabilities').json() == {'private_posts': False, 'post_edit': False, 'rich_text': False, 'comment_threads': True, 'comment_images': False}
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


def test_comment_reply_and_delete_preserve_other_authors(clients):
    owner, visitor, suffix = clients
    assert owner.post('/api/auth/register', json={'email': f'owner@{suffix}.example', 'password': 'strong-password', 'display_name': 'Owner'}).status_code == 201
    assert visitor.post('/api/auth/register', json={'email': f'visitor@{suffix}.example', 'password': 'strong-password', 'display_name': 'Visitor'}).status_code == 201
    pid = owner.post('/api/posts', json={'title': 'First', 'body': 'Post body'}).json()['id']
    other = owner.post('/api/posts', json={'title': 'Second', 'body': 'Post body'}).json()['id']
    root = owner.post(f'/api/posts/{pid}/comments', json={'body': 'Root comment'}).json()
    reply = visitor.post(f'/api/posts/{pid}/comments', json={'body': 'A reply', 'parent_id': root['id']}).json()
    assert root['parent_id'] is None and root['is_owner'] is True
    assert reply['parent_id'] == root['id'] and reply['is_owner'] is True
    with TestClient(app) as guest:
        assert guest.post(f'/api/posts/{pid}/comments', json={'body': 'guest', 'parent_id': root['id']}).status_code == 401
        assert guest.delete(f"/api/posts/{pid}/comments/{root['id']}").status_code == 401
    assert visitor.post(f'/api/posts/{other}/comments', json={'body': 'wrong post', 'parent_id': root['id']}).status_code == 404
    assert visitor.post(f'/api/posts/{pid}/comments', json={'body': 'bad id', 'parent_id': True}).status_code == 422
    assert visitor.delete(f"/api/posts/{pid}/comments/{root['id']}").status_code == 403
    assert visitor.delete(f"/api/posts/{other}/comments/{root['id']}").status_code == 404
    assert owner.delete(f"/api/posts/{pid}/comments/{root['id']}").status_code == 200
    assert owner.delete(f"/api/posts/{pid}/comments/{root['id']}").status_code == 404
    assert visitor.post(f'/api/posts/{pid}/comments', json={'body': 'deleted target', 'parent_id': root['id']}).status_code == 404
    comments = visitor.get(f'/api/posts/{pid}/comments').json()
    assert len(comments) == 2
    assert sum(not comment['is_deleted'] for comment in comments) == 1
    assert comments[0]['is_deleted'] is True and comments[0]['body'] == '' and comments[0]['author_name'] is None
    assert comments[1]['body'] == 'A reply' and comments[1]['is_owner'] is True
    with SessionLocal() as db:
        assert db.get(Comment, root['id']).body == ''
    assert visitor.delete(f"/api/posts/{pid}/comments/{reply['id']}").status_code == 200
    assert visitor.get(f'/api/posts/{pid}/comments').json() == []


def test_comments_private_posts_and_disabled_parent(clients, monkeypatch):
    owner, visitor, suffix = clients
    monkeypatch.setattr(app_module, 'PRIVATE_POSTS_ENABLED', True)
    owner.post('/api/auth/register', json={'email': f'owner@{suffix}.example', 'password': 'strong-password', 'display_name': 'Owner'})
    visitor.post('/api/auth/register', json={'email': f'visitor@{suffix}.example', 'password': 'strong-password', 'display_name': 'Visitor'})
    private = owner.post('/api/posts', json={'title': 'Private', 'body': 'secret', 'visibility': 'private'}).json()['id']
    private_comment = owner.post(f'/api/posts/{private}/comments', json={'body': 'private'}).json()['id']
    assert visitor.post(f'/api/posts/{private}/comments', json={'body': 'no', 'parent_id': private_comment}).status_code == 404
    assert visitor.delete(f'/api/posts/{private}/comments/{private_comment}').status_code == 404
    public = owner.post('/api/posts', json={'title': 'Public', 'body': 'body'}).json()['id']
    root = visitor.post(f'/api/posts/{public}/comments', json={'body': 'parent'}).json()['id']
    child = owner.post(f'/api/posts/{public}/comments', json={'body': 'child', 'parent_id': root}).json()['id']
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == f'visitor@{suffix}.example'))
        user.is_disabled = True
        db.commit()
    comments = owner.get(f'/api/posts/{public}/comments').json()
    assert [comment['id'] for comment in comments] == [child]
    assert comments[0]['parent_id'] == root
    assert owner.post(f'/api/posts/{public}/comments', json={'body': 'no', 'parent_id': root}).status_code == 404


def test_comment_missing_tables_compatibility_and_enforcement(clients, monkeypatch, tmp_path):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    engine_old = create_engine(f'sqlite:///{tmp_path / "old-comments.db"}')
    Base.metadata.create_all(engine_old)
    CommentReply.__table__.drop(engine_old)
    CommentDeletion.__table__.drop(engine_old)
    with Session(engine_old) as db:
        assert app_module.comment_threads_available(db) is False
    monkeypatch.setattr(app_module, 'COMMENT_THREADS_ENFORCED', True)
    with Session(engine_old) as db:
        with pytest.raises(app_module.HTTPException) as exc:
            app_module.comment_threads_available(db)
        assert exc.value.status_code == 503
    engine_old.dispose()
    monkeypatch.setattr(app_module, 'COMMENT_THREADS_ENFORCED', False)
    owner, _, suffix = clients
    owner.post('/api/auth/register', json={'email': f'owner@{suffix}.example', 'password': 'strong-password', 'display_name': 'Owner'})
    pid = owner.post('/api/posts', json={'title': 'Post', 'body': 'body'}).json()['id']
    monkeypatch.setattr(app_module, 'comment_threads_available', lambda db: False)
    root = owner.post(f'/api/posts/{pid}/comments', json={'body': 'ordinary'}).json()
    assert owner.get(f'/api/posts/{pid}/comments').json()[0]['is_owner'] is True
    assert owner.post(f'/api/posts/{pid}/comments', json={'body': 'reply', 'parent_id': root['id']}).status_code == 503
    assert owner.delete(f"/api/posts/{pid}/comments/{root['id']}").status_code == 503
    def unavailable(db):
        app_module.error(503, 'COMMENT_THREADS_UNAVAILABLE')
    monkeypatch.setattr(app_module, 'comment_threads_available', unavailable)
    assert owner.post(f'/api/posts/{pid}/comments', json={'body': 'ordinary'}).status_code == 503


def test_comment_images_upload_reply_access_and_deletion(clients, monkeypatch):
    owner, visitor, suffix = clients
    monkeypatch.setattr(app_module, 'COMMENT_IMAGES_ENABLED', True)
    assert owner.post('/api/auth/register', json={'email': f'image-owner@{suffix}.example', 'password': 'strong-password', 'display_name': 'Owner'}).status_code == 201
    assert visitor.post('/api/auth/register', json={'email': f'image-visitor@{suffix}.example', 'password': 'strong-password', 'display_name': 'Visitor'}).status_code == 201
    pid = owner.post('/api/posts', json={'title': 'Images', 'body': 'post'}).json()['id']
    root = owner.post(f'/api/posts/{pid}/comments', json={'body': 'hello'}).json()['id']
    data = {'comment': json.dumps({'body': '', 'parent_id': root})}
    files = [('images', ('sample.png', make_image(), 'image/png'))]
    url = f'/api/posts/{pid}/comments/with-images'
    assert visitor.post(url, data=data, files=files).status_code == 403
    response = visitor.post(url, data=data, files=files, headers={'X-Requested-With':'XMLHttpRequest'})
    assert response.status_code == 201
    reply = response.json(); assert reply['body'] == '' and reply['parent_id'] == root and len(reply['images']) == 1
    image_url = reply['images'][0]['url']
    image = owner.get(image_url)
    assert image.status_code == 200 and image.headers['content-type'].startswith('image/png')
    assert image.headers['cache-control'] == 'private, no-store'
    assert owner.get(f'/api/posts/{pid}/comments').json()[1]['images'] == reply['images']
    assert owner.delete(f"/api/posts/{pid}/comments/{reply['id']}").status_code == 403
    assert visitor.delete(f"/api/posts/{pid}/comments/{reply['id']}").status_code == 200
    assert owner.get(image_url).status_code == 404
    assert not list(app_module.UPLOAD_DIR.iterdir())
    second = visitor.post(url, data={'comment':'{"body":"photo"}'}, files=files, headers={'X-Requested-With':'XMLHttpRequest'}).json()
    second_url = second['images'][0]['url']
    with SessionLocal() as db:
        account = db.scalar(select(User).where(User.email == f'image-visitor@{suffix}.example'))
        account.is_disabled = True
        db.commit()
    assert owner.get(second_url).status_code == 404


def test_comment_images_private_visibility_and_failed_upload_cleanup(clients, monkeypatch):
    owner, visitor, suffix = clients
    monkeypatch.setattr(app_module, 'COMMENT_IMAGES_ENABLED', True)
    monkeypatch.setattr(app_module, 'PRIVATE_POSTS_ENABLED', True)
    owner.post('/api/auth/register', json={'email': f'image-private@{suffix}.example', 'password': 'strong-password', 'display_name': 'Owner'})
    visitor.post('/api/auth/register', json={'email': f'image-other@{suffix}.example', 'password': 'strong-password', 'display_name': 'Other'})
    pid = owner.post('/api/posts', json={'title': 'Private', 'body': 'post', 'visibility':'private'}).json()['id']
    url = f'/api/posts/{pid}/comments/with-images'
    headers = {'X-Requested-With':'XMLHttpRequest'}
    files = [('images', ('ok.png', make_image(), 'image/png')), ('images', ('bad.png', b'not an image', 'image/png'))]
    assert owner.post(url, data={'comment':'{"body":"draft"}'}, files=files, headers=headers).status_code == 422
    assert owner.get(f'/api/posts/{pid}/comments').json() == []
    assert not list(app_module.UPLOAD_DIR.iterdir())
    result = owner.post(url, data={'comment':'{"body":""}'}, files=files[:1], headers=headers)
    assert result.status_code == 201
    image_url = result.json()['images'][0]['url']
    assert visitor.get(image_url).status_code == 404
    assert owner.get(image_url).status_code == 200


def test_comment_images_legacy_schema_and_enforcement(monkeypatch, tmp_path):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    old = create_engine(f'sqlite:///{tmp_path / "legacy-comment-images.db"}')
    Base.metadata.create_all(old)
    CommentImage.__table__.drop(old)
    monkeypatch.setattr(app_module, 'COMMENT_IMAGES_ENABLED', False)
    monkeypatch.setattr(app_module, 'COMMENT_IMAGES_ENFORCED', False)
    with Session(old) as db:
        assert app_module.comment_images_available(db) is False
    monkeypatch.setattr(app_module, 'COMMENT_IMAGES_ENFORCED', True)
    with Session(old) as db:
        with pytest.raises(app_module.HTTPException) as exc:
            app_module.comment_images_available(db)
        assert exc.value.status_code == 503
    old.dispose()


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


def _edit_request(client, post_id, revision, payload, keep_images=(), *, files=(), headers=None):
    request_headers = {'X-Requested-With': 'XMLHttpRequest'}
    if headers:
        request_headers.update(headers)
    return client.post(f'/api/posts/{post_id}/edit',
                       data={'post': json.dumps(payload), 'keep_images': json.dumps(list(keep_images)),
                             'revision': revision}, files=list(files), headers=request_headers)


def _register_edit_user(client, name, suffix):
    response = client.post('/api/auth/register', json={
        'email': f'{name}@{suffix}.example', 'password': 'strong-password', 'display_name': name,
    })
    assert response.status_code == 201, response.text


def test_edit_requires_author_and_rejects_hidden_or_deleted_posts(clients, monkeypatch):
    owner, other, suffix = clients
    _register_edit_user(owner, 'author', suffix)
    _register_edit_user(other, 'other', suffix)
    payload = {'title': 'Original', 'body': 'Original body'}
    post = owner.post('/api/posts', json=payload).json()
    post_id = post['id']
    revision = owner.get(f'/api/posts/{post_id}/edit').json()['revision']
    assert other.get(f'/api/posts/{post_id}/edit').status_code == 404
    assert _edit_request(other, post_id, revision, payload).status_code == 404
    with TestClient(app) as guest:
        assert guest.get(f'/api/posts/{post_id}/edit').status_code == 401
        assert _edit_request(guest, post_id, revision, payload).status_code == 401
    assert owner.post(f'/api/posts/{post_id}/edit', data={
        'post': json.dumps(payload), 'keep_images': '[]', 'revision': revision,
    }).status_code == 403
    monkeypatch.setattr(app_module, 'POST_EDIT_ENABLED', False)
    assert owner.get(f'/api/posts/{post_id}/edit').status_code == 200
    blocked = _edit_request(owner, post_id, revision, payload)
    assert blocked.status_code == 503 and blocked.json()['detail']['code'] == 'POST_EDIT_UNAVAILABLE'
    monkeypatch.setattr(app_module, 'POST_EDIT_ENABLED', True)
    with SessionLocal() as db:
        db.get(Post, post_id).is_hidden = True
        db.commit()
    assert owner.get(f'/api/posts/{post_id}/edit').status_code == 404
    assert _edit_request(owner, post_id, revision, payload).status_code == 404
    with SessionLocal() as db:
        record = db.get(Post, post_id)
        record.is_hidden = False
        record.is_deleted = True
        db.commit()
    assert owner.get(f'/api/posts/{post_id}/edit').status_code == 404
    assert _edit_request(owner, post_id, revision, payload).status_code == 404


def test_edit_validates_inputs_and_rejects_stale_revision(clients):
    owner, _, suffix = clients
    _register_edit_user(owner, 'author', suffix)
    payload = {'title': 'Original', 'body': 'Text'}
    post_id = owner.post('/api/posts', json=payload).json()['id']
    revision = owner.get(f'/api/posts/{post_id}/edit').json()['revision']
    contact_headers = {'X-Benote-Contacts-Enabled': '1'}
    for contact in ({}, {'phone': ' ', 'whatsapp': '\t', 'telegram': ''}):
        response = _edit_request(owner, post_id, revision, {**payload, **contact}, headers=contact_headers)
        assert response.status_code == 422 and response.json()['detail']['code'] == 'CONTACT_REQUIRED'
    for price in (None, '', '-1', '1.234'):
        response = _edit_request(owner, post_id, revision, {**payload, 'kind': 'secondhand', 'price': price})
        assert response.status_code == 422
    assert owner.get(f'/api/posts/{post_id}/edit').json()['revision'] == revision
    edited = {**payload, 'title': 'Changed', 'kind': 'secondhand', 'price': '0', 'currency': 'EUR', 'telegram': '@author'}
    response = _edit_request(owner, post_id, revision, edited, headers=contact_headers)
    assert response.status_code == 200, response.text
    assert response.json()['price'] == 0 and response.json()['telegram'] == '@author'
    conflict = _edit_request(owner, post_id, revision, {**payload, 'title': 'Stale'})
    assert conflict.status_code == 409 and conflict.json()['detail']['code'] == 'EDIT_CONFLICT'
    assert owner.get(f'/api/posts/{post_id}').json()['title'] == 'Changed'


def test_edit_privacy_switch_protects_post_and_image(clients, monkeypatch):
    owner, other, suffix = clients
    monkeypatch.setattr(app_module, 'PRIVATE_POSTS_ENABLED', True)
    _register_edit_user(owner, 'author', suffix)
    _register_edit_user(other, 'other', suffix)
    payload = {'title': 'Public', 'body': 'Text', 'visibility': 'public'}
    response = owner.post('/api/posts/with-images', data={'post': json.dumps(payload)},
                          files=[('images', ('book.png', make_image(), 'image/png'))],
                          headers={'X-Requested-With': 'XMLHttpRequest'})
    assert response.status_code == 201, response.text
    post = response.json()
    post_id, image = post['id'], post['images'][0]
    revision = owner.get(f'/api/posts/{post_id}/edit').json()['revision']
    response = _edit_request(owner, post_id, revision, {**payload, 'visibility': 'private'}, [image['id']])
    assert response.status_code == 200, response.text
    assert response.json()['visibility'] == 'private'
    assert other.get(f'/api/posts/{post_id}').status_code == 404
    assert other.get(image['url']).status_code == 404
    assert post_id not in [item['id'] for item in other.get('/api/posts').json()]
    assert owner.get(image['url']).content == make_image()
    monkeypatch.setattr(app_module, 'PRIVATE_POSTS_ENABLED', False)
    revision = owner.get(f'/api/posts/{post_id}/edit').json()['revision']
    response = _edit_request(owner, post_id, revision, {**payload, 'visibility': 'private', 'title': 'Edited privately'}, [image['id']])
    assert response.status_code == 200, response.text
    revision = owner.get(f'/api/posts/{post_id}/edit').json()['revision']
    response = _edit_request(owner, post_id, revision, payload, [image['id']])
    assert response.status_code == 200, response.text
    assert other.get(f'/api/posts/{post_id}').status_code == 200
    assert other.get(image['url']).content == make_image()
    revision = owner.get(f'/api/posts/{post_id}/edit').json()['revision']
    assert _edit_request(owner, post_id, revision, {**payload, 'visibility': 'private'}, [image['id']]).status_code == 503


def test_edit_images_are_atomic_and_only_allow_own_existing_images(clients):
    owner, other, suffix = clients
    _register_edit_user(owner, 'author', suffix)
    _register_edit_user(other, 'other', suffix)
    payload = {'title': 'Books', 'body': 'Two photos'}
    def create(client, count):
        result = client.post('/api/posts/with-images', data={'post': json.dumps(payload)},
                             files=[('images', (f'{i}.png', make_image(), 'image/png')) for i in range(count)],
                             headers={'X-Requested-With': 'XMLHttpRequest'})
        assert result.status_code == 201, result.text
        return result.json()
    post = create(owner, 2)
    foreign = create(other, 1)['images'][0]
    post_id = post['id']
    first, second = post['images']
    revision = owner.get(f'/api/posts/{post_id}/edit').json()['revision']
    original_files = {p.name: p.read_bytes() for p in app_module.UPLOAD_DIR.iterdir()}
    for ids in ([second['id'], first['id']], [first['id'], first['id']], [first['id'], foreign['id']]):
        assert _edit_request(owner, post_id, revision, payload, ids).status_code == 422
    bad_files = [('images', ('ok.png', make_image(), 'image/png')),
                 ('images', ('fake.png', b'not an image', 'image/png'))]
    response = _edit_request(owner, post_id, revision, {**payload, 'title': 'Must roll back'}, [first['id']], files=bad_files)
    assert response.status_code == 422 and response.json()['detail']['code'] == 'INVALID_IMAGE'
    assert {p.name: p.read_bytes() for p in app_module.UPLOAD_DIR.iterdir()} == original_files
    state = owner.get(f'/api/posts/{post_id}/edit').json()
    assert state['revision'] == revision and state['post']['title'] == 'Books'
    assert state['post']['images'] == post['images']
    response = _edit_request(owner, post_id, revision, {**payload, 'title': 'Updated'}, [first['id']],
                             files=[('images', ('new.jpg', make_image('JPEG'), 'image/jpeg'))])
    assert response.status_code == 200, response.text
    images = response.json()['images']
    assert len(images) == 2 and images[0] == first and images[1]['id'] != second['id']
    assert owner.get(first['url']).content == make_image()
    assert owner.get(second['url']).status_code == 404
    assert owner.get(images[1]['url']).content == make_image('JPEG')
    assert len(list(app_module.UPLOAD_DIR.iterdir())) == len(original_files)


def test_edit_does_not_remove_new_image_when_commit_outcome_is_uncertain(clients, monkeypatch):
    from sqlalchemy.orm import Session

    owner, _, suffix = clients
    _register_edit_user(owner, 'author', suffix)
    payload = {'title': 'Original', 'body': 'Text'}
    post_id = owner.post('/api/posts', json=payload).json()['id']
    revision = owner.get(f'/api/posts/{post_id}/edit').json()['revision']
    real_commit = Session.commit

    def commit_then_raise(session):
        real_commit(session)
        raise RuntimeError('connection lost after database committed')

    with monkeypatch.context() as patch:
        patch.setattr(Session, 'commit', commit_then_raise)
        with pytest.raises(RuntimeError, match='connection lost'):
            _edit_request(owner, post_id, revision, {**payload, 'title': 'Committed'},
                          files=[('images', ('new.png', make_image(), 'image/png'))])
    saved = owner.get(f'/api/posts/{post_id}').json()
    assert saved['title'] == 'Committed'
    assert len(saved['images']) == 1
    assert owner.get(saved['images'][0]['url']).content == make_image()


def test_edit_fails_closed_when_storage_is_nontransactional(clients, monkeypatch):
    owner, other, suffix = clients
    monkeypatch.setattr(app_module, 'PRIVATE_POSTS_ENABLED', True)
    _register_edit_user(owner, 'author', suffix)
    payload = {'title': 'Original', 'body': 'Text', 'visibility': 'public'}
    post_id = owner.post('/api/posts', json=payload).json()['id']
    revision = owner.get(f'/api/posts/{post_id}/edit').json()['revision']
    monkeypatch.setattr(app_module, 'privacy_storage_transactional', lambda db: False)
    for proposed in ({**payload, 'title': 'Changed'},
                     {**payload, 'title': 'Private', 'visibility': 'private'}):
        response = _edit_request(owner, post_id, revision, proposed)
        assert response.status_code == 503
        assert response.json()['detail']['code'] == 'PRIVATE_STORAGE_UNAVAILABLE'
        saved = owner.get(f'/api/posts/{post_id}/edit').json()
        assert saved['revision'] == revision
        assert saved['post']['title'] == 'Original' and saved['post']['visibility'] == 'public'
        assert other.get(f'/api/posts/{post_id}').status_code == 200


def test_opaque_post_links_are_stable_random_and_respect_visibility(clients, monkeypatch):
    owner, visitor, suffix = clients
    monkeypatch.setattr(app_module, 'PRIVATE_POSTS_ENABLED', True)
    assert owner.post('/api/auth/register', json={'email': f'owner@{suffix}.example', 'password': 'strong-password', 'display_name': 'Owner'}).status_code == 201
    assert visitor.post('/api/auth/register', json={'email': f'visitor@{suffix}.example', 'password': 'strong-password', 'display_name': 'Visitor'}).status_code == 201
    public = owner.post('/api/posts', json={'title': 'Public', 'body': 'public body'}).json()
    private = owner.post('/api/posts', json={'title': 'Private', 'body': 'private body', 'visibility': 'private'}).json()
    assert len(public['public_id']) == 32 and all(c in '0123456789abcdef' for c in public['public_id'])
    assert len(private['public_id']) == 32 and private['public_id'] != public['public_id']
    url = f"/api/public-posts/{public['public_id']}"
    assert visitor.get(url).json()['id'] == public['id']
    assert owner.get(f"/api/posts/{public['id']}").json()['public_id'] == public['public_id']
    assert owner.get(f"/api/public-posts/{private['public_id']}").status_code == 200
    assert visitor.get(f"/api/public-posts/{private['public_id']}").status_code == 404
    assert visitor.get(f"/api/posts/{private['id']}").status_code == 404
    with SessionLocal() as db:
        admin = db.scalar(select(User).where(User.email == f'visitor@{suffix}.example'))
        admin.is_admin = True
        db.commit()
    assert visitor.get(f"/api/public-posts/{private['public_id']}").status_code == 404
    snapshot = owner.get(f"/api/posts/{public['id']}/edit").json()
    edited = _edit_request(owner, public['id'], snapshot['revision'], {'title': 'Updated', 'body': 'updated body'})
    assert edited.status_code == 200 and edited.json()['public_id'] == public['public_id']
    assert visitor.get(url).json()['title'] == 'Updated'
    assert visitor.get('/api/public-posts/' + 'f' * 32).status_code == 404
    assert visitor.get('/api/public-posts/not-a-token').status_code == 404
    with SessionLocal() as db:
        record = db.get(Post, public['id'])
        record.is_hidden = True
        db.commit()
    assert owner.get(url).status_code == 404
    with SessionLocal() as db:
        record = db.get(Post, public['id'])
        record.is_hidden = False
        db.commit()
    assert owner.delete(f"/api/posts/{public['id']}").status_code == 204
    assert visitor.get(url).status_code == 404


def test_share_preview_returns_crawler_metadata_without_leaking_private_posts(clients, monkeypatch):
    owner, visitor, suffix = clients
    monkeypatch.setattr(app_module, 'PRIVATE_POSTS_ENABLED', True)
    assert owner.post('/api/auth/register', json={'email': f'share@{suffix}.example', 'password': 'strong-password', 'display_name': 'Share'}).status_code == 201
    public = owner.post('/api/posts', json={'title': 'A & B', 'body': 'A useful summary for link previews.'}).json()
    private = owner.post('/api/posts', json={'title': 'Private', 'body': 'Do not expose this', 'visibility': 'private'}).json()
    response = visitor.get(f"/api/share/{public['public_id']}")
    assert response.status_code == 200
    assert 'property="og:title" content="A &amp; B"' in response.text
    assert 'property="og:description" content="A useful summary for link previews."' in response.text
    assert f'property="og:url" content="http://testserver/api/share/{public["public_id"]}"' in response.text
    assert '<link rel="canonical"' in response.text
    assert 'http-equiv="refresh"' not in response.text
    assert f'/?post={public["public_id"]}' in response.text
    assert visitor.get(f"/api/share/{private['public_id']}").status_code == 404
def test_opaque_links_are_generated_for_multipart_posts(clients):
    owner, _, suffix = clients
    assert owner.post('/api/auth/register', json={'email': f'owner@{suffix}.example', 'password': 'strong-password', 'display_name': 'Owner'}).status_code == 201
    result = owner.post('/api/posts/with-images', data={'post': json.dumps({'title': 'Book', 'body': 'Text'})},
                        files={'images': ('book.png', make_image(), 'image/png')}, headers={'X-Requested-With': 'XMLHttpRequest'})
    assert result.status_code == 201
    post = result.json()
    assert len(post['public_id']) == 32
    assert owner.get(f"/api/public-posts/{post['public_id']}").json()['id'] == post['id']


def test_legacy_database_without_public_id_table_never_generates_transient_links(clients, monkeypatch):
    owner, _, suffix = clients
    assert owner.post('/api/auth/register', json={'email': f'owner@{suffix}.example', 'password': 'strong-password', 'display_name': 'Owner'}).status_code == 201
    monkeypatch.setattr(app_module, 'public_ids_table_available', lambda db: False)
    post = owner.post('/api/posts', json={'title': 'Legacy', 'body': 'Text'}).json()
    assert post['public_id'] is None
    assert owner.get(f"/api/posts/{post['id']}").json()['public_id'] is None
    assert owner.get('/api/public-posts/' + 'a' * 32).status_code == 404


def test_backfill_is_additive_and_idempotent(tmp_path):
    import subprocess
    from sqlalchemy import create_engine, text
    path = tmp_path / 'old-posts.db'
    old = create_engine(f'sqlite:///{path}')
    Base.metadata.create_all(old, tables=[User.__table__, Post.__table__])
    with old.begin() as conn:
        conn.execute(text("INSERT INTO users (id,email,display_name,password_hash) VALUES (1,'old@example.test','Old','stored')"))
        conn.execute(text("INSERT INTO posts (id,user_id,title,body,kind,created_at) VALUES (1,1,'Title','Body','post','2026-01-01')"))
    env = dict(os.environ, DATABASE_URL=f'sqlite:///{path}')
    script = str(Path(__file__).resolve().parents[1] / 'backfill_post_public_ids.py')
    subprocess.run([sys.executable, script], env=env, check=True, capture_output=True, text=True)
    from sqlalchemy import inspect
    assert not inspect(old).has_table('post_public_ids')
    subprocess.run([sys.executable, script, '--apply'], env=env, check=True, capture_output=True, text=True)
    with old.connect() as conn:
        first = conn.execute(text('SELECT public_id FROM post_public_ids WHERE post_id = 1')).scalar_one()
        assert len(first) == 32
        assert conn.execute(text('SELECT title,body FROM posts WHERE id=1')).one() == ('Title', 'Body')
    subprocess.run([sys.executable, script, '--apply'], env=env, check=True, capture_output=True, text=True)
    with old.connect() as conn:
        assert conn.execute(text('SELECT public_id FROM post_public_ids WHERE post_id = 1')).scalar_one() == first
    old.dispose()


def test_list_loads_public_ids_in_a_single_batch(clients):
    from sqlalchemy import event
    owner, _, suffix = clients
    assert owner.post('/api/auth/register', json={'email': f'owner@{suffix}.example', 'password': 'strong-password', 'display_name': 'Owner'}).status_code == 201
    for number in range(3):
        assert owner.post('/api/posts', json={'title': f'Book {number}', 'body': 'Text'}).status_code == 201
    queries = []
    def count_public_id_query(conn, cursor, statement, params, context, executemany):
        if statement.lower().lstrip().startswith('select') and 'post_public_ids' in statement.lower():
            queries.append(statement)
    event.listen(engine, 'before_cursor_execute', count_public_id_query)
    try:
        posts = owner.get('/api/me/posts').json()
    finally:
        event.remove(engine, 'before_cursor_execute', count_public_id_query)
    assert len(posts) == 3 and all(post['public_id'] for post in posts)
    assert len(queries) == 1


def test_rich_text_create_search_edit_and_legacy_safety(clients, monkeypatch):
    owner, visitor, suffix = clients
    _register_edit_user(owner, 'rich-owner', suffix)
    _register_edit_user(visitor, 'rich-visitor', suffix)
    monkeypatch.setattr(app_module, 'RICH_TEXT_ENABLED', True)
    assert owner.get('/api/capabilities').json()['rich_text'] is True
    body = '你好🚲 bikes\nSecond line'
    formats = [{'start': 1, 'end': 3, 'color': 'red'},
               {'start': 4, 'end': 9, 'size': 'large'}]
    payload = {'title': 'Rich', 'body': body, 'body_format': formats}
    created = owner.post('/api/posts/with-images', data={'post': json.dumps(payload)},
                         headers={'X-Requested-With': 'XMLHttpRequest'})
    assert created.status_code == 201, created.text
    post = created.json()
    assert post['body'] == body and post['body_format'] == formats
    post_id = post['id']
    assert visitor.get(f'/api/posts/{post_id}').json()['body_format'] == formats
    results = visitor.get('/api/posts', params={'q': '🚲 bikes'}).json()
    assert [item['id'] for item in results] == [post_id]
    assert visitor.get(f'/api/posts/{post_id}/edit').status_code == 404

    snapshot = owner.get(f'/api/posts/{post_id}/edit').json()
    blocked = _edit_request(owner, post_id, snapshot['revision'], {'title': 'Rich', 'body': 'Different'})
    assert blocked.status_code == 409 and blocked.json()['detail']['code'] == 'RICH_TEXT_FIELD_REQUIRED'
    assert owner.get(f'/api/posts/{post_id}').json()['body_format'] == formats
    legacy = _edit_request(owner, post_id, snapshot['revision'], {'title': 'Renamed', 'body': body})
    assert legacy.status_code == 200 and legacy.json()['body_format'] == formats

    snapshot = owner.get(f'/api/posts/{post_id}/edit').json()
    changed = {'title': 'Updated', 'body': 'New 🚲 text',
               'body_format': [{'start': 4, 'end': 5, 'color': 'blue', 'size': 'small'}]}
    result = _edit_request(owner, post_id, snapshot['revision'], changed)
    assert result.status_code == 200 and result.json()['body_format'] == changed['body_format']
    assert _edit_request(owner, post_id, snapshot['revision'], changed).status_code == 409
    snapshot = owner.get(f'/api/posts/{post_id}/edit').json()
    cleared = _edit_request(owner, post_id, snapshot['revision'], {**changed, 'body_format': []})
    assert cleared.status_code == 200 and cleared.json()['body_format'] == []


@pytest.mark.parametrize('bad_format', [
    [{'start': 0, 'end': 8, 'color': 'red'}],
    [{'start': -1, 'end': 1, 'color': 'red'}],
    [{'start': 0, 'end': 2, 'color': 'red'}, {'start': 1, 'end': 3, 'size': 'small'}],
    [{'start': True, 'end': 1, 'color': 'red'}],
    [{'start': 0, 'end': 1, 'color': 'red;display:none'}],
    [{'start': 0, 'end': 1, 'size': '999px'}],
    [{'start': 0, 'end': 1}],
    [{'start': 0, 'end': 1, 'color': 'red', 'html': '<script>'}],
])
def test_rich_text_rejects_unsafe_or_invalid_ranges(clients, monkeypatch, bad_format):
    owner, _, suffix = clients
    _register_edit_user(owner, 'invalid-rich', suffix)
    monkeypatch.setattr(app_module, 'RICH_TEXT_ENABLED', True)
    response = owner.post('/api/posts', json={'title': 'test', 'body': 'A🚲B', 'body_format': bad_format})
    assert response.status_code == 422
    assert owner.get('/api/me/posts').json() == []


def test_rich_text_rejects_ambiguous_whitespace_and_accepts_unicode_codepoints(clients, monkeypatch):
    owner, _, suffix = clients
    _register_edit_user(owner, 'unicode-rich', suffix)
    monkeypatch.setattr(app_module, 'RICH_TEXT_ENABLED', True)
    fmt = [{'start': 1, 'end': 2, 'color': 'green'}]
    assert owner.post('/api/posts', json={'title': 'x', 'body': ' A🚲B ', 'body_format': fmt}).status_code == 422
    response = owner.post('/api/posts', json={'title': 'x', 'body': 'A🚲B', 'body_format': fmt})
    assert response.status_code == 201 and response.json()['body_format'] == fmt


def test_bold_italic_round_trip_and_format_revision(clients, monkeypatch):
    owner, visitor, suffix = clients
    _register_edit_user(owner, 'styled-owner', suffix)
    _register_edit_user(visitor, 'styled-visitor', suffix)
    monkeypatch.setattr(app_module, 'RICH_TEXT_ENABLED', True)
    body = 'A🚲B\n语文'
    formats = [{'start': 1, 'end': 3, 'bold': True, 'italic': True},
               {'start': 4, 'end': 6, 'italic': True, 'color': 'blue', 'size': 'small'}]
    payload = {'title': 'Styles', 'body': body, 'body_format': formats}
    response = owner.post('/api/posts/with-images', data={'post': json.dumps(payload)},
                          headers={'X-Requested-With': 'XMLHttpRequest'})
    assert response.status_code == 201, response.text
    post_id = response.json()['id']
    assert response.json()['body_format'] == formats
    assert visitor.get(f'/api/posts/{post_id}').json()['body_format'] == formats
    assert any(item['id'] == post_id for item in visitor.get('/api/posts', params={'q': '🚲B'}).json())
    snapshot = owner.get(f'/api/posts/{post_id}/edit').json()
    # A cached color/size-only editor could silently omit bold/italic; it must
    # not replace those marks unless it explicitly supports the new version.
    old_formats = [{'start': 4, 'end': 6, 'color': 'blue', 'size': 'small'}]
    old_client = _edit_request(owner, post_id, snapshot['revision'], {**payload, 'body_format': old_formats})
    assert old_client.status_code == 409 and old_client.json()['detail']['code'] == 'RICH_TEXT_VERSION_REQUIRED'
    wrong_version = _edit_request(owner, post_id, snapshot['revision'], {**payload, 'body_format': []},
                                  headers={'X-Benote-Text-Format-Version': '1'})
    assert wrong_version.status_code == 409 and wrong_version.json()['detail']['code'] == 'RICH_TEXT_VERSION_REQUIRED'
    assert visitor.get(f'/api/posts/{post_id}').json()['body_format'] == formats
    legacy = _edit_request(owner, post_id, snapshot['revision'], {'title': 'Renamed', 'body': body})
    assert legacy.status_code == 200 and legacy.json()['body_format'] == formats
    snapshot = owner.get(f'/api/posts/{post_id}/edit').json()
    new_formats = [{'start': 1, 'end': 3, 'bold': True}]
    saved = _edit_request(owner, post_id, snapshot['revision'], {**payload, 'body_format': new_formats},
                          headers={'X-Benote-Text-Format-Version': '2'})
    assert saved.status_code == 200 and saved.json()['body_format'] == new_formats
    stale = _edit_request(owner, post_id, snapshot['revision'], payload,
                          headers={'X-Benote-Text-Format-Version': '2'})
    assert stale.status_code == 409 and stale.json()['detail']['code'] == 'EDIT_CONFLICT'
    assert visitor.get(f'/api/posts/{post_id}').json()['body_format'] == new_formats


@pytest.mark.parametrize('field', ['bold', 'italic'])
@pytest.mark.parametrize('value', [False, None, 0, 1, 'true', [], {}])
def test_boolean_format_flags_only_accept_true_or_omission(field, value):
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        app_module.CreatePost.model_validate({'title': 'test', 'body': 'A🚲B',
            'body_format': [{'start': 1, 'end': 2, 'color': 'red', field: value}]})


def test_plain_post_revision_remains_compatible_with_old_backend(clients):
    import hashlib
    owner, _, suffix = clients
    _register_edit_user(owner, 'plain-revision', suffix)
    post_id = owner.post('/api/posts', json={'title': 'Legacy', 'body': 'Original'}).json()['id']
    with SessionLocal() as db:
        post = db.get(Post, post_id)
        legacy = {'title': post.title, 'body': post.body, 'kind': post.kind,
                  'price': str(post.price) if post.price is not None else None,
                  'currency': post.currency, 'phone': post.phone, 'whatsapp': post.whatsapp,
                  'telegram': post.telegram, 'private': False,
                  'images': [image.id for image in post.images]}
        digest = hashlib.sha256(json.dumps(legacy, ensure_ascii=False, sort_keys=True,
                                            separators=(',', ':')).encode('utf-8')).hexdigest()
    assert owner.get(f'/api/posts/{post_id}/edit').json()['revision'] == digest


def test_format_only_concurrent_edit_invalidates_revision(clients, monkeypatch):
    owner, _, suffix = clients
    _register_edit_user(owner, 'format-revision', suffix)
    monkeypatch.setattr(app_module, 'RICH_TEXT_ENABLED', True)
    payload = {'title': 'Rich', 'body': 'Same text',
               'body_format': [{'start': 0, 'end': 4, 'color': 'red'}]}
    post_id = owner.post('/api/posts', json=payload).json()['id']
    revision = owner.get(f'/api/posts/{post_id}/edit').json()['revision']
    with SessionLocal() as db:
        db.get(PostTextFormat, post_id).ranges_json = json.dumps([{'start': 0, 'end': 4, 'color': 'blue'}])
        db.commit()
    stale = _edit_request(owner, post_id, revision, payload)
    assert stale.status_code == 409 and stale.json()['detail']['code'] == 'EDIT_CONFLICT'
    assert owner.get(f'/api/posts/{post_id}').json()['body_format'][0]['color'] == 'blue'


def test_missing_format_table_falls_back_only_before_enforcement(clients, monkeypatch):
    owner, visitor, suffix = clients
    _register_edit_user(owner, 'legacy-rich', suffix)
    post = owner.post('/api/posts', json={'title': 'Legacy', 'body': 'Plain text'}).json()
    real_inspect = app_module.inspect
    class OldSchema:
        def __init__(self, bind): self.inspector = real_inspect(bind)
        def has_table(self, table): return False if table == 'post_text_formats' else self.inspector.has_table(table)
    monkeypatch.setattr(app_module, 'inspect', OldSchema)
    monkeypatch.setattr(app_module, 'RICH_TEXT_ENABLED', False)
    monkeypatch.setattr(app_module, 'RICH_TEXT_ENFORCED', False)
    assert owner.get('/api/capabilities').json()['rich_text'] is False
    assert visitor.get(f"/api/posts/{post['id']}").json()['body_format'] == []
    response = owner.post('/api/posts', json={'title': 'Rich', 'body': 'Text',
                                                'body_format': [{'start': 0, 'end': 1, 'color': 'blue'}]})
    assert response.status_code == 503
    monkeypatch.setattr(app_module, 'RICH_TEXT_ENFORCED', True)
    assert visitor.get(f"/api/posts/{post['id']}").status_code == 503


def test_rich_text_private_visibility_and_writes_can_be_paused(clients, monkeypatch):
    owner, visitor, suffix = clients
    _register_edit_user(owner, 'private-rich', suffix)
    _register_edit_user(visitor, 'private-viewer', suffix)
    monkeypatch.setattr(app_module, 'PRIVATE_POSTS_ENABLED', True)
    monkeypatch.setattr(app_module, 'RICH_TEXT_ENABLED', True)
    payload = {'title': 'Private', 'body': 'Secret 🚲 words', 'visibility': 'private',
               'body_format': [{'start': 7, 'end': 8, 'color': 'purple'}]}
    result = owner.post('/api/posts', json=payload)
    assert result.status_code == 201
    post_id = result.json()['id']
    assert visitor.get(f'/api/posts/{post_id}').status_code == 404
    assert visitor.get('/api/posts', params={'q': 'Secret'}).json() == []
    assert owner.get(f'/api/posts/{post_id}').json()['body_format'] == payload['body_format']
    monkeypatch.setattr(app_module, 'RICH_TEXT_ENABLED', False)
    assert owner.get('/api/capabilities').json()['rich_text'] is False
    assert owner.get(f'/api/posts/{post_id}').json()['body_format'] == payload['body_format']
    snapshot = owner.get(f'/api/posts/{post_id}/edit').json()
    blocked = _edit_request(owner, post_id, snapshot['revision'], {**payload, 'body_format': []})
    assert blocked.status_code == 503
    assert owner.get(f'/api/posts/{post_id}').json()['body_format'] == payload['body_format']


def test_nontransactional_or_invalid_format_storage_fails_closed(clients, monkeypatch):
    owner, visitor, suffix = clients
    _register_edit_user(owner, 'broken-rich', suffix)
    monkeypatch.setattr(app_module, 'RICH_TEXT_ENABLED', True)
    payload = {'title': 'Rich', 'body': 'safe', 'body_format': [{'start': 0, 'end': 2, 'color': 'green'}]}
    monkeypatch.setattr(app_module, 'rich_text_storage_transactional', lambda db: False)
    assert owner.post('/api/posts', json=payload).status_code == 503
    assert owner.get('/api/me/posts').json() == []
    monkeypatch.setattr(app_module, 'rich_text_storage_transactional', lambda db: True)
    post_id = owner.post('/api/posts', json=payload).json()['id']
    with SessionLocal() as db:
        db.get(PostTextFormat, post_id).ranges_json = '[{"start":0,"end":100,"color":"red"}]'
        db.commit()
    response = visitor.get(f'/api/posts/{post_id}')
    assert response.status_code == 503 and response.json()['detail']['code'] == 'RICH_TEXT_STORAGE_INVALID'
