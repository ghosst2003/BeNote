"""BeNote's initial API. Set DATABASE_URL to a dedicated MySQL database."""
import hashlib
import hmac
import os
import re
import secrets
import shutil
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import Cookie, Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, create_engine, select, func, delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker
from starlette.datastructures import UploadFile

DATABASE_URL = os.getenv('DATABASE_URL', 'mysql+pymysql://benote:benote@127.0.0.1:3306/benote?charset=utf8mb4')
COOKIE_SECURE = os.getenv('COOKIE_SECURE', 'false').lower() == 'true'
COOKIE_NAME = 'benote_session'
UPLOAD_DIR = Path(os.getenv('UPLOAD_DIR', str(Path(__file__).resolve().parent / 'uploads'))).resolve()
IMAGE_FORMATS = {'JPEG': ('jpg', 'image/jpeg'), 'PNG': ('png', 'image/png'), 'WEBP': ('webp', 'image/webp')}
engine = create_engine(DATABASE_URL, pool_pre_ping=True, connect_args={'check_same_thread': False} if DATABASE_URL.startswith('sqlite') else {})
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)

class Base(DeclarativeBase):
    pass

class User(Base):
    __tablename__ = 'users'
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(80), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    language: Mapped[str | None] = mapped_column(String(2), nullable=True)
    is_admin: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default='0')
    is_disabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default='0')

class LoginSession(Base):
    __tablename__ = 'login_sessions'
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

class Post(Base):
    __tablename__ = 'posts'
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(80), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    currency: Mapped[str | None] = mapped_column(String(3))
    phone: Mapped[str | None] = mapped_column(String(100))
    whatsapp: Mapped[str | None] = mapped_column(String(100))
    telegram: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    is_hidden: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default='0')
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default='0')
    images: Mapped[list['PostImage']] = relationship(order_by='PostImage.id', lazy='selectin')

class PostImage(Base):
    __tablename__ = 'post_images'
    id: Mapped[int] = mapped_column(primary_key=True)
    post_id: Mapped[int] = mapped_column(ForeignKey('posts.id'), nullable=False, index=True)
    storage_name: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    media_type: Mapped[str] = mapped_column(String(32), nullable=False)

class PostLike(Base):
    __tablename__ = 'post_likes'
    __table_args__ = (UniqueConstraint('post_id', 'user_id', name='uq_post_like_user'),)
    id: Mapped[int] = mapped_column(primary_key=True)
    post_id: Mapped[int] = mapped_column(ForeignKey('posts.id'), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), nullable=False, index=True)

class Comment(Base):
    __tablename__ = 'comments'
    id: Mapped[int] = mapped_column(primary_key=True)
    post_id: Mapped[int] = mapped_column(ForeignKey('posts.id'), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), nullable=False, index=True)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

class Report(Base):
    __tablename__ = 'reports'
    id: Mapped[int] = mapped_column(primary_key=True)
    post_id: Mapped[int] = mapped_column(ForeignKey('posts.id'), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default='open')
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

class AdminAction(Base):
    __tablename__ = 'admin_actions'
    id: Mapped[int] = mapped_column(primary_key=True)
    admin_id: Mapped[int] = mapped_column(ForeignKey('users.id'), nullable=False)
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    target_id: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

class LanguagePreference(BaseModel):
    language: Literal['zh', 'en']

class TextInput(BaseModel):
    body: str = Field(min_length=1, max_length=2000)
    @field_validator('body')
    @classmethod
    def nonblank(cls, value):
        value = value.strip()
        if not value: raise ValueError('empty')
        return value

class ReportInput(BaseModel):
    reason: str = Field(min_length=1, max_length=2000)
    @field_validator('reason')
    @classmethod
    def nonblank(cls, value):
        value = value.strip()
        if not value: raise ValueError('empty')
        return value

class StatusInput(BaseModel):
    value: bool

class Register(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=1, max_length=80)
    @field_validator('email')
    @classmethod
    def valid_email(cls, value):
        value = value.strip().lower()
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', value):
            raise ValueError('invalid email')
        return value
    @field_validator('display_name')
    @classmethod
    def valid_name(cls, value):
        value = value.strip()
        if not value: raise ValueError('empty name')
        return value

class Login(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=128)

