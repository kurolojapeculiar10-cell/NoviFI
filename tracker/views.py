import calendar
import csv
from collections import defaultdict
from datetime import timedelta

from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import permissions, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.response import Response
from rest_framework.views import APIView

from . import coach, emailer
from .models import Bill, Budget, Expense, Goal, Income
from .serializers import (
    BillSerializer, BudgetSerializer, ExpenseSerializer,
    GoalSerializer, IncomeSerializer, ProfileSerializer,
)


def _base_url(request):
    return f'{request.scheme}://{request.get_host()}'


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

class RegisterView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        username = (request.data.get('username') or '').strip()
        password = request.data.get('password') or ''
        email = (request.data.get('email') or '').strip()

        if not username or not password:
            return Response({'error': 'Username and password are required.'}, status=400)
        if len(password) < 6:
            return Response({'error': 'Password must be at least 6 characters.'}, status=400)
        if User.objects.filter(username__iexact=username).exists():
            return Response({'error': 'That username is already taken.'}, status=400)

        user = User.objects.create_user(username=username, password=password, email=email)
        token = Token.objects.create(user=user)

        if email:
            emailer.send_verification_email(user, _base_url(request))

        return Response({'token': token.key, 'username': user.username}, status=201)


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        username = request.data.get('username') or ''
        password = request.data.get('password') or ''
        user = authenticate(username=username, password=password)
        if not user:
            return Response({'error': 'Invalid username or password.'}, status=400)
        token, _ = Token.objects.get_or_create(user=user)
        return Response({'token': token.key, 'username': user.username})


class LogoutView(APIView):
    def post(self, request):
        Token.objects.filter(user=request.user).delete()
        return Response({'ok': True})


class VerifyEmailView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        token = request.query_params.get('token', '')
        user_id = emailer.read_token(token, 'verify-email')
        if not user_id:
            return Response({'error': 'That verification link is invalid or has expired.'}, status=400)
        try:
            user = User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return Response({'error': 'User not found.'}, status=404)
        user.profile.email_verified = True
        user.profile.save(update_fields=['email_verified'])
        return Response({'ok': True, 'message': 'Email verified.'})


class ResendVerificationView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        user = request.user
        if not user.email:
            return Response({'error': 'No email on file for this account.'}, status=400)
        if user.profile.email_verified:
            return Response({'ok': True, 'message': 'Already verified.'})
        emailer.send_verification_email(user, _base_url(request))
        return Response({'ok': True, 'message': 'Verification email sent.'})


class RequestPasswordResetView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = (request.data.get('email') or '').strip()
        # Always return success, whether or not the email exists — avoids leaking who has an account.
        user = User.objects.filter(email__iexact=email).first() if email else None
        if user:
            emailer.send_password_reset_email(user, _base_url(request))
        return Response({'ok': True, 'message': 'If that email is registered, a reset link has been sent.'})


class ConfirmPasswordResetView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        token = request.data.get('token', '')
        new_password = request.data.get('password', '')
        user_id = emailer.read_token(token, 'password-reset')
        if not user_id:
            return Response({'error': 'That reset link is invalid or has expired.'}, status=400)
        if len(new_password) < 6:
            return Response({'error': 'Password must be at least 6 characters.'}, status=400)
        try:
            user = User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return Response({'error': 'User not found.'}, status=404)
        user.set_password(new_password)
        user.save()
        Token.objects.filter(user=user).delete()  # force re-login everywhere
        return Response({'ok': True, 'message': 'Password updated. Please log in again.'})


class ChangePasswordView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        old_password = request.data.get('old_password', '')
        new_password = request.data.get('new_password', '')
        if not request.user.check_password(old_password):
            return Response({'error': 'Current password is incorrect.'}, status=400)
        if len(new_password) < 6:
            return Response({'error': 'New password must be at least 6 characters.'}, status=400)
        request.user.set_password(new_password)
        request.user.save()
        # Issue a fresh token so the current session keeps working; other sessions are logged out.
        Token.objects.filter(user=request.user).delete()
        token = Token.objects.create(user=request.user)
        return Response({'ok': True, 'token': token.key})


class ProfileView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(ProfileSerializer(request.user.profile).data)

    def patch(self, request):
        profile = request.user.profile
        if 'phone_number' in request.data:
            profile.phone_number = request.data['phone_number']
        if 'whatsapp_reminders_enabled' in request.data:
            profile.whatsapp_reminders_enabled = bool(request.data['whatsapp_reminders_enabled'])
        profile.save()
        return Response(ProfileSerializer(profile).data)


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------

