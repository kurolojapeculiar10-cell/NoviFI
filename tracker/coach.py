"""
The financial coach.

generate_insight(user) is the main entry point and always works — it's
pure Python/DB logic, no external calls, no API key required. It now also
factors in budgets (has a limit been breached or is it about to be?) and
income (what fraction of this month's income has been spent?).

get_coach_insight(user) is what views.py actually calls: if ANTHROPIC_API_KEY
is set, it asks a real model to write the copy (same underlying numbers,
better/more varied phrasing); otherwise it transparently falls back to
generate_insight(). Either path returns the same {headline, sub, stats} shape.
"""

import json
import logging
from collections import defaultdict
from datetime import timedelta

import requests
from django.conf import settings
from django.utils import timezone

logger = logging.getLogger(__name__)


def format_naira(amount):
    return '₦' + format(round(float(amount or 0)), ',')


def days_between(a, b):
    return (b - a).days


def get_expenses_in_range(user, start_days_ago, end_days_ago):
    today = timezone.localdate()
    start = today - timedelta(days=start_days_ago)
    end = today - timedelta(days=end_days_ago)
    return user.expenses.filter(date__gte=start, date__lte=end)


def group_by_category(queryset):
    totals = defaultdict(float)
    for exp in queryset:
        totals[exp.category] += float(exp.amount)
    return totals


def no_spend_streak(user):
    """Consecutive days up to and including today with zero expenses logged."""
    today = timezone.localdate()
    streak = 0
    d = today
    while True:
        if user.expenses.filter(date=d).exists():
            break
        streak += 1
        d = d - timedelta(days=1)
        if streak > 365:  # safety valve
            break
    return streak


def check_budgets(user):
    """
    Returns a list of {category, limit, spent, projected, status} for every
    budget the user has set, where status is 'over', 'at_risk', or 'ok'.
    'at_risk' means the monthly-pace projection would exceed the limit even
    though actual spend hasn't yet.
    """
    today = timezone.localdate()
    days_elapsed = today.day
    from calendar import monthrange
    days_in_month = monthrange(today.year, today.month)[1]

    month_qs = user.expenses.filter(date__year=today.year, date__month=today.month)
    spent_by_cat = defaultdict(float)
    for e in month_qs:
        spent_by_cat[e.category] += float(e.amount)

    results = []
    for budget in user.budgets.all():
        spent = spent_by_cat.get(budget.category, 0)
        projected = round((spent / days_elapsed) * days_in_month) if days_elapsed else spent
        limit = float(budget.monthly_limit)
        if spent > limit:
            status = 'over'
        elif projected > limit:
            status = 'at_risk'
        else:
            status = 'ok'
        results.append({
            'category': budget.category,
            'limit': limit,
            'spent': spent,
            'projected': projected,
            'status': status,
        })
    return results


