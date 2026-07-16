from django.contrib import admin

from .models import Bill, Budget, Expense, Goal, Income, Profile


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ('user', 'category', 'amount', 'date')
    list_filter = ('category', 'user')
    search_fields = ('note',)


@admin.register(Income)
class IncomeAdmin(admin.ModelAdmin):
    list_display = ('user', 'source', 'amount', 'date')
    list_filter = ('source', 'user')


@admin.register(Bill)
class BillAdmin(admin.ModelAdmin):
    list_display = ('user', 'name', 'amount', 'date', 'repeat')
    list_filter = ('repeat', 'user')


@admin.register(Goal)
class GoalAdmin(admin.ModelAdmin):
    list_display = ('user', 'name', 'current', 'target', 'date')
    list_filter = ('user',)


@admin.register(Budget)
class BudgetAdmin(admin.ModelAdmin):
    list_display = ('user', 'category', 'monthly_limit')
    list_filter = ('category', 'user')


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'phone_number', 'email_verified', 'whatsapp_reminders_enabled')
