"""BeNote's initial API. Set DATABASE_URL to a dedicated MySQL database."""
import hashlib
import hmac
from html import escape
import json
import os
import re
import secrets
import shutil
import smtplib
import ssl
import logging
import threading
import time
from collections import deque
from email.message import EmailMessage
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import BackgroundTasks, Cookie, Depends, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, ValidationError, field_validator, model_validator
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, create_engine, select, func, delete, update, inspect, and_, or_, true, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker
from starlette.datastructures import UploadFile

DATABASE_URL = os.getenv('DATABASE_URL', 'mysql+pymysql://benote:benote@127.0.0.1:3306/benote?charset=utf8mb4')
COOKIE_SECURE = os.getenv('COOKIE_SECURE', 'false').lower() == 'true'
COOKIE_NAME = os.getenv('COOKIE_NAME', 'benote_session')
# Enable creation only after every public-serving process enforces privacy.
# Read restrictions remain active whenever the table exists, even if disabled.
PRIVATE_POSTS_ENABLED = os.getenv('PRIVATE_POSTS_ENABLED', 'false').lower() == 'true'
# Set permanently once private data can exist; unlike the creation switch,
# enforcement must remain on if creation is temporarily disabled.
PRIVATE_POSTS_ENFORCED = os.getenv('PRIVATE_POSTS_ENFORCED', 'true').lower() == 'true'
POST_EDIT_ENABLED = os.getenv('POST_EDIT_ENABLED', 'true').lower() == 'true'
# Enable writes only after the formats table and every serving process are upgraded.
RICH_TEXT_ENABLED = os.getenv('RICH_TEXT_ENABLED', 'false').lower() == 'true'
RICH_TEXT_ENFORCED = os.getenv('RICH_TEXT_ENFORCED', 'false').lower() == 'true'
# Enable after migration and keep enabled once reply or deletion data exists.
COMMENT_THREADS_ENFORCED = os.getenv('COMMENT_THREADS_ENFORCED', 'false').lower() == 'true'
# Enable uploads only after the image table and every serving backend are upgraded.
COMMENT_IMAGES_ENABLED = os.getenv('COMMENT_IMAGES_ENABLED', 'false').lower() == 'true'
COMMENT_IMAGES_ENFORCED = os.getenv('COMMENT_IMAGES_ENFORCED', 'false').lower() == 'true'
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
    email_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default='1')

class LoginSession(Base):
    __tablename__ = 'login_sessions'
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

class EmailToken(Base):
    __tablename__ = 'email_tokens'
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'), nullable=False, index=True)
    purpose: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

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

class PostPublicId(Base):
    """Stable random URL identifier; the integer primary key remains internal."""
    __tablename__ = 'post_public_ids'
    __table_args__ = {'mysql_engine': 'InnoDB'}
    post_id: Mapped[int] = mapped_column(ForeignKey('posts.id', ondelete='CASCADE'), primary_key=True)
    public_id: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)

class PostPrivacy(Base):
    __tablename__ = 'post_privacy'
    __table_args__ = {'mysql_engine': 'InnoDB'}
    post_id: Mapped[int] = mapped_column(ForeignKey('posts.id'), primary_key=True)

class PostTextFormat(Base):
    __tablename__ = 'post_text_formats'
    __table_args__ = {'mysql_engine': 'InnoDB'}
    post_id: Mapped[int] = mapped_column(ForeignKey('posts.id', ondelete='CASCADE'), primary_key=True)
    ranges_json: Mapped[str] = mapped_column(Text, nullable=False)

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

class CommentReply(Base):
    """The optional parent of a comment; existing comments remain top-level."""
    __tablename__ = 'comment_replies'
    __table_args__ = {'mysql_engine': 'InnoDB'}
    comment_id: Mapped[int] = mapped_column(ForeignKey('comments.id', ondelete='CASCADE'), primary_key=True)
    parent_id: Mapped[int] = mapped_column(ForeignKey('comments.id'), nullable=False, index=True)

class CommentDeletion(Base):
    """Keep a tombstone so deleting a parent never deletes another user's replies."""
    __tablename__ = 'comment_deletions'
    __table_args__ = {'mysql_engine': 'InnoDB'}
    comment_id: Mapped[int] = mapped_column(ForeignKey('comments.id', ondelete='CASCADE'), primary_key=True)

class CommentImage(Base):
    __tablename__ = 'comment_images'
    __table_args__ = {'mysql_engine': 'InnoDB'}
    id: Mapped[int] = mapped_column(primary_key=True)
    comment_id: Mapped[int] = mapped_column(ForeignKey('comments.id', ondelete='CASCADE'), nullable=False, index=True)
    storage_name: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    media_type: Mapped[str] = mapped_column(String(32), nullable=False)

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

class CommentInput(TextInput):
    model_config = ConfigDict(extra='forbid')
    parent_id: StrictInt | None = Field(default=None, gt=0)

class CommentImageInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    body: str = Field(default='', max_length=2000)
    parent_id: StrictInt | None = Field(default=None, gt=0)

    @field_validator('body')
    @classmethod
    def strip_body(cls, value):
        return value.strip()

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
    password_confirm: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=1, max_length=80)
    language: Literal['zh', 'en'] = 'zh'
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

class EmailRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    language: Literal['zh', 'en'] = 'zh'

    @field_validator('email')
    @classmethod
    def valid_email(cls, value):
        value = value.strip().lower()
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', value):
            raise ValueError('invalid email')
        return value

class TokenRequest(BaseModel):
    token: str = Field(min_length=20, max_length=200)

class ResetPassword(TokenRequest):
    password: str = Field(min_length=8, max_length=128)
    password_confirm: str = Field(min_length=8, max_length=128)

class BodyFormatRange(BaseModel):
    model_config = ConfigDict(extra='forbid')
    start: StrictInt = Field(ge=0)
    end: StrictInt = Field(ge=1)
    color: Literal['red', 'orange', 'green', 'blue', 'purple'] | None = None
    size: Literal['small', 'large'] | None = None
    bold: StrictBool | None = None
    italic: StrictBool | None = None

    @field_validator('bold', 'italic', mode='before')
    @classmethod
    def enabled_style_only(cls, value):
        # A disabled style is represented by omitting the field, not by
        # accepting strings, numbers, false, or null from a client.
        if value is not True:
            raise ValueError('style must be true or omitted')
        return value

    @model_validator(mode='after')
    def valid_style(self):
        if self.end <= self.start or (self.color is None and self.size is None and self.bold is None and self.italic is None):
            raise ValueError('invalid range')
        return self

def validate_body_format(body, ranges):
    previous_end = 0
    for item in ranges:
        if item.start < previous_end or item.end > len(body):
            raise ValueError('overlapping or out-of-range formatting')
        previous_end = item.end