class CreatePost(BaseModel):
    model_config = ConfigDict(extra='forbid')
    title: str = Field(min_length=1, max_length=80)
    body: str = Field(min_length=1, max_length=10000)
    kind: Literal['post', 'secondhand'] = 'post'
    price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    currency: Literal['CNY', 'USD', 'EUR'] | None = None
    phone: str | None = Field(default=None, max_length=100)
    whatsapp: str | None = Field(default=None, max_length=100)
    telegram: str | None = Field(default=None, max_length=100)
    @field_validator('title', 'body')
    @classmethod
    def nonblank(cls, value):
        value = value.strip()
        if not value: raise ValueError('empty field')
        return value
    @field_validator('phone', 'whatsapp', 'telegram')
    @classmethod
    def clean_contact(cls, value):
        return value.strip() or None if value is not None else None

app = FastAPI(title='BeNote API')

@app.middleware('http')
async def prevent_sensitive_caching(request, call_next):
    # An Origin from a browser must match the externally visible Host. The
    # reverse proxy must forward the original Host header. Non-browser clients
    # without an Origin can still use the API.
    origin = request.headers.get('origin')
    if request.method in {'POST', 'PATCH', 'PUT', 'DELETE'} and origin:
        parsed = urlsplit(origin)
        if parsed.scheme not in {'http', 'https'} or parsed.netloc.lower() != request.headers.get('host', '').lower():
            return JSONResponse(status_code=403, content={'detail': {'code': 'INVALID_REQUEST'}})
    path = request.url.path
    content_type = request.headers.get('content-type', '').split(';')[0].strip().lower()
    json_post = path in {'/api/auth/register', '/api/auth/login', '/api/posts'} or bool(re.fullmatch(r'/api/posts/\d+/(like|comments|reports)', path))
    if ((request.method == 'POST' and json_post) or request.method == 'PATCH') and content_type != 'application/json':
        response = JSONResponse(status_code=415, content={'detail': {'code': 'VALIDATION_ERROR'}})
    else:
        response = await call_next(request)
    if request.url.path.startswith('/api/'):
        response.headers['Cache-Control'] = 'private, no-store'
    return response

@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    return JSONResponse(status_code=422, content={'detail': {'code': 'VALIDATION_ERROR'}})

def error(status, code):
    raise HTTPException(status_code=status, detail={'code': code})

def db_session():
    with SessionLocal() as session:
        yield session

def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 600_000).hex()
    return f'pbkdf2_sha256${salt}${digest}'

def verify_password(password, stored):
    try:
        algorithm, salt, _ = stored.split('$')
        return algorithm == 'pbkdf2_sha256' and hmac.compare_digest(hash_password(password, salt), stored)
    except ValueError:
        return False

def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()

def current_user(benote_session: str | None = Cookie(default=None), db: Session = Depends(db_session)):
    if not benote_session or len(benote_session) > 200:
        return None
    record = db.get(LoginSession, token_hash(benote_session))
    if not record or record.expires_at <= utc_now():
        return None
    user = db.get(User, record.user_id)
    return user if user and not user.is_disabled else None

def require_user(user: User | None = Depends(current_user)):
    if not user: error(401, 'AUTH_REQUIRED')
    return user

def require_admin(user: User = Depends(require_user)):
    if not user.is_admin: error(403, 'ADMIN_REQUIRED')
    return user

def public_user(user):
    return {'id': user.id, 'email': user.email, 'display_name': user.display_name, 'language': user.language, 'is_admin': user.is_admin}

def create_login(response, db, user):
    token = secrets.token_urlsafe(32)
    db.add(LoginSession(token_hash=token_hash(token), user_id=user.id, expires_at=utc_now() + timedelta(days=30)))
    db.commit()
    response.set_cookie(COOKIE_NAME, token, max_age=30 * 24 * 60 * 60, httponly=True, secure=COOKIE_SECURE, samesite='lax', path='/')