class ExpenseViewSet(viewsets.ModelViewSet):
    serializer_class = ExpenseSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = self.request.user.expenses.all()
        category = self.request.query_params.get('category')
        days = self.request.query_params.get('days')
        search = self.request.query_params.get('search')
        if category and category != 'all':
            qs = qs.filter(category=category)
        if search:
            qs = qs.filter(note__icontains=search)
        if days and days != 'all':
            try:
                cutoff = timezone.localdate() - timedelta(days=int(days))
                qs = qs.filter(date__gte=cutoff)
            except ValueError:
                pass
        return qs

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class IncomeViewSet(viewsets.ModelViewSet):
    serializer_class = IncomeSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = self.request.user.incomes.all()
        days = self.request.query_params.get('days')
        if days and days != 'all':
            try:
                cutoff = timezone.localdate() - timedelta(days=int(days))
                qs = qs.filter(date__gte=cutoff)
            except ValueError:
                pass
        return qs

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class BillViewSet(viewsets.ModelViewSet):
    serializer_class = BillSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return self.request.user.bills.all()

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class GoalViewSet(viewsets.ModelViewSet):
    serializer_class = GoalSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return self.request.user.goals.all()

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class BudgetViewSet(viewsets.ModelViewSet):
    serializer_class = BudgetSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return self.request.user.budgets.all()

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


# ---------------------------------------------------------------------------
# Bill "mark paid"
# ---------------------------------------------------------------------------

class MarkBillPaidView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        try:
            bill = request.user.bills.get(pk=pk)
        except Bill.DoesNotExist:
            return Response({'error': 'Bill not found.'}, status=404)

        if bill.repeat == 'none':
            bill.delete()
            return Response({'deleted': True})

        d = bill.date
        if bill.repeat == 'weekly':
            d = d + timedelta(days=7)
        elif bill.repeat == 'monthly':
            month = d.month + 1
            year = d.year + (month - 1) // 12
            month = ((month - 1) % 12) + 1
            day = min(d.day, calendar.monthrange(year, month)[1])
            d = d.replace(year=year, month=month, day=day)
        elif bill.repeat == 'yearly':
            try:
                d = d.replace(year=d.year + 1)
            except ValueError:
                d = d.replace(year=d.year + 1, day=28)

        bill.date = d
        bill.reminder_sent_for = None
        bill.save()
        return Response(BillSerializer(bill).data)


# ---------------------------------------------------------------------------
# CSV export
# ---------------------------------------------------------------------------

class ExportExpensesCSVView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="naira-coach-expenses.csv"'
        writer = csv.writer(response)
        writer.writerow(['Date', 'Category', 'Amount', 'Note'])
        for e in request.user.expenses.all().order_by('-date'):
            writer.writerow([e.date, e.category, e.amount, e.note])
        return response


# ---------------------------------------------------------------------------
# Dashboard aggregation + coach
# ---------------------------------------------------------------------------

class DashboardView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        today = timezone.localdate()

        month_expense_qs = user.expenses.filter(date__year=today.year, date__month=today.month)
        month_total = sum(float(e.amount) for e in month_expense_qs)
        month_income_qs = user.incomes.filter(date__year=today.year, date__month=today.month)
        month_income_total = sum(float(i.amount) for i in month_income_qs)

        days_elapsed = today.day
        days_in_month = calendar.monthrange(today.year, today.month)[1]
        projection = round((month_total / days_elapsed) * days_in_month) if days_elapsed else 0

        upcoming_bills = [
            b for b in user.bills.all()
            if 0 <= coach.days_between(today, b.date) <= 7
        ]
        upcoming_total = sum(float(b.amount) for b in upcoming_bills)

        trend = []
        for i in range(13, -1, -1):
            d = today - timedelta(days=i)
            total = sum(float(e.amount) for e in user.expenses.filter(date=d))
            trend.append({'date': d.isoformat(), 'total': total})

        by_cat = defaultdict(float)
        for e in month_expense_qs:
            by_cat[e.category] += float(e.amount)
        category_breakdown = [
            {'category': c, 'total': t}
            for c, t in sorted(by_cat.items(), key=lambda kv: -kv[1])
        ]

        goals = GoalSerializer(user.goals.all(), many=True).data
        budgets = coach.check_budgets(user)
        streak = coach.no_spend_streak(user)

        net_cashflow = month_income_total - month_total
        savings_rate = round((net_cashflow / month_income_total) * 100) if month_income_total > 0 else None

        return Response({
            'month_total': month_total,
            'month_entries': month_expense_qs.count(),
            'month_income_total': month_income_total,
            'net_cashflow': net_cashflow,
            'savings_rate': savings_rate,
            'projection': projection,
            'days_elapsed': days_elapsed,
            'days_in_month': days_in_month,
            'upcoming_bills_total': upcoming_total,
            'upcoming_bills_count': len(upcoming_bills),
            'trend': trend,
            'category_breakdown': category_breakdown,
            'goals': goals,
            'budgets': budgets,
            'no_spend_streak': streak,
        })


class CoachView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(coach.get_coach_insight(request.user))
