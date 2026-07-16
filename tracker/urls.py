from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register('expenses', views.ExpenseViewSet, basename='expense')
router.register('incomes', views.IncomeViewSet, basename='income')
router.register('bills', views.BillViewSet, basename='bill')
router.register('goals', views.GoalViewSet, basename='goal')
router.register('budgets', views.BudgetViewSet, basename='budget')

urlpatterns = [
    # Auth
    path('auth/register/', views.RegisterView.as_view(), name='auth-register'),
    path('auth/login/', views.LoginView.as_view(), name='auth-login'),
    path('auth/logout/', views.LogoutView.as_view(), name='auth-logout'),
    path('auth/verify-email/', views.VerifyEmailView.as_view(), name='auth-verify-email'),
    path('auth/resend-verification/', views.ResendVerificationView.as_view(), name='auth-resend-verification'),
    path('auth/password-reset/request/', views.RequestPasswordResetView.as_view(), name='auth-password-reset-request'),
    path('auth/password-reset/confirm/', views.ConfirmPasswordResetView.as_view(), name='auth-password-reset-confirm'),

    # Profile
    path('profile/', views.ProfileView.as_view(), name='profile'),
    path('auth/change-password/', views.ChangePasswordView.as_view(), name='auth-change-password'),

    # Bills
    path('bills/<int:pk>/mark_paid/', views.MarkBillPaidView.as_view(), name='bill-mark-paid'),

    # Export
    path('expenses/export/', views.ExportExpensesCSVView.as_view(), name='expenses-export'),

    # Dashboard + coach
    path('dashboard/', views.DashboardView.as_view(), name='dashboard'),
    path('coach/', views.CoachView.as_view(), name='coach'),
] + router.urls