class CreatePost(BaseModel):
    model_config = ConfigDict(extra='forbid')
    title: str = Field(min_length=1, max_length=80)
    body: str = Field(min_length=1, max_length=10000)
    kind: Literal['post', 'secondhand'] = 'post'
    visibility: Literal['public', 'private'] = 'public'
    price: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    currency: Literal['CNY', 'USD', 'EUR'] | None = None
    phone: str | None = Field(default=None, max_length=100)
    whatsapp: str | None = Field(default=None, max_length=100)
    telegram: str | None = Field(default=None, max_length=100)
    body_format: list[BodyFormatRange] | None = Field(default=None, max_length=256)

    @model_validator(mode='before')
    @classmethod
    def reject_trimmed_format(cls, value):
        if (isinstance(value, dict) and value.get('body_format') and
                isinstance(value.get('body'), str) and value['body'] != value['body'].strip()):
            raise ValueError('formatted body must already be trimmed')
        return value

    @model_validator(mode='after')
    def validate_format(self):
        if self.body_format:
            validate_body_format(self.body, self.body_format)
        return self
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
    json_post = path in {'/api/auth/register', '/api/auth/login', '/api/auth/resend-verification', '/api/auth/verify-email', '/api/auth/forgot-password', '/api/auth/reset-password', '/api/posts'} or bool(re.fullmatch(r'/api/posts/\d+/(like|comments|reports)', path))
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

def current_user(benote_session: str | None = Cookie(default=None, alias=COOKIE_NAME), db: Session = Depends(db_session)):
    if not benote_session or len(benote_session) > 200:
        return None
    record = db.get(LoginSession, token_hash(benote_session))
    if not record or record.expires_at <= utc_now():
        return None
    user = db.get(User, record.user_id)
    return user if user and not user.is_disabled and user.email_verified else None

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

# Per-process limits supplement per-account email cooldown. A reverse proxy or
# shared limiter should enforce deployment-wide limits when scaling workers.
_mail_rate_lock = threading.Lock()
_mail_rate_events = {}

def enforce_mail_rate(request):
    key = request.client.host if request.client else 'unknown'
    now = time.monotonic()
    with _mail_rate_lock:
        # Bound stale entries as well as requests from a single client.
        for old_key in list(_mail_rate_events):
            events = _mail_rate_events[old_key]
            while events and events[0] <= now - 60:
                events.popleft()
            if not events:
                del _mail_rate_events[old_key]
        events = _mail_rate_events.setdefault(key, deque())
        if len(events) >= 10 or len(_mail_rate_events) > 5000:
            error(429, 'RATE_LIMITED')
        events.append(now)

def mail_settings():
    host = os.getenv('MAIL_HOST', '').strip()
    username = os.getenv('MAIL_USERNAME', '')
    password = os.getenv('MAIL_PASSWORD', '')
    sender = os.getenv('MAIL_FROM', '').strip()
    security = os.getenv('MAIL_SECURITY', '').strip().lower()
    base = os.getenv('PUBLIC_BASE_URL', '').strip()
    try:
        port = int(os.getenv('MAIL_PORT', ''))
        parsed = urlsplit(base)
        local_http = parsed.scheme == 'http' and parsed.hostname in {'localhost', '127.0.0.1', '::1'}
        if not host or not sender or security not in {'ssl', 'starttls'} or not 1 <= port <= 65535:
            raise ValueError('incomplete')
        if bool(username) != bool(password) or '\n' in sender or '\r' in sender:
            raise ValueError('invalid credentials or sender')
        if (parsed.scheme != 'https' and not local_http) or not parsed.netloc or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError('invalid public URL')
        # Trigger validation of malformed ports while keeping the configured path.
        _ = parsed.port
        return {'host':host, 'port':port, 'username':username, 'password':password,
                'sender':sender, 'security':security, 'base':base.rstrip('/') + '/'}
    except (ValueError, TypeError):
        error(503, 'MAIL_UNAVAILABLE')

def send_auth_email(settings, email, purpose, token, language):
    fragment = 'verify_email' if purpose == 'verify' else 'reset_password'
    link = settings['base'] + '#' + fragment + '=' + token
    message = EmailMessage()
    message['From'] = settings['sender']
    message['To'] = email
    if language == 'en':
        message['Subject'] = 'Verify your BeNote email' if purpose == 'verify' else 'Reset your BeNote password'
        message.set_content(('Open the following link to verify your email:' if purpose == 'verify' else 'Open the following link to reset your password:') + '\n\n' + link + ('\n\nThis link expires in 24 hours.' if purpose == 'verify' else '\n\nThis link expires in 30 minutes.'))
    else:
        message['Subject'] = '验证您的 BeNote 邮箱' if purpose == 'verify' else '重置您的 BeNote 密码'
        message.set_content(('请打开以下链接验证邮箱：' if purpose == 'verify' else '请打开以下链接重置密码：') + '\n\n' + link + ('\n\n链接将在 24 小时后失效。' if purpose == 'verify' else '\n\n链接将在 30 分钟后失效。'))
    context = ssl.create_default_context()
    if settings['security'] == 'ssl':
        smtp = smtplib.SMTP_SSL(settings['host'], settings['port'], timeout=10, context=context)
    else:
        smtp = smtplib.SMTP(settings['host'], settings['port'], timeout=10)
    with smtp:
        if settings['security'] == 'starttls':
            smtp.ehlo()
            smtp.starttls(context=context)
            smtp.ehlo()
        if settings['username']:
            smtp.login(settings['username'], settings['password'])
        smtp.send_message(message)

def issue_email_token(db, user, purpose, language, settings):
    now = utc_now()
    last = db.scalar(select(EmailToken.created_at).where(EmailToken.user_id == user.id, EmailToken.purpose == purpose).order_by(EmailToken.created_at.desc()).limit(1))
    if last and last > now - timedelta(seconds=60):
        return
    # Replace earlier tokens only if sending and the transaction both succeed.
    db.execute(delete(EmailToken).where(EmailToken.user_id == user.id, EmailToken.purpose == purpose))
    token = secrets.token_urlsafe(32)
    db.add(EmailToken(token_hash=token_hash(token), user_id=user.id, purpose=purpose, created_at=now,
                      expires_at=now + (timedelta(hours=24) if purpose == 'verify' else timedelta(minutes=30))))
    db.flush()
    send_auth_email(settings, user.email, purpose, token, language)

def consume_email_token(db, token, purpose):
    now = utc_now()
    digest = token_hash(token)
    record = db.get(EmailToken, digest)
    if not record or record.purpose != purpose or record.used_at is not None or record.expires_at <= now:
        error(400, 'INVALID_TOKEN')
    # Keep a consistent lock order (user, then token) with email issuance and
    # login. This also serializes password resets with new session creation.
    user = db.scalar(select(User).where(User.id == record.user_id).with_for_update())
    if not user or user.is_disabled:
        error(400, 'INVALID_TOKEN')
    result = db.execute(update(EmailToken).where(EmailToken.token_hash == digest, EmailToken.purpose == purpose,
                        EmailToken.used_at.is_(None), EmailToken.expires_at > now).values(used_at=now))
    if result.rowcount != 1:
        db.rollback()
        error(400, 'INVALID_TOKEN')
    return user

@app.post('/api/auth/register', status_code=201)
def register(data: Register, request: Request, db: Session = Depends(db_session)):
    enforce_mail_rate(request)
    if data.password != data.password_confirm:
        error(422, 'PASSWORD_MISMATCH')
    settings = mail_settings()
    user = User(email=data.email, display_name=data.display_name, password_hash=hash_password(data.password),
                language=data.language, email_verified=False)
    db.add(user)
    try:
        db.flush()
        issue_email_token(db, user, 'verify', data.language, settings)
        db.commit()
    except IntegrityError:
        db.rollback()
        error(409, 'EMAIL_TAKEN')
    except (OSError, smtplib.SMTPException, ValueError):
        db.rollback()
        logging.getLogger('benote.mail').warning('Verification email delivery failed')
        error(503, 'MAIL_UNAVAILABLE')
    return {'verification_required': True}