@app.post('/api/auth/register', status_code=201)
def register(data: Register, response: Response, db: Session = Depends(db_session)):
    user = User(email=data.email, display_name=data.display_name, password_hash=hash_password(data.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        error(409, 'EMAIL_TAKEN')
    create_login(response, db, user)
    return public_user(user)

@app.post('/api/auth/login')
def login(data: Login, response: Response, db: Session = Depends(db_session)):
    user = db.scalar(select(User).where(User.email == data.email.strip().lower()))
    if not user or user.is_disabled or not verify_password(data.password, user.password_hash):
        error(401, 'INVALID_CREDENTIALS')
    create_login(response, db, user)
    return public_user(user)

@app.get('/api/auth/me')
def me(user: User = Depends(require_user)):
    return public_user(user)

@app.patch('/api/auth/me')
def update_me(data: LanguagePreference, user: User = Depends(require_user), db: Session = Depends(db_session)):
    user.language = data.language
    db.commit()
    return public_user(user)

@app.post('/api/auth/logout', status_code=204)
def logout(response: Response, benote_session: str | None = Cookie(default=None), db: Session = Depends(db_session)):
    if benote_session and len(benote_session) <= 200:
        record = db.get(LoginSession, token_hash(benote_session))
        if record:
            db.delete(record)
            db.commit()
    response.delete_cookie(COOKIE_NAME, path='/', secure=COOKIE_SECURE, httponly=True, samesite='lax')


def public_post(post, author_name, user, db):
    count = db.scalar(select(func.count()).select_from(PostLike).where(PostLike.post_id == post.id))
    liked = bool(user and db.scalar(select(PostLike.id).where(PostLike.post_id == post.id, PostLike.user_id == user.id)))
    return {'id': post.id, 'author_id': post.user_id, 'is_hidden': post.is_hidden, 'like_count': count, 'liked': liked, 'title': post.title, 'body': post.body, 'kind': post.kind,
            'price': float(post.price) if post.price is not None else None, 'currency': post.currency,
            'has_contacts': any(value and value.strip() for value in (post.phone, post.whatsapp, post.telegram)),
            'phone': post.phone if user else None,
            'whatsapp': post.whatsapp if user else None,
            'telegram': post.telegram if user else None,
            'author_name': author_name, 'created_at': post.created_at.isoformat() + 'Z',
            'images': [{'id': image.id, 'url': f'/api/images/{image.id}'} for image in post.images]}

@app.get('/api/posts')
def list_posts(user: User | None = Depends(current_user), db: Session = Depends(db_session)):
    rows = db.execute(select(Post, User.display_name).join(User, Post.user_id == User.id).where(Post.is_hidden == False, Post.is_deleted == False, User.is_disabled == False).order_by(Post.created_at.desc(), Post.id.desc()).limit(100)).all()
    return [public_post(post, name, user, db) for post, name in rows]

@app.get('/api/me/posts')
def list_my_posts(user: User = Depends(require_user), db: Session = Depends(db_session)):
    posts = db.scalars(select(Post).where(Post.user_id == user.id, Post.is_deleted == False).order_by(Post.created_at.desc(), Post.id.desc())).all()
    return [public_post(post, user.display_name, user, db) for post in posts]

@app.get('/api/posts/{post_id}')
def get_post(post_id: int, user: User | None = Depends(current_user), db: Session = Depends(db_session)):
    row = db.execute(select(Post, User.display_name).join(User, Post.user_id == User.id).where(Post.id == post_id, Post.is_hidden == False, Post.is_deleted == False, User.is_disabled == False)).first()
    if not row: error(404, 'POST_NOT_FOUND')
    return public_post(row[0], row[1], user, db)

@app.post('/api/posts', status_code=201)
def create_post(data: CreatePost, user: User = Depends(require_user), db: Session = Depends(db_session)):
    post = Post(**data.model_dump(), user_id=user.id)
    db.add(post)
    db.commit()
    db.refresh(post)
    return public_post(post, user.display_name, user, db)


@app.get('/api/images/{image_id}')
def get_image(image_id: int, user: User | None = Depends(current_user), db: Session = Depends(db_session)):
    image = db.get(PostImage, image_id)
    if not image or not (user and user.is_admin) and not db.scalar(select(Post.id).join(User, Post.user_id == User.id).where(Post.id == image.post_id, Post.is_hidden == False, Post.is_deleted == False, User.is_disabled == False)):
        error(404, 'IMAGE_NOT_FOUND')
    path = UPLOAD_DIR / image.storage_name
    if not path.is_file():
        error(404, 'IMAGE_NOT_FOUND')
    return FileResponse(path, media_type=image.media_type, headers={'X-Content-Type-Options': 'nosniff'})

@app.post('/api/posts/with-images', status_code=201, openapi_extra={
    'requestBody': {'required': True, 'content': {'multipart/form-data': {'schema': {
        'type': 'object', 'required': ['post'], 'properties': {
            'post': {'type': 'string', 'description': 'JSON-encoded post'},
            'images': {'type': 'array', 'items': {'type': 'string', 'format': 'binary'}},
        },
    }}}},
})
async def create_post_with_images(
    request: Request,
    x_requested_with: str | None = Header(default=None),
    user: User = Depends(require_user), db: Session = Depends(db_session),
):
    # A custom header prevents cross-site simple form submissions using a session cookie.
    if x_requested_with != 'XMLHttpRequest':
        error(403, 'INVALID_REQUEST')
    # Starlette spools uploaded files to disk. Override its default file-count
    # limit without retaining every image's contents in Python memory.
    async with request.form(max_files=float('inf')) as form:
        post = form.get('post')
        images = form.getlist('images')
        if not isinstance(post, str) or any(not isinstance(image, UploadFile) for image in images):
            error(422, 'VALIDATION_ERROR')
        try:
            data = CreatePost.model_validate_json(post)
        except ValidationError:
            error(422, 'VALIDATION_ERROR')

        written_paths = []
        try:
            UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
            record = Post(**data.model_dump(), user_id=user.id)
            db.add(record)
            db.flush()
            for upload in images:
                name, media_type = await run_in_threadpool(store_image, upload, written_paths)
                db.add(PostImage(post_id=record.id, storage_name=name, media_type=media_type))
            db.commit()
        except Exception:
            db.rollback()
            for path in written_paths:
                path.unlink(missing_ok=True)
            raise
    db.refresh(record)
    return public_post(record, user.display_name, user, db)

def store_image(upload, written_paths):
    # Pillow's decompression-bomb protection stays enabled for malicious images.
    try:
        upload.file.seek(0)
        with Image.open(upload.file) as picture:
            image_format = picture.format
            if image_format not in IMAGE_FORMATS:
                raise ValueError('unsupported image')
            picture.verify()
        upload.file.seek(0)
        with Image.open(upload.file) as picture:
            picture.load()  # Also reject truncated image data.
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        error(422, 'INVALID_IMAGE')
    extension, media_type = IMAGE_FORMATS[image_format]
    name = f'{secrets.token_hex(24)}.{extension}'
    path = UPLOAD_DIR / name
    upload.file.seek(0)
    with path.open('xb') as output:
        written_paths.append(path)
        shutil.copyfileobj(upload.file, output, length=1024 * 1024)
    return name, media_type

# All public operations use the same visibility rule, including image retrieval.
def visible_post(db, post_id):
    post = db.scalar(select(Post).join(User, Post.user_id == User.id).where(
        Post.id == post_id, Post.is_hidden == False, Post.is_deleted == False, User.is_disabled == False))
    if not post: error(404, 'POST_NOT_FOUND')
    return post

@app.delete('/api/posts/{post_id}', status_code=204)
def delete_post(post_id: int, user: User = Depends(require_user), db: Session = Depends(db_session)):
    post = db.get(Post, post_id)
    if not post or post.is_deleted: error(404, 'POST_NOT_FOUND')
    if post.user_id != user.id: error(403, 'FORBIDDEN')
    post.is_deleted = True
    db.commit()

@app.post('/api/posts/{post_id}/like')
def like_post(post_id: int, user: User = Depends(require_user), db: Session = Depends(db_session)):
    visible_post(db, post_id)
    if not db.scalar(select(PostLike.id).where(PostLike.post_id == post_id, PostLike.user_id == user.id)):
        db.add(PostLike(post_id=post_id, user_id=user.id))
        try: db.commit()
        except IntegrityError: db.rollback()  # Concurrent duplicate is already a like.
    return {'like_count': db.scalar(select(func.count()).select_from(PostLike).where(PostLike.post_id == post_id)), 'liked': True}

@app.delete('/api/posts/{post_id}/like')
def unlike_post(post_id: int, user: User = Depends(require_user), db: Session = Depends(db_session)):
    visible_post(db, post_id)
    like = db.scalar(select(PostLike).where(PostLike.post_id == post_id, PostLike.user_id == user.id))
    if like:
        db.delete(like)
        db.commit()
    return {'like_count': db.scalar(select(func.count()).select_from(PostLike).where(PostLike.post_id == post_id)), 'liked': False}

def comment_response(comment, name):
    return {'id': comment.id, 'author_name': name, 'body': comment.body, 'created_at': comment.created_at.isoformat() + 'Z'}

@app.get('/api/posts/{post_id}/comments')
def list_comments(post_id: int, db: Session = Depends(db_session)):
    visible_post(db, post_id)
    rows = db.execute(select(Comment, User.display_name).join(User, Comment.user_id == User.id).where(Comment.post_id == post_id, User.is_disabled == False).order_by(Comment.id)).all()
    return [comment_response(comment, name) for comment, name in rows]

@app.post('/api/posts/{post_id}/comments', status_code=201)
def create_comment(post_id: int, data: TextInput, user: User = Depends(require_user), db: Session = Depends(db_session)):
    visible_post(db, post_id)
    comment = Comment(post_id=post_id, user_id=user.id, body=data.body)
    db.add(comment)
    db.commit()
    return comment_response(comment, user.display_name)

@app.post('/api/posts/{post_id}/reports', status_code=201)
def create_report(post_id: int, data: ReportInput, user: User = Depends(require_user), db: Session = Depends(db_session)):
    visible_post(db, post_id)
    report = Report(post_id=post_id, user_id=user.id, reason=data.reason)
    db.add(report)
    db.commit()
    return {'id': report.id}

@app.get('/api/admin/reports')
def admin_reports(admin: User = Depends(require_admin), db: Session = Depends(db_session)):
    reports = db.scalars(select(Report).order_by(Report.id.desc())).all()
    return [{'id': r.id, 'post_id': r.post_id, 'user_id': r.user_id, 'reason': r.reason, 'status': r.status, 'created_at': r.created_at.isoformat() + 'Z'} for r in reports]

def audit(db, admin, action, target_id):
    db.add(AdminAction(admin_id=admin.id, action=action, target_id=target_id))
    db.commit()

@app.patch('/api/admin/reports/{report_id}')
def admin_report_status(report_id: int, data: StatusInput, admin: User = Depends(require_admin), db: Session = Depends(db_session)):
    report = db.get(Report, report_id)
    if not report: error(404, 'REPORT_NOT_FOUND')
    report.status = 'resolved' if data.value else 'open'
    audit(db, admin, 'resolve_report' if data.value else 'reopen_report', report_id)
    return {'id': report.id, 'status': report.status}

@app.get('/api/admin/posts')
def admin_posts(admin: User = Depends(require_admin), db: Session = Depends(db_session)):
    rows = db.execute(select(Post, User.display_name).join(User, Post.user_id == User.id).order_by(Post.id.desc())).all()
    return [{'id': p.id, 'title': p.title, 'author_name': name, 'is_hidden': p.is_hidden, 'is_deleted': p.is_deleted} for p, name in rows]

@app.patch('/api/admin/posts/{post_id}')
def admin_post_status(post_id: int, data: StatusInput, admin: User = Depends(require_admin), db: Session = Depends(db_session)):
    post = db.get(Post, post_id)
    if not post or post.is_deleted: error(404, 'POST_NOT_FOUND')
    post.is_hidden = data.value
    audit(db, admin, 'hide_post' if data.value else 'restore_post', post_id)
    return {'id': post.id, 'is_hidden': post.is_hidden}

@app.get('/api/admin/users')
def admin_users(admin: User = Depends(require_admin), db: Session = Depends(db_session)):
    return [{'id': u.id, 'email': u.email, 'display_name': u.display_name, 'is_disabled': u.is_disabled, 'is_admin': u.is_admin} for u in db.scalars(select(User).order_by(User.id.desc())).all()]

@app.patch('/api/admin/users/{user_id}')
def admin_user_status(user_id: int, data: StatusInput, admin: User = Depends(require_admin), db: Session = Depends(db_session)):
    user = db.get(User, user_id)
    if not user: error(404, 'USER_NOT_FOUND')
    if user.is_admin: error(403, 'ADMIN_PROTECTED')
    user.is_disabled = data.value
    if data.value:
        db.execute(delete(LoginSession).where(LoginSession.user_id == user.id))
    audit(db, admin, 'disable_user' if data.value else 'restore_user', user_id)
    return {'id': user.id, 'is_disabled': user.is_disabled}

@app.get('/api/admin/actions')
def admin_actions(admin: User = Depends(require_admin), db: Session = Depends(db_session)):
    return [{'id': a.id, 'admin_id': a.admin_id, 'action': a.action, 'target_id': a.target_id, 'created_at': a.created_at.isoformat() + 'Z'} for a in db.scalars(select(AdminAction).order_by(AdminAction.id.desc())).all()]

@app.get('/api/admin/posts/{post_id}')
def admin_post_detail(post_id: int, admin: User = Depends(require_admin), db: Session = Depends(db_session)):
    row = db.execute(select(Post, User.display_name).join(User, Post.user_id == User.id).where(Post.id == post_id)).first()
    if not row: error(404, 'POST_NOT_FOUND')
    result = public_post(row[0], row[1], admin, db)
    result['is_deleted'] = row[0].is_deleted
    return result
