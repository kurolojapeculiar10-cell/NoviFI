from rest_framework import serializers

from .models import Bill, Budget, Expense, Goal, Income, Profile


class ExpenseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Expense
        fields = ['id', 'amount', 'category', 'date', 'note', 'created_at']
        read_only_fields = ['id', 'created_at']


class IncomeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Income
        fields = ['id', 'amount', 'source', 'date', 'note', 'created_at']
        read_only_fields = ['id', 'created_at']


class BillSerializer(serializers.ModelSerializer):
    class Meta:
        model = Bill
        fields = ['id', 'name', 'amount', 'date', 'repeat', 'created_at']
        read_only_fields = ['id', 'created_at']


class GoalSerializer(serializers.ModelSerializer):
    percent = serializers.SerializerMethodField()

    class Meta:
        model = Goal
        fields = ['id', 'name', 'target', 'current', 'date', 'created_at', 'percent']
        read_only_fields = ['id', 'created_at']

    def get_percent(self, obj):
        if not obj.target:
            return 0
        return min(100, round(float(obj.current) / float(obj.target) * 100))


class BudgetSerializer(serializers.ModelSerializer):
    class Meta:
        model = Budget
        fields = ['id', 'category', 'monthly_limit', 'created_at']
        read_only_fields = ['id', 'created_at']


class ProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)

    class Meta:
        model = Profile
        fields = ['username', 'email', 'phone_number', 'email_verified', 'whatsapp_reminders_enabled']