@app.post('/api/auth/login')
def login(data: Login, response: Response, db: Session = Depends(db_session)):
    # Serialize password verification and session creation with password resets.
    # Otherwise an old-password login could create a session after a reset has
    # already removed all previous sessions.
    user = db.scalar(select(User).where(User.email == data.email.strip().lower()).with_for_update())
    if not user or user.is_disabled or not verify_password(data.password, user.password_hash):
        error(401, 'INVALID_CREDENTIALS')
    if not user.email_verified:
        error(403, 'EMAIL_NOT_VERIFIED')
    create_login(response, db, user)
    return public_user(user)

def send_requested_auth_email(email, purpose, language, settings):
    # Do lookup and delivery after sending the same response for every address;
    # waiting for SMTP only for existing accounts would reveal account status.
    with SessionLocal() as db:
        try:
            user = db.scalar(select(User).where(User.email == email).with_for_update())
            eligible = user and not user.is_disabled and (not user.email_verified if purpose == 'verify' else user.email_verified)
            if eligible:
                issue_email_token(db, user, purpose, language, settings)
                db.commit()
        except Exception:
            db.rollback()
            logging.getLogger('benote.mail').warning('Authentication email delivery failed')

@app.post('/api/auth/resend-verification')
def resend_verification(data: EmailRequest, request: Request, background_tasks: BackgroundTasks):
    enforce_mail_rate(request)
    settings = mail_settings()
    background_tasks.add_task(send_requested_auth_email, data.email, 'verify', data.language, settings)
    return {'ok': True}

@app.post('/api/auth/verify-email')
def verify_email(data: TokenRequest, db: Session = Depends(db_session)):
    user = consume_email_token(db, data.token, 'verify')
    user.email_verified = True
    db.commit()
    return {'ok': True}

@app.post('/api/auth/forgot-password')
def forgot_password(data: EmailRequest, request: Request, background_tasks: BackgroundTasks):
    enforce_mail_rate(request)
    settings = mail_settings()
    background_tasks.add_task(send_requested_auth_email, data.email, 'reset', data.language, settings)
    return {'ok': True}

@app.post('/api/auth/reset-password')
def reset_password(data: ResetPassword, db: Session = Depends(db_session)):
    if data.password != data.password_confirm:
        error(422, 'PASSWORD_MISMATCH')
    user = consume_email_token(db, data.token, 'reset')
    user.password_hash = hash_password(data.password)
    db.execute(delete(LoginSession).where(LoginSession.user_id == user.id))
    db.commit()
    return {'ok': True}

@app.get('/api/auth/me')
def me(user: User = Depends(require_user)):
    return public_user(user)

@app.patch('/api/auth/me')
def update_me(data: LanguagePreference, user: User = Depends(require_user), db: Session = Depends(db_session)):
    user.language = data.language
    db.commit()
    return public_user(user)

@app.post('/api/auth/logout', status_code=204)
def logout(response: Response, benote_session: str | None = Cookie(default=None, alias=COOKIE_NAME), db: Session = Depends(db_session)):
    if benote_session and len(benote_session) <= 200:
        record = db.get(LoginSession, token_hash(benote_session))
        if record:
            db.delete(record)
            db.commit()
    response.delete_cookie(COOKIE_NAME, path='/', secure=COOKIE_SECURE, httponly=True, samesite='lax')


def privacy_table_available(db):
    # Never infer privacy from a client-provided flag. A missing table is the
    # legacy schema; once enabled, missing storage fails closed.
    available = inspect(db.get_bind()).has_table('post_privacy')
    if (PRIVATE_POSTS_ENABLED or PRIVATE_POSTS_ENFORCED) and not available:
        error(503, 'PRIVATE_STORAGE_UNAVAILABLE')
    return available

def privacy_filter(user, available):
    if not available:
        return true()
    private = select(PostPrivacy.post_id).where(PostPrivacy.post_id == Post.id).exists()
    return or_(~private, Post.user_id == user.id) if user else ~private

def privacy_storage_transactional(db):
    dialect = db.get_bind().dialect.name
    if dialect == 'sqlite':
        return True
    if dialect not in {'mysql', 'mariadb'}:
        return False
    # A failed private insert must never leave a visible post without its marker.
    # INFORMATION_SCHEMA exposes metadata for the current database without
    # requiring application credentials to hold database-level DDL privileges.
    rows = db.execute(text("""SELECT TABLE_NAME, ENGINE FROM information_schema.TABLES
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME IN ('posts', 'post_images', 'post_privacy')""")).all()
    engines = {name.lower(): (engine or '').lower() for name, engine in rows}
    return all(engines.get(name) == 'innodb' for name in ('posts', 'post_images', 'post_privacy'))


def check_private_creation(visibility, db):
    available = privacy_table_available(db)
    if visibility == 'private':
        if not PRIVATE_POSTS_ENABLED or not available:
            error(503, 'PRIVATE_POSTS_UNAVAILABLE')
        if not privacy_storage_transactional(db):
            error(503, 'PRIVATE_STORAGE_UNAVAILABLE')
    return available

def rich_text_table_available(db):
    if 'post_text_formats_available' not in db.info:
        db.info['post_text_formats_available'] = inspect(db.connection()).has_table('post_text_formats')
    available = db.info['post_text_formats_available']
    if (RICH_TEXT_ENABLED or RICH_TEXT_ENFORCED) and not available:
        error(503, 'RICH_TEXT_STORAGE_UNAVAILABLE')
    return available

def rich_text_storage_transactional(db):
    dialect = db.get_bind().dialect.name
    if dialect == 'sqlite':
        return True
    if dialect not in {'mysql', 'mariadb'}:
        return False
    rows = db.execute(text("""SELECT TABLE_NAME, ENGINE FROM information_schema.TABLES
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME IN ('posts', 'post_text_formats')""")).all()
    engines = {name.lower(): (engine or '').lower() for name, engine in rows}
    return all(engines.get(name) == 'innodb' for name in ('posts', 'post_text_formats'))

def decode_body_format(body, raw):
    if raw is None:
        return []
    try:
        values = json.loads(raw)
        if not isinstance(values, list) or not values or len(values) > 256:
            raise ValueError('invalid stored formatting')
        ranges = [BodyFormatRange.model_validate(value) for value in values]
        validate_body_format(body, ranges)
        return [item.model_dump(exclude_none=True) for item in ranges]
    except (ValueError, TypeError, ValidationError):
        error(503, 'RICH_TEXT_STORAGE_INVALID')

def body_formats_for_posts(db, posts):
    ids = [post.id for post in posts]
    if not ids or not rich_text_table_available(db):
        return {}
    values = {}
    for start in range(0, len(ids), 500):
        values.update(db.execute(select(PostTextFormat.post_id, PostTextFormat.ranges_json)
                                 .where(PostTextFormat.post_id.in_(ids[start:start + 500]))).all())
    return values

def require_rich_text_write(db):
    if not rich_text_table_available(db) or not RICH_TEXT_ENABLED or not rich_text_storage_transactional(db):
        error(503, 'RICH_TEXT_UNAVAILABLE')

def encoded_body_format(ranges):
    return json.dumps([item.model_dump(exclude_none=True) for item in ranges], ensure_ascii=False,
                      separators=(',', ':'))

