"""
WhatsApp bill reminders via Twilio's WhatsApp API.

Needs TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, and TWILIO_WHATSAPP_FROM
(a Twilio WhatsApp-enabled number, e.g. 'whatsapp:+14155238886' for the
sandbox number) set in the environment. Without them, send_whatsapp()
logs what it *would* have sent instead of failing the whole reminder run —
so this is safe to enable before you've set up Twilio.

Get sandbox credentials at https://console.twilio.com — the WhatsApp
sandbox is free and takes a few minutes to set up for testing.

Run reminders on a schedule with:
    python manage.py send_bill_reminders
via cron, e.g. daily at 8am:
    0 8 * * * cd /path/to/project && venv/bin/python manage.py send_bill_reminders
"""

import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


def is_configured():
    return bool(getattr(settings, 'TWILIO_ACCOUNT_SID', '') and getattr(settings, 'TWILIO_AUTH_TOKEN', ''))


def send_whatsapp(to_phone_number, message):
    """
    Send a WhatsApp message via Twilio. `to_phone_number` should be E.164
    format, e.g. '+2348012345678'. Returns True if sent (or logged, in
    unconfigured/dev mode), False on a real send failure.
    """
    if not is_configured():
        logger.info('[WhatsApp reminder — Twilio not configured, logging instead] To %s: %s',
                     to_phone_number, message)
        return True

    account_sid = settings.TWILIO_ACCOUNT_SID
    auth_token = settings.TWILIO_AUTH_TOKEN
    from_number = getattr(settings, 'TWILIO_WHATSAPP_FROM', 'whatsapp:+14155238886')

    url = f'https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json'
    try:
        resp = requests.post(
            url,
            data={
                'From': from_number,
                'To': f'whatsapp:{to_phone_number}',
                'Body': message,
            },
            auth=(account_sid, auth_token),
            timeout=15,
        )
        resp.raise_for_status()
        return True
    except requests.RequestException:
        logger.exception('Failed to send WhatsApp reminder to %s', to_phone_number)
        return False
