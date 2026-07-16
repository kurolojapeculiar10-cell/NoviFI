# Naira Coach — Django + DRF

A budgeting app that talks like a coach: *"You spent ₦18,000 on food this
week. At this rate you'll spend ₦72,000 this month."* Django REST Framework
backend, plain-JS frontend, per-user accounts.

## Quick start

```bash
cd naira-coach-django
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Open **http://127.0.0.1:8000/signup/**, create an account, and you're in.

Optional superuser for `/admin/`:
```bash
python manage.py createsuperuser
```

## Everything that's in here

**Core**
- Expense tracking, bill reminders, savings goals, spending predictions, dashboard charts
- Rule-based coach that reads your weekly pace and calls out what matters most

**Accounts & security**
- Signup/login with token auth
- **Email verification** — sent on signup (needs `email` filled in); a banner nudges unverified users, with a resend button
- **Password reset** — "forgot password" on the login page emails a link to `/reset-password/`
- **Change password** while logged in, from Settings

**Money features**
- **Income tracking** — log income by source; dashboard shows net cashflow and savings rate
- **Budgets** — set a monthly limit per category; the coach warns you when you're *about* to blow past it, not just after
- **CSV export** — download your full expense history from the Expenses tab
- **Search** — filter expenses by note text, category, and date range
- **Undo** — deleting an expense shows a 5-second Undo in the toast
- **No-spend streaks** — shown on the dashboard once you hit 2+ consecutive days

**Personalization**
- **Light / dark / auto theme mode** — Settings → Appearance; "Auto" follows the OS setting and updates live if it changes
- **6 accent color presets** (Gold, Teal, Blue, Purple, Coral, Pink) that recolor buttons, links, and highlights throughout the app
- Preference is saved per-browser (`localStorage`) and applied instantly on load, before the page paints — no flash of the wrong theme

**Integrations (scaffolded — need your own API keys to go live)**
- **Real LLM coaching** — set `ANTHROPIC_API_KEY` and the coach's messages are written by a model instead of the rule engine (same underlying numbers either way)
- **WhatsApp bill reminders** — set Twilio credentials + run `python manage.py send_bill_reminders` on a schedule

**PWA**
- Installable (manifest + service worker); the app shell (HTML/CSS/JS) works offline. Live data still needs a connection — there's no offline write queue yet.

## Configuring the integrations

None of these are required to run the app — every one degrades gracefully
if unset (rules-based coach, reminders just get logged instead of sent).

**Easiest way — a `.env` file:**
```bash
cp .env.example .env
```
Then open `.env` in any text editor and fill in whichever keys you have.
`settings.py` loads it automatically (via `python-dotenv`, already in
`requirements.txt`) — no need to `export` anything or restart your shell.
`.env` is already in `.gitignore` so it won't get committed by accident.

Alternatively, set real environment variables instead of using a file:
```bash
export ANTHROPIC_API_KEY="sk-ant-..."
```

`.env.example` lists every key the app looks for, with a comment on where
to get each one:

| Key | Unlocks | Get it at |
|---|---|---|
| `ANTHROPIC_API_KEY` | Real AI coaching instead of the rule engine | console.anthropic.com |
| `TWILIO_ACCOUNT_SID` / `TWILIO_AUTH_TOKEN` | WhatsApp bill reminders actually send | console.twilio.com (free sandbox) |
| `EMAIL_HOST` / `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD` | Verification/reset emails actually get delivered | any SMTP provider (Gmail, SendGrid, etc.) |

Then to actually send WhatsApp reminders on a schedule, add a cron job:
```
0 8 * * * cd /path/to/naira-coach-django && venv/bin/python manage.py send_bill_reminders
```

## Customizing the look (for developers)

The color system lives entirely in CSS custom properties in
`static/css/style.css`:

- **Theme mode** (`[data-theme="dark"]` / `[data-theme="light"]`) defines
  `--bg`, `--surface`, `--surface-2`, `--border`, `--text`, `--muted`, and
  semantic colors `--teal` (positive), `--red` (negative), `--amber` (caution)
  — these stay fixed regardless of accent choice, so status colors always
  mean the same thing.
- **Accent** (`--accent`, `--accent-contrast`) is set inline on `<html>` by
  `static/js/theme-init.js` based on the person's saved preset, with
  `--accent-hover`, `--accent-dim`, and `--accent-soft` derived from it via
  `color-mix()`.

To add a new accent preset, add an entry to the `PRESETS` object in
`static/js/theme-init.js` (used for both the instant-apply-on-load logic and
the swatch picker in Settings):
```js
sunset: { name: 'Sunset', accent: '#FF8C42', contrast: '#2B1400' },
```
`contrast` should be a color readable when placed as text on top of a solid
`accent` background (dark text for light/bright accents, light text for
dark/saturated ones).

## Project structure

```
naira-coach-django/
├── manage.py
├── requirements.txt
├── .env.example
├── nairacoach/                  Django project (settings, urls, wsgi/asgi)
├── tracker/
│   ├── models.py                Expense, Income, Bill, Goal, Budget, Profile
│   ├── serializers.py           DRF serializers
│   ├── views.py                 All API views
│   ├── coach.py                 Rule-based coach + optional LLM upgrade
│   ├── notifications.py         WhatsApp via Twilio (needs Twilio creds)
│   ├── emailer.py                Verification + password reset emails
│   ├── signals.py               Auto-creates a Profile per new user
│   ├── urls.py                  /api/... routes
│   ├── admin.py
│   └── management/commands/send_bill_reminders.py
├── templates/
│   ├── index.html               Main app (requires login)
│   ├── login.html, signup.html, reset-password.html
├── static/
│   ├── css/style.css             Design tokens + theme system
│   ├── js/app.js                 Frontend logic — fetches from the API
│   ├── js/theme-init.js          Applies saved theme before first paint
│   ├── manifest.json, sw.js      PWA
```

## API reference

All endpoints under `/api/` need `Authorization: Token <token>` unless noted.

**Auth** (no token needed)
- `POST /api/auth/register/` `{username, password, email?}` → `{token, username}`
- `POST /api/auth/login/` `{username, password}` → `{token, username}`
- `POST /api/auth/logout/`
- `GET /api/auth/verify-email/?token=...`
- `POST /api/auth/resend-verification/`
- `POST /api/auth/password-reset/request/` `{email}`
- `POST /api/auth/password-reset/confirm/` `{token, password}`
- `POST /api/auth/change-password/` `{old_password, new_password}`

**Money**
- `/api/expenses/` — `GET` (params: `category`, `days`, `search`), `POST`, `DELETE /<id>/`
- `/api/expenses/export/` — CSV download
- `/api/incomes/` — `GET`, `POST`, `DELETE /<id>/`
- `/api/bills/` — `GET`, `POST`, `DELETE /<id>/`, `POST /<id>/mark_paid/`
- `/api/goals/` — `GET`, `POST`, `PATCH /<id>/` (used for "add funds"), `DELETE /<id>/`
- `/api/budgets/` — `GET`, `POST`, `DELETE /<id>/`

**Dashboard & coach**
- `GET /api/dashboard/` — month totals, projection, net cashflow, savings rate, 14-day trend, category breakdown, budgets status, no-spend streak, goals
- `GET /api/coach/` — `{headline, sub, stats}` — LLM-backed if `ANTHROPIC_API_KEY` is set, rule-based otherwise
- `GET /api/profile/`, `PATCH /api/profile/` `{phone_number, whatsapp_reminders_enabled}`

## Before deploying anywhere public

- Set a real `SECRET_KEY` env var (not the dev placeholder in `settings.py`)
- Set `DEBUG = False`
- Set `ALLOWED_HOSTS` to your actual domain
- Switch `DATABASES` to Postgres
- Serve static files via `whitenoise` or a CDN
- Put it behind HTTPS
- Set up real SMTP (see above) — the console email backend only works for local dev