@app.get('/api/capabilities')
def capabilities(db: Session = Depends(db_session)):
    available = privacy_table_available(db)
    rich_available = rich_text_table_available(db)
    images_available = comment_images_available(db)
    return {'private_posts': PRIVATE_POSTS_ENABLED and available, 'post_edit': POST_EDIT_ENABLED and available,
            'rich_text': bool(RICH_TEXT_ENABLED and rich_available and rich_text_storage_transactional(db)),
            'comment_threads': comment_threads_available(db),
            'comment_images': bool(COMMENT_IMAGES_ENABLED and images_available and comment_threads_available(db))}

def public_ids_table_available(db):
    # Schema availability is cached only within this database session. A legacy
    # database stays readable without writing to it or manufacturing unstable IDs.
    if 'post_public_ids_available' not in db.info:
        db.info['post_public_ids_available'] = inspect(db.connection()).has_table('post_public_ids')
    return db.info['post_public_ids_available']


def add_post_public_id(db, post_id):
    if not public_ids_table_available(db):
        return
    dialect = db.get_bind().dialect.name
    if dialect in {'mysql', 'mariadb'}:
        rows = db.execute(text("""SELECT TABLE_NAME, ENGINE FROM information_schema.TABLES
            WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME IN ('posts', 'post_public_ids')""")).all()
        engines = {name.lower(): (engine or '').lower() for name, engine in rows}
        if any(engines.get(name) != 'innodb' for name in ('posts', 'post_public_ids')):
            error(503, 'PUBLIC_IDS_STORAGE_UNAVAILABLE')
    elif dialect != 'sqlite':
        error(503, 'PUBLIC_IDS_STORAGE_UNAVAILABLE')
    db.add(PostPublicId(post_id=post_id, public_id=secrets.token_hex(16)))


def public_ids_for_posts(db, posts):
    """Fetch one mapping batch per 500 posts, instead of one query per card."""
    ids = [post.id for post in posts]
    if not ids or not public_ids_table_available(db):
        return {}
    result = {}
    for start in range(0, len(ids), 500):
        result.update(db.execute(select(PostPublicId.post_id, PostPublicId.public_id)
                                 .where(PostPublicId.post_id.in_(ids[start:start + 500]))).all())
    return result


def public_post(post, author_name, user, db, privacy_available=None, public_ids=None, body_formats=None):
    if privacy_available is None:
        privacy_available = privacy_table_available(db)
    is_private = bool(privacy_available and db.get(PostPrivacy, post.id))
    count = db.scalar(select(func.count()).select_from(PostLike).where(PostLike.post_id == post.id))
    liked = bool(user and db.scalar(select(PostLike.id).where(PostLike.post_id == post.id, PostLike.user_id == user.id)))
    if public_ids is None:
        identifier = db.get(PostPublicId, post.id) if public_ids_table_available(db) else None
        public_id = identifier.public_id if identifier else None
    else:
        public_id = public_ids.get(post.id)
    if body_formats is None:
        body_formats = body_formats_for_posts(db, [post])
    body_format = decode_body_format(post.body, body_formats.get(post.id))
    return {'id': post.id, 'public_id': public_id, 'author_id': post.user_id, 'is_hidden': post.is_hidden, 'like_count': count, 'liked': liked, 'title': post.title, 'body': post.body, 'kind': post.kind,
            'body_format': body_format,
            'price': float(post.price) if post.price is not None else None, 'currency': post.currency,
            'visibility': 'private' if is_private else 'public',
            'has_contacts': any(value and value.strip() for value in (post.phone, post.whatsapp, post.telegram)),
            'phone': post.phone if user else None,
            'whatsapp': post.whatsapp if user else None,
            'telegram': post.telegram if user else None,
            'author_name': author_name, 'created_at': post.created_at.isoformat() + 'Z',
            'images': [{'id': image.id, 'url': f'/api/images/{image.id}'} for image in post.images]}

@app.get('/api/posts')
def list_posts(kind: Literal['post', 'secondhand'] | None = None, before_id: int | None = Query(default=None, ge=1), q: str | None = Query(default=None, max_length=100), user: User | None = Depends(current_user), db: Session = Depends(db_session)):
    available = privacy_table_available(db)
    query = select(Post, User.display_name).join(User, Post.user_id == User.id).where(Post.is_hidden == False, Post.is_deleted == False, User.is_disabled == False, privacy_filter(user, available))
    if kind is not None:
        query = query.where(Post.kind == kind)
    keyword = q.strip() if q is not None else ''
    if keyword:
        # autoescape preserves LIKE metacharacters as literal input. Using an
        # explicit escape character also makes backslashes literal on MySQL.
        # Contact fields intentionally never participate in a search.
        query = query.where(or_(Post.title.icontains(keyword, autoescape=True, escape='/'),
                                Post.body.icontains(keyword, autoescape=True, escape='/')))
    if before_id is not None:
        # Apply the same visibility, category and search constraints to the
        # cursor so it cannot reveal hidden or private posts' existence.
        cursor = db.execute(query.with_only_columns(Post.created_at, Post.id).where(Post.id == before_id)).first()
        if cursor is None:
            error(404, 'POST_NOT_FOUND')
        query = query.where(or_(Post.created_at < cursor.created_at,
                                and_(Post.created_at == cursor.created_at, Post.id < cursor.id)))
    rows = db.execute(query.order_by(Post.created_at.desc(), Post.id.desc()).limit(100)).all()
    public_ids = public_ids_for_posts(db, [post for post, _ in rows])
    body_formats = body_formats_for_posts(db, [post for post, _ in rows])
    return [public_post(post, name, user, db, available, public_ids, body_formats) for post, name in rows]

@app.get('/api/me/posts')
def list_my_posts(user: User = Depends(require_user), db: Session = Depends(db_session)):
    available = privacy_table_available(db)
    posts = db.scalars(select(Post).where(Post.user_id == user.id, Post.is_deleted == False).order_by(Post.created_at.desc(), Post.id.desc())).all()
    public_ids = public_ids_for_posts(db, posts)
    body_formats = body_formats_for_posts(db, posts)
    return [public_post(post, user.display_name, user, db, available, public_ids, body_formats) for post in posts]

@app.get('/api/public-posts/{public_id}')
def get_public_post(public_id: str, user: User | None = Depends(current_user), db: Session = Depends(db_session)):
    # A random identifier is not authorization: apply exactly the same access
    # rules used by the legacy detail endpoint, including private/hidden posts.
    if not re.fullmatch(r'[0-9a-f]{32}', public_id) or not public_ids_table_available(db):
        error(404, 'POST_NOT_FOUND')
    available = privacy_table_available(db)
    row = db.execute(select(Post, User.display_name).join(User, Post.user_id == User.id)
                     .join(PostPublicId, PostPublicId.post_id == Post.id)
                     .where(PostPublicId.public_id == public_id, Post.is_hidden == False,
                            Post.is_deleted == False, User.is_disabled == False,
                            privacy_filter(user, available))).first()
    if not row:
        error(404, 'POST_NOT_FOUND')
    return public_post(row[0], row[1], user, db, available)


