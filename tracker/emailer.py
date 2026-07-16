"""
Email verification + password reset.

Uses Django's own email framework. By default (see settings.py) this
project uses the console email backend, which just prints emails to the
terminal running `runserver` — perfectly fine for development, since you
can copy the link straight from the console. Set EMAIL_HOST / EMAIL_HOST_USER
/ EMAIL_HOST_PASSWORD (etc) as environment variables to send real emails
through SMTP in production.

Tokens are short-lived signed strings (via Django's signing framework) —
no extra database table needed, and they can't be forged without SECRET_KEY.
"""

from django.conf import settings
from django.core import signing
from django.core.mail import send_mail

SIGNING_SALT = 'naira-coach-email-tokens'
TOKEN_MAX_AGE = 60 * 60 * 24  # 24 hours


def make_token(user_id, purpose):
    return signing.dumps({'uid': user_id, 'purpose': purpose}, salt=SIGNING_SALT)


def read_token(token, purpose, max_age=TOKEN_MAX_AGE):
    """Returns the user id if valid, or None if expired/invalid/wrong purpose."""
    try:
        data = signing.loads(token, salt=SIGNING_SALT, max_age=max_age)
    except signing.BadSignature:
        return None
    if data.get('purpose') != purpose:
        return None
    return data.get('uid')


def send_verification_email(user, base_url):
    token = make_token(user.id, 'verify-email')
    link = f'{base_url}/api/auth/verify-email/?token={token}'
    send_mail(
        subject='Verify your NoviFI email',
        message=(
            f'Hi {user.username},\n\n'
            f'Confirm your email address by opening this link:\n{link}\n\n'
            f'This link expires in 24 hours.'
        ),
        from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'no-reply@nairacoach.local'),
        recipient_list=[user.email],
        fail_silently=False,
    )


def send_password_reset_email(user, base_url):
    token = make_token(user.id, 'password-reset')
    link = f'{base_url}/reset-password/?token={token}'
    send_mail(
        subject='Reset your NoviFI password',
        message=(
            f'Hi {user.username},\n\n'
            f'Reset your password by opening this link:\n{link}\n\n'
            f'If you did not request this, you can ignore this email. '
            f'This link expires in 24 hours.'
        ),
        from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'no-reply@nairacoach.local'),
        recipient_list=[user.email],
        fail_silently=False,
    )