def generate_insight(user):
    today = timezone.localdate()
    this_week = list(get_expenses_in_range(user, 6, 0))
    last_week = list(get_expenses_in_range(user, 13, 7))

    if not user.expenses.exists():
        return {
            'headline': "Log a few expenses and I'll start reading your pace.",
            'sub': "Your coach needs at least one entry this week to make a call.",
            'stats': [],
        }

    # Highest priority: a budget that's already blown, or on track to be.
    budget_status = check_budgets(user)
    breached = [b for b in budget_status if b['status'] == 'over']
    at_risk = [b for b in budget_status if b['status'] == 'at_risk']

    if breached:
        b = max(breached, key=lambda x: x['spent'] - x['limit'])
        over_by = b['spent'] - b['limit']
        headline = f"You've gone over budget on {b['category']} — {format_naira(over_by)} past your {format_naira(b['limit'])} limit."
        sub = f"You've spent {format_naira(b['spent'])} on {b['category']} this month. Worth pausing that category for a bit."
        stats = [
            {'label': 'Spent', 'value': format_naira(b['spent']), 'tone': 'warn'},
            {'label': 'Budget', 'value': format_naira(b['limit']), 'tone': ''},
            {'label': 'Category', 'value': b['category'], 'tone': ''},
        ]
        return {'headline': headline, 'sub': sub, 'stats': stats}

    if not this_week:
        return {
            'headline': "No spending logged this week — nice, or just not tracked yet?",
            'sub': "Add anything you've spent so I can keep your projections honest.",
            'stats': [],
        }

    week_total = sum(float(e.amount) for e in this_week)
    last_week_total = sum(float(e.amount) for e in last_week)

    by_cat = defaultdict(float)
    for e in this_week:
        by_cat[e.category] += float(e.amount)
    top_cat_name, top_cat_amount = max(by_cat.items(), key=lambda kv: kv[1])

    month_projection_total = round(week_total * (30 / 7))
    top_cat_month_projection = round(top_cat_amount * (30 / 7))

    urgent_bill = None
    for bill in user.bills.all().order_by('date'):
        d = days_between(today, bill.date)
        if 0 <= d <= 3:
            urgent_bill = (bill, d)
            break

    active_goal = None
    goals = [g for g in user.goals.all() if g.current < g.target]
    if goals:
        active_goal = max(goals, key=lambda g: (float(g.current) / float(g.target)) if g.target else 0)

    if at_risk:
        b = at_risk[0]
        headline = f"At this pace, {b['category']} will hit {format_naira(b['projected'])} this month — over your {format_naira(b['limit'])} budget."
        sub = f"You've spent {format_naira(b['spent'])} so far. Slowing down now keeps you under."
    elif last_week_total > 0 and week_total > last_week_total * 1.35:
        pct = round(((week_total - last_week_total) / last_week_total) * 100)
        headline = f"You've spent {pct}% more this week than last — mostly on {top_cat_name}."
        sub = (f"That's {format_naira(week_total)} vs {format_naira(last_week_total)} last week. "
               f"At this pace, expect around {format_naira(month_projection_total)} this month.")
    elif urgent_bill:
        bill, d = urgent_bill
        when = 'today' if d == 0 else f"in {d} day{'s' if d != 1 else ''}"
        headline = f"{bill.name} ({format_naira(bill.amount)}) is due {when}."
        sub = (f"Meanwhile you're pacing {format_naira(top_cat_amount)} on {top_cat_name} this week — "
               f"about {format_naira(top_cat_month_projection)} a month if that continues.")
    else:
        headline = (f"You spent {format_naira(top_cat_amount)} on {top_cat_name} this week. "
                    f"At this rate you'll spend {format_naira(top_cat_month_projection)} this month.")
        if active_goal:
            pct = round(float(active_goal.current) / float(active_goal.target) * 100)
            sub = (f'Your "{active_goal.name}" goal is {pct}% funded — redirecting even a small cut '
                   f'from {top_cat_name} would move it faster.')
        elif last_week_total > 0 and week_total < last_week_total:
            pct = round(((last_week_total - week_total) / last_week_total) * 100)
            sub = f"That's actually {pct}% down from last week ({format_naira(last_week_total)}) — keep it up."
        else:
            sub = f"Total spend this week: {format_naira(week_total)}, across {len(this_week)} entr{'y' if len(this_week) == 1 else 'ies'}."

    stats = [
        {'label': 'This week', 'value': format_naira(week_total), 'tone': ''},
        {'label': 'Monthly pace', 'value': format_naira(month_projection_total),
         'tone': 'warn' if month_projection_total > last_week_total * 4.3 else ''},
        {'label': 'Top category', 'value': top_cat_name, 'tone': ''},
    ]

    # Income awareness, if any income has been logged this month.
    month_income = sum(
        float(i.amount) for i in user.incomes.filter(date__year=today.year, date__month=today.month)
    )
    if month_income > 0:
        month_expense = sum(
            float(e.amount) for e in user.expenses.filter(date__year=today.year, date__month=today.month)
        )
        pct_of_income = round((month_expense / month_income) * 100)
        stats.append({'label': "% of income spent", 'value': f'{pct_of_income}%',
                      'tone': 'warn' if pct_of_income > 90 else ''})

    return {'headline': headline, 'sub': sub, 'stats': stats}