@app.get('/api/share/{public_id}', response_class=HTMLResponse)
def share_preview(public_id: str, request: Request, user: User | None = Depends(current_user), db: Session = Depends(db_session)):
    """Return crawler-friendly metadata, then hand human visitors to the SPA.

    WeChat and other link unfurlers do not run the Vue application, so the
    share URL needs server-rendered Open Graph tags. The same visibility rules
    as the public JSON endpoint prevent private posts from leaking metadata.
    """
    if not re.fullmatch(r'[0-9a-f]{32}', public_id) or not public_ids_table_available(db):
        error(404, 'POST_NOT_FOUND')
    available = privacy_table_available(db)
    row = db.execute(select(Post, User.display_name).join(User, Post.user_id == User.id)
                     .join(PostPublicId, PostPublicId.post_id == Post.id)
                     .where(PostPublicId.public_id == public_id, Post.is_hidden == False,
                            Post.is_deleted == False, User.is_disabled == False,
                            privacy_filter(user, available))).first()
    if not row:
        error(404, 'POST_NOT_FOUND')
    post, author_name = row
    # Keep metadata compact and free of markup while retaining a useful teaser.
    description = re.sub(r'\s+', ' ', (post.body or '')).strip()
    if len(description) > 180:
        description = description[:177].rstrip() + '…'
    title = post.title.strip() or 'BeNote'
    description = description or title
    forwarded_proto = request.headers.get('x-forwarded-proto', '').split(',', 1)[0].strip().lower()
    scheme = forwarded_proto if forwarded_proto in {'http', 'https'} else request.url.scheme
    host = request.headers.get('host') or request.url.netloc
    origin = f'{scheme}://{host}'
    canonical = f'{origin}/api/share/{public_id}'
    app_url = f'/?post={public_id}'
    image = f'{origin}/api/images/{post.images[0].id}' if post.images else ''
    tags = [
        f'<title>{escape(title)} — BeNote</title>',
        f'<meta name="description" content="{escape(description, quote=True)}">',
        f'<meta property="og:type" content="article">',
        f'<meta property="og:site_name" content="BeNote">',
        f'<meta property="og:title" content="{escape(title, quote=True)}">',
        f'<meta property="og:description" content="{escape(description, quote=True)}">',
        f'<meta property="og:url" content="{escape(canonical, quote=True)}">',
        f'<link rel="canonical" href="{escape(canonical, quote=True)}">',
        f'<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{escape(title, quote=True)}">',
        f'<meta name="twitter:description" content="{escape(description, quote=True)}">',
    ]
    if image:
        tags.extend([
            f'<meta property="og:image" content="{escape(image, quote=True)}">',
            '<meta property="og:image:alt" content="BeNote post image">',
            f'<meta name="twitter:image" content="{escape(image, quote=True)}">',
        ])
    html = '<!doctype html><html lang="en"><head><meta charset="utf-8">' + ''.join(tags)
    html += '</head><body><p>Opening BeNote…</p>'
    html += f'<script>location.replace({json.dumps(app_url)});</script></body></html>'
    return HTMLResponse(html, headers={'Cache-Control': 'public, max-age=60'})


@app.get('/api/posts/{post_id}')
def get_post(post_id: int, user: User | None = Depends(current_user), db: Session = Depends(db_session)):
    available = privacy_table_available(db)
    row = db.execute(select(Post, User.display_name).join(User, Post.user_id == User.id).where(Post.id == post_id, Post.is_hidden == False, Post.is_deleted == False, User.is_disabled == False, privacy_filter(user, available))).first()
    if not row: error(404, 'POST_NOT_FOUND')
    return public_post(row[0], row[1], user, db, available)

def validate_selected_contacts(data: CreatePost, contacts_enabled: str | None):
    # Older clients omit the header. The new composer signals an explicitly
    # selected contacts component; Pydantic has already stripped whitespace.
    if contacts_enabled == '1' and not any((data.phone, data.whatsapp, data.telegram)):
        error(422, 'CONTACT_REQUIRED')

def validate_product_price(data: CreatePost):
    if data.kind == 'secondhand' and data.price is None:
        error(422, 'PRICE_REQUIRED')


def owned_editable_post(db: Session, post_id: int, user: User, *, lock: bool = False):
    available = privacy_table_available(db)
    query = select(Post).where(Post.id == post_id, Post.user_id == user.id,
                               Post.is_hidden == False, Post.is_deleted == False,
                               privacy_filter(user, available))
    if lock:
        query = query.with_for_update()
    post = db.scalar(query)
    if not post:
        error(404, 'POST_NOT_FOUND')
    return post, available


def post_edit_revision(post: Post, private: bool, images=None, body_format=None):
    # Hash only editable state. Likes and comments do not invalidate a draft.
    state = {'title': post.title, 'body': post.body, 'kind': post.kind,
             'price': str(post.price) if post.price is not None else None,
             'currency': post.currency, 'phone': post.phone, 'whatsapp': post.whatsapp,
             'telegram': post.telegram, 'private': private,
             'images': [image.id for image in (post.images if images is None else images)]}
    # Keep revisions byte-for-byte compatible with older writers for plain posts.
    # Local preview reads from its own backend but saves through the live one.
    if body_format:
        state['body_format'] = body_format
    return hashlib.sha256(json.dumps(state, ensure_ascii=False, sort_keys=True,
                                     separators=(',', ':')).encode('utf-8')).hexdigest()


@app.get('/api/posts/{post_id}/edit')
def get_post_for_edit(post_id: int, user: User = Depends(require_user), db: Session = Depends(db_session)):
    # The read-only editor remains available for local preview when saving is
    # disabled; it never exposes anyone else's draft or hidden post.
    post, available = owned_editable_post(db, post_id, user)
    private = bool(available and db.get(PostPrivacy, post.id))
    rendered = public_post(post, user.display_name, user, db, available)
    return {'post': rendered,
            'revision': post_edit_revision(post, private, body_format=rendered['body_format'])}


@app.post('/api/posts/{post_id}/edit')
async def edit_post(post_id: int, request: Request,
                    x_requested_with: str | None = Header(default=None),
                    x_benote_contacts_enabled: str | None = Header(default=None),
                    x_benote_text_format_version: str | None = Header(default=None),
                    user: User = Depends(require_user), db: Session = Depends(db_session)):
    if not POST_EDIT_ENABLED:
        error(503, 'POST_EDIT_UNAVAILABLE')
    if x_requested_with != 'XMLHttpRequest':
        error(403, 'INVALID_REQUEST')
    async with request.form(max_files=float('inf')) as form:
        encoded, keep_encoded, revision = form.get('post'), form.get('keep_images'), form.get('revision')
        images = form.getlist('images')
        if (not isinstance(encoded, str) or not isinstance(keep_encoded, str)
                or not isinstance(revision, str) or not re.fullmatch(r'[0-9a-f]{64}', revision)
                or any(not isinstance(image, UploadFile) for image in images)):
            error(422, 'VALIDATION_ERROR')
        try:
            data = CreatePost.model_validate_json(encoded)
            keep_ids = json.loads(keep_encoded)
            if (not isinstance(keep_ids, list) or any(type(i) is not int or i <= 0 for i in keep_ids)
                    or len(set(keep_ids)) != len(keep_ids)):
                raise ValueError('invalid image ids')
        except (ValidationError, ValueError, TypeError):
            error(422, 'VALIDATION_ERROR')
        validate_selected_contacts(data, x_benote_contacts_enabled)
        validate_product_price(data)
        post, available = owned_editable_post(db, post_id, user, lock=True)
        # A locking read is needed for the related rows as well: under MySQL's
        # REPEATABLE READ, ordinary relationship loads can otherwise see a
        # snapshot from before another editor released the post row lock.
        marker = db.scalar(select(PostPrivacy).where(PostPrivacy.post_id == post.id).with_for_update()) if available else None
        edit_images = db.scalars(select(PostImage).where(PostImage.post_id == post.id)
                                 .order_by(PostImage.id).with_for_update()).all()
        formats_available = rich_text_table_available(db)
        format_row = db.scalar(select(PostTextFormat).where(PostTextFormat.post_id == post.id).with_for_update()) if formats_available else None
        existing_format = decode_body_format(post.body, format_row.ranges_json if format_row else None)
        private = bool(marker)
        if not hmac.compare_digest(revision, post_edit_revision(post, private, edit_images, existing_format)):
            error(409, 'EDIT_CONFLICT')
        if data.body_format is None and existing_format and data.body != post.body:
            error(409, 'RICH_TEXT_FIELD_REQUIRED')
        # A previous formatter may understand color/size but discard newer
        # bold/italic attributes while reserializing. Require an explicit
        # version from clients replacing formatting on such a post.
        if (data.body_format is not None and x_benote_text_format_version != '2'
                and any(item.get('bold') is True or item.get('italic') is True for item in existing_format)):
            error(409, 'RICH_TEXT_VERSION_REQUIRED')
        if data.body_format is not None and (data.body_format or existing_format):
            require_rich_text_write(db)
        old_ids = [image.id for image in edit_images]
        keep_set = set(keep_ids)
        if [i for i in old_ids if i in keep_set] != keep_ids:
            error(422, 'INVALID_IMAGES')
        # All rows, markers and image records must commit atomically.
        if not available or not privacy_storage_transactional(db):
            error(503, 'PRIVATE_STORAGE_UNAVAILABLE')
        if data.visibility == 'private' and not private:
            check_private_creation('private', db)
        removed = [image for image in edit_images if image.id not in keep_set]
        written_paths = []
        commit_started = False
        try:
            if images:
                UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
            for upload in images:
                name, media_type = await run_in_threadpool(store_image, upload, written_paths)
                db.add(PostImage(post_id=post.id, storage_name=name, media_type=media_type))
            values = data.model_dump(exclude={'visibility', 'body_format'})
            if data.kind == 'post':
                values['price'] = None
                values['currency'] = None
            for key, value in values.items():
                setattr(post, key, value)
            if data.body_format is not None:
                if data.body_format:
                    encoded_format = encoded_body_format(data.body_format)
                    if format_row:
                        format_row.ranges_json = encoded_format
                    else:
                        db.add(PostTextFormat(post_id=post.id, ranges_json=encoded_format))
                elif format_row:
                    db.delete(format_row)
            if data.visibility == 'private' and not private:
                db.add(PostPrivacy(post_id=post.id))
            elif data.visibility == 'public' and marker:
                db.delete(marker)
            for image in removed:
                db.delete(image)
            db.flush()
            commit_started = True
            db.commit()
        except Exception:
            db.rollback()
            # A failed commit can have succeeded on the server before the
            # connection failed. Keep files in this uncertain case: an orphan
            # is safer than deleting an image referenced by a committed row.
            if not commit_started:
                for path in written_paths:
                    try: path.unlink(missing_ok=True)
                    except OSError: logging.warning('Could not remove a staged image after an edit failure.')
            raise
    # Only database-owned, generated image names may be removed; a cleanup
    # failure leaves an inaccessible orphan rather than undoing committed data.
    for image in removed:
        if re.fullmatch(r'[0-9a-f]{48}\.(?:jpg|png|webp)', image.storage_name):
            try: (UPLOAD_DIR / image.storage_name).unlink(missing_ok=True)
            except OSError: logging.warning('Could not remove an obsolete post image.')
    db.expire(post, ['images'])
    return public_post(post, user.display_name, user, db, available)


@app.post('/api/posts', status_code=201)
def create_post(data: CreatePost, x_benote_contacts_enabled: str | None = Header(default=None), user: User = Depends(require_user), db: Session = Depends(db_session)):
    validate_selected_contacts(data, x_benote_contacts_enabled)
    validate_product_price(data)
    available = check_private_creation(data.visibility, db)
    if data.body_format:
        require_rich_text_write(db)
    post = Post(**data.model_dump(exclude={'visibility', 'body_format'}), user_id=user.id)
    db.add(post)
    db.flush()
    add_post_public_id(db, post.id)
    if data.visibility == 'private':
        db.add(PostPrivacy(post_id=post.id))
    if data.body_format:
        db.add(PostTextFormat(post_id=post.id, ranges_json=encoded_body_format(data.body_format)))
    db.commit()
    db.refresh(post)
    return public_post(post, user.display_name, user, db, available)


@app.get('/api/images/{image_id}')
def get_image(image_id: int, user: User | None = Depends(current_user), db: Session = Depends(db_session)):
    image = db.get(PostImage, image_id)
    available = privacy_table_available(db)
    if not image:
        error(404, 'IMAGE_NOT_FOUND')
    query = select(Post.id).join(User, Post.user_id == User.id).where(Post.id == image.post_id, privacy_filter(user, available))
    if not (user and user.is_admin):
        query = query.where(Post.is_hidden == False, Post.is_deleted == False, User.is_disabled == False)
    if not db.scalar(query):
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
    x_benote_contacts_enabled: str | None = Header(default=None),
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

        validate_selected_contacts(data, x_benote_contacts_enabled)
        validate_product_price(data)
        available = check_private_creation(data.visibility, db)
        if data.body_format:
            require_rich_text_write(db)
        written_paths = []
        try:
            UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
            record = Post(**data.model_dump(exclude={'visibility', 'body_format'}), user_id=user.id)
            db.add(record)
            db.flush()
            add_post_public_id(db, record.id)
            if data.visibility == 'private':
                db.add(PostPrivacy(post_id=record.id))
            if data.body_format:
                db.add(PostTextFormat(post_id=record.id, ranges_json=encoded_body_format(data.body_format)))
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
    return public_post(record, user.display_name, user, db, available)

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
def visible_post(db, post_id, user=None):
    available = privacy_table_available(db)
    post = db.scalar(select(Post).join(User, Post.user_id == User.id).where(
        Post.id == post_id, Post.is_hidden == False, Post.is_deleted == False, User.is_disabled == False,
        privacy_filter(user, available)))
    if not post: error(404, 'POST_NOT_FOUND')
    return post

@app.delete('/api/posts/{post_id}', status_code=204)
def delete_post(post_id: int, user: User = Depends(require_user), db: Session = Depends(db_session)):
    post = db.get(Post, post_id)
    if not post or post.is_deleted: error(404, 'POST_NOT_FOUND')
    if not db.scalar(select(Post.id).where(Post.id == post_id, privacy_filter(user, privacy_table_available(db)))):
        error(404, 'POST_NOT_FOUND')
    if post.user_id != user.id: error(403, 'FORBIDDEN')
    post.is_deleted = True
    db.commit()

@app.post('/api/posts/{post_id}/like')
def like_post(post_id: int, user: User = Depends(require_user), db: Session = Depends(db_session)):
    visible_post(db, post_id, user)
    if not db.scalar(select(PostLike.id).where(PostLike.post_id == post_id, PostLike.user_id == user.id)):
        db.add(PostLike(post_id=post_id, user_id=user.id))
        try: db.commit()
        except IntegrityError: db.rollback()  # Concurrent duplicate is already a like.
    return {'like_count': db.scalar(select(func.count()).select_from(PostLike).where(PostLike.post_id == post_id)), 'liked': True}