# ---------------------------------------------------------------------------
# Optional real-LLM upgrade
# ---------------------------------------------------------------------------

def _build_llm_context(user):
    """Gather the same numbers generate_insight() uses, as plain data for a model."""
    today = timezone.localdate()
    this_week = list(get_expenses_in_range(user, 6, 0))
    last_week = list(get_expenses_in_range(user, 13, 7))

    week_total = sum(float(e.amount) for e in this_week)
    last_week_total = sum(float(e.amount) for e in last_week)
    by_cat = group_by_category(this_week)

    upcoming_bills = [
        {'name': b.name, 'amount': float(b.amount), 'due_in_days': days_between(today, b.date)}
        for b in user.bills.all() if 0 <= days_between(today, b.date) <= 7
    ]
    goals = [
        {'name': g.name, 'current': float(g.current), 'target': float(g.target)}
        for g in user.goals.all()
    ]
    budgets = check_budgets(user)

    return {
        'week_total': week_total,
        'last_week_total': last_week_total,
        'spend_by_category_this_week': by_cat,
        'upcoming_bills': upcoming_bills,
        'goals': goals,
        'budgets': budgets,
        'streak_no_spend_days': no_spend_streak(user),
    }


def generate_insight_llm(user):
    """
    Calls the Anthropic API to write the coach's message from the same
    underlying numbers generate_insight() uses. Requires ANTHROPIC_API_KEY.
    Falls back to the rule-based version on any error, so a bad/missing key
    or a network hiccup never breaks the dashboard.
    """
    api_key = getattr(settings, 'ANTHROPIC_API_KEY', '')
    if not api_key:
        return generate_insight(user)

    context = _build_llm_context(user)
    prompt = (
        "You are a blunt, encouraging personal finance coach for a Nigerian budgeting app. "
        "Given this JSON of the user's recent spending, bills, goals, and budgets, "
        "write a short coaching message.\n\n"
        f"{json.dumps(context, default=str)}\n\n"
        "Reply with ONLY valid JSON, no markdown fences, in exactly this shape:\n"
        '{"headline": "...", "sub": "...", '
        '"stats": [{"label": "...", "value": "...", "tone": ""}]}\n'
        "headline: one sentence, specific, uses actual Naira amounts (₦ symbol). "
        "sub: one supporting sentence. stats: 2-3 short label/value pairs. "
        "tone is '' normally or 'warn' for something concerning."
    )

    try:
        resp = requests.post(
            'https://api.anthropic.com/v1/messages',
            headers={
                'x-api-key': api_key,
                'anthropic-version': '2023-06-01',
                'content-type': 'application/json',
            },
            json={
                'model': getattr(settings, 'ANTHROPIC_MODEL', 'claude-sonnet-4-6'),
                'max_tokens': 400,
                'messages': [{'role': 'user', 'content': prompt}],
            },
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
        text = ''.join(block.get('text', '') for block in data.get('content', []) if block.get('type') == 'text')
        text = text.strip().removeprefix('```json').removeprefix('```').removesuffix('```').strip()
        parsed = json.loads(text)
        if 'headline' in parsed and 'sub' in parsed:
            parsed.setdefault('stats', [])
            return parsed
    except Exception:
        logger.exception('LLM coach call failed, falling back to rule-based insight')

    return generate_insight(user)


def get_coach_insight(user):
    """The function views.py calls. Uses the LLM if configured, else rules."""
    if getattr(settings, 'ANTHROPIC_API_KEY', ''):
        return generate_insight_llm(user)
    return generate_insight(user)