@app.delete('/api/posts/{post_id}/like')
def unlike_post(post_id: int, user: User = Depends(require_user), db: Session = Depends(db_session)):
    visible_post(db, post_id, user)
    like = db.scalar(select(PostLike).where(PostLike.post_id == post_id, PostLike.user_id == user.id))
    if like:
        db.delete(like)
        db.commit()
    return {'like_count': db.scalar(select(func.count()).select_from(PostLike).where(PostLike.post_id == post_id)), 'liked': False}

def comment_threads_available(db):
    # Local preview can point at an older production schema. Never require a
    # migration merely to load the existing, top-level comment list.
    if 'comment_threads_available' not in db.info:
        tables = {'comments', 'comment_replies', 'comment_deletions'}
        schema = inspect(db.connection())
        available = all(schema.has_table(name) for name in tables)
        if available and db.get_bind().dialect.name != 'sqlite':
            if db.get_bind().dialect.name not in {'mysql', 'mariadb'}:
                available = False
            else:
                rows = db.execute(text("""SELECT TABLE_NAME, ENGINE FROM information_schema.TABLES
                    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME IN
                    ('comments', 'comment_replies', 'comment_deletions')""")).all()
                engines = {name: (engine or '').lower() for name, engine in rows}
                available = all(engines.get(name) == 'innodb' for name in tables)
        db.info['comment_threads_available'] = available
    available = db.info['comment_threads_available']
    if COMMENT_THREADS_ENFORCED and not available: error(503, 'COMMENT_THREADS_UNAVAILABLE')
    return available

def comment_images_available(db):
    if 'comment_images_available' not in db.info:
        available = inspect(db.connection()).has_table('comment_images')
        if available and db.get_bind().dialect.name != 'sqlite':
            if db.get_bind().dialect.name not in {'mysql', 'mariadb'}:
                available = False
            else:
                rows = db.execute(text("""SELECT TABLE_NAME, ENGINE FROM information_schema.TABLES
                    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME IN ('comments', 'comment_images')""")).all()
                engines = {name: (engine or '').lower() for name, engine in rows}
                available = all(engines.get(name) == 'innodb' for name in ('comments', 'comment_images'))
        db.info['comment_images_available'] = available
    available = db.info['comment_images_available']
    if (COMMENT_IMAGES_ENABLED or COMMENT_IMAGES_ENFORCED) and not available:
        error(503, 'COMMENT_IMAGES_UNAVAILABLE')
    return available

def comment_response(comment, name, user=None, parent_id=None, deleted=False, images=None):
    return {'id': comment.id, 'author_name': None if deleted else name,
            'body': '' if deleted else comment.body,
            'created_at': comment.created_at.isoformat() + 'Z',
            'parent_id': parent_id, 'is_owner': bool(user and comment.user_id == user.id and not deleted),
            'is_deleted': deleted, 'images': [] if deleted else (images or [])}

@app.get('/api/posts/{post_id}/comments')
def list_comments(post_id: int, user: User | None = Depends(current_user), db: Session = Depends(db_session)):
    visible_post(db, post_id, user)
    rows = db.execute(select(Comment, User.display_name).join(User, Comment.user_id == User.id).where(Comment.post_id == post_id, User.is_disabled == False).order_by(Comment.id)).all()
    image_map = {}
    if comment_images_available(db):
        images = db.scalars(select(CommentImage).join(Comment, CommentImage.comment_id == Comment.id)
                            .where(Comment.post_id == post_id).order_by(CommentImage.id)).all()
        for image in images:
            image_map.setdefault(image.comment_id, []).append({'id': image.id, 'url': f'/api/comment-images/{image.id}'})
    if not comment_threads_available(db):
        return [comment_response(comment, name, user, images=image_map.get(comment.id)) for comment, name in rows]
    parents = dict(db.execute(select(CommentReply.comment_id, CommentReply.parent_id).join(Comment, CommentReply.comment_id == Comment.id).where(Comment.post_id == post_id)).all())
    deleted = set(db.scalars(select(CommentDeletion.comment_id).join(Comment, CommentDeletion.comment_id == Comment.id).where(Comment.post_id == post_id)).all())
    # Only retain a deleted comment as a placeholder if a visible descendant
    # needs it. This keeps both the count and the thread free of empty leaves.
    visible_ids = {comment.id for comment, _ in rows if comment.id not in deleted}
    parents_to_keep = set()
    for comment_id in visible_ids:
        current = parents.get(comment_id)
        while current is not None and current not in parents_to_keep:
            parents_to_keep.add(current)
            current = parents.get(current)
    return [comment_response(comment, name, user, parents.get(comment.id), comment.id in deleted, image_map.get(comment.id))
            for comment, name in rows if comment.id not in deleted or comment.id in parents_to_keep]

@app.post('/api/posts/{post_id}/comments', status_code=201)
def create_comment(post_id: int, data: CommentInput, user: User = Depends(require_user), db: Session = Depends(db_session)):
    visible_post(db, post_id, user)
    threads_available = comment_threads_available(db)
    comment_images_available(db)
    if data.parent_id is not None:
        if not threads_available: error(503, 'COMMENT_THREADS_UNAVAILABLE')
        # Locking the parent serializes replies with deletion on MySQL.
        parent = db.scalar(select(Comment).join(User, Comment.user_id == User.id).where(
            Comment.id == data.parent_id, Comment.post_id == post_id, User.is_disabled == False).with_for_update())
        deletion = db.scalar(select(CommentDeletion).where(CommentDeletion.comment_id == data.parent_id).with_for_update()) if parent else None
        if not parent or deletion: error(404, 'COMMENT_NOT_FOUND')
    comment = Comment(post_id=post_id, user_id=user.id, body=data.body)
    db.add(comment)
    if data.parent_id is not None:
        db.flush()
        db.add(CommentReply(comment_id=comment.id, parent_id=data.parent_id))
    db.commit()
    return comment_response(comment, user.display_name, user, data.parent_id)

@app.post('/api/posts/{post_id}/comments/with-images', status_code=201)
async def create_comment_with_images(post_id: int, request: Request,
        x_requested_with: str | None = Header(default=None),
        user: User = Depends(require_user), db: Session = Depends(db_session)):
    if x_requested_with != 'XMLHttpRequest': error(403, 'INVALID_REQUEST')
    visible_post(db, post_id, user)
    if not comment_threads_available(db) or not comment_images_available(db) or not COMMENT_IMAGES_ENABLED:
        error(503, 'COMMENT_IMAGES_UNAVAILABLE')
    async with request.form(max_files=9) as form:
        raw, uploads = form.get('comment'), form.getlist('images')
        if not isinstance(raw, str) or not 1 <= len(uploads) <= 9 or any(not isinstance(item, UploadFile) for item in uploads):
            error(422, 'VALIDATION_ERROR')
        try:
            data = CommentImageInput.model_validate_json(raw)
        except ValidationError:
            error(422, 'VALIDATION_ERROR')
        if data.parent_id is not None:
            parent = db.scalar(select(Comment).join(User, Comment.user_id == User.id).where(
                Comment.id == data.parent_id, Comment.post_id == post_id, User.is_disabled == False).with_for_update())
            deletion = db.scalar(select(CommentDeletion).where(CommentDeletion.comment_id == data.parent_id).with_for_update()) if parent else None
            if not parent or deletion: error(404, 'COMMENT_NOT_FOUND')
        written = []
        try:
            UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
            comment = Comment(post_id=post_id, user_id=user.id, body=data.body)
            db.add(comment); db.flush()
            if data.parent_id is not None:
                db.add(CommentReply(comment_id=comment.id, parent_id=data.parent_id))
            images = []
            for upload in uploads:
                name, media_type = await run_in_threadpool(store_image, upload, written)
                image = CommentImage(comment_id=comment.id, storage_name=name, media_type=media_type)
                db.add(image); images.append(image)
            db.flush()
            result = comment_response(comment, user.display_name, user, data.parent_id,
                images=[{'id': image.id, 'url': f'/api/comment-images/{image.id}'} for image in images])
            db.commit()
            return result
        except BaseException:
            db.rollback()
            for path in written:
                try: path.unlink(missing_ok=True)
                except OSError: logging.warning('Could not remove a staged comment image.')
            raise

@app.get('/api/comment-images/{image_id}')
def get_comment_image(image_id: int, user: User | None = Depends(current_user), db: Session = Depends(db_session)):
    if not comment_images_available(db) or not comment_threads_available(db): error(404, 'IMAGE_NOT_FOUND')
    image = db.get(CommentImage, image_id)
    comment = db.get(Comment, image.comment_id) if image else None
    author = db.get(User, comment.user_id) if comment else None
    if not comment or not author or author.is_disabled or db.get(CommentDeletion, comment.id): error(404, 'IMAGE_NOT_FOUND')
    visible_post(db, comment.post_id, user)
    if not re.fullmatch(r'[0-9a-f]{48}\.(?:jpg|png|webp)', image.storage_name): error(404, 'IMAGE_NOT_FOUND')
    path = UPLOAD_DIR / image.storage_name
    if not path.is_file(): error(404, 'IMAGE_NOT_FOUND')
    return FileResponse(path, media_type=image.media_type, headers={'X-Content-Type-Options': 'nosniff', 'Cache-Control': 'private, no-store'})

@app.delete('/api/posts/{post_id}/comments/{comment_id}')
def delete_own_comment(post_id: int, comment_id: int, user: User = Depends(require_user), db: Session = Depends(db_session)):
    visible_post(db, post_id, user)
    if not comment_threads_available(db): error(503, 'COMMENT_THREADS_UNAVAILABLE')
    comment = db.scalar(select(Comment).where(Comment.id == comment_id, Comment.post_id == post_id).with_for_update())
    deletion = db.scalar(select(CommentDeletion).where(CommentDeletion.comment_id == comment_id).with_for_update()) if comment else None
    if not comment or deletion: error(404, 'COMMENT_NOT_FOUND')
    if comment.user_id != user.id: error(403, 'COMMENT_FORBIDDEN')
    images = db.scalars(select(CommentImage).where(CommentImage.comment_id == comment.id)).all() if comment_images_available(db) else []
    comment.body = ''
    db.add(CommentDeletion(comment_id=comment_id))
    db.commit()
    for image in images:
        if re.fullmatch(r'[0-9a-f]{48}\.(?:jpg|png|webp)', image.storage_name):
            try: (UPLOAD_DIR / image.storage_name).unlink(missing_ok=True)
            except OSError: logging.warning('Could not remove a deleted comment image.')
    return {'deleted': True}

@app.post('/api/posts/{post_id}/reports', status_code=201)
def create_report(post_id: int, data: ReportInput, user: User = Depends(require_user), db: Session = Depends(db_session)):
    visible_post(db, post_id, user)
    report = Report(post_id=post_id, user_id=user.id, reason=data.reason)
    db.add(report)
    db.commit()
    return {'id': report.id}

@app.get('/api/admin/reports')
def admin_reports(admin: User = Depends(require_admin), db: Session = Depends(db_session)):
    available = privacy_table_available(db)
    reports = db.scalars(select(Report).join(Post, Report.post_id == Post.id).where(privacy_filter(admin, available)).order_by(Report.id.desc())).all()
    return [{'id': r.id, 'post_id': r.post_id, 'user_id': r.user_id, 'reason': r.reason, 'status': r.status, 'created_at': r.created_at.isoformat() + 'Z'} for r in reports]

def audit(db, admin, action, target_id):
    db.add(AdminAction(admin_id=admin.id, action=action, target_id=target_id))
    db.commit()

@app.patch('/api/admin/reports/{report_id}')
def admin_report_status(report_id: int, data: StatusInput, admin: User = Depends(require_admin), db: Session = Depends(db_session)):
    available = privacy_table_available(db)
    report = db.scalar(select(Report).join(Post, Report.post_id == Post.id).where(Report.id == report_id, privacy_filter(admin, available)))
    if not report: error(404, 'REPORT_NOT_FOUND')
    report.status = 'resolved' if data.value else 'open'
    audit(db, admin, 'resolve_report' if data.value else 'reopen_report', report_id)
    return {'id': report.id, 'status': report.status}

@app.get('/api/admin/posts')
def admin_posts(admin: User = Depends(require_admin), db: Session = Depends(db_session)):
    available = privacy_table_available(db)
    rows = db.execute(select(Post, User.display_name).join(User, Post.user_id == User.id).where(privacy_filter(admin, available)).order_by(Post.id.desc())).all()
    return [{'id': p.id, 'title': p.title, 'author_name': name, 'is_hidden': p.is_hidden, 'is_deleted': p.is_deleted} for p, name in rows]

@app.patch('/api/admin/posts/{post_id}')
def admin_post_status(post_id: int, data: StatusInput, admin: User = Depends(require_admin), db: Session = Depends(db_session)):
    available = privacy_table_available(db)
    post = db.scalar(select(Post).where(Post.id == post_id, privacy_filter(admin, available)))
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
    available = privacy_table_available(db)
    query = select(AdminAction)
    if available:
        others_private_post = select(PostPrivacy.post_id).join(Post, Post.id == PostPrivacy.post_id).where(
            PostPrivacy.post_id == AdminAction.target_id, Post.user_id != admin.id).exists()
        others_private_report = select(Report.id).join(Post, Post.id == Report.post_id).join(
            PostPrivacy, PostPrivacy.post_id == Post.id).where(
            Report.id == AdminAction.target_id, Post.user_id != admin.id).exists()
        query = query.where(~or_(
            and_(AdminAction.action.in_(['hide_post', 'restore_post']), others_private_post),
            and_(AdminAction.action.in_(['resolve_report', 'reopen_report']), others_private_report),
        ))
    return [{'id': a.id, 'admin_id': a.admin_id, 'action': a.action, 'target_id': a.target_id, 'created_at': a.created_at.isoformat() + 'Z'} for a in db.scalars(query.order_by(AdminAction.id.desc())).all()]

@app.get('/api/admin/posts/{post_id}')
def admin_post_detail(post_id: int, admin: User = Depends(require_admin), db: Session = Depends(db_session)):
    available = privacy_table_available(db)
    row = db.execute(select(Post, User.display_name).join(User, Post.user_id == User.id).where(Post.id == post_id, privacy_filter(admin, available))).first()
    if not row: error(404, 'POST_NOT_FOUND')
    result = public_post(row[0], row[1], admin, db, available)
    result['is_deleted'] = row[0].is_deleted
    return result
