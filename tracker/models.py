from django.contrib.auth.models import User
from django.db import models

CATEGORY_CHOICES = [
    ('Food', 'Food'),
    ('Transport', 'Transport'),
    ('Data & Airtime', 'Data & Airtime'),
    ('Rent', 'Rent'),
    ('Utilities', 'Utilities'),
    ('Shopping', 'Shopping'),
    ('Health', 'Health'),
    ('Entertainment', 'Entertainment'),
    ('Family & Gifts', 'Family & Gifts'),
    ('Other', 'Other'),
]

REPEAT_CHOICES = [
    ('none', 'One-off'),
    ('weekly', 'Weekly'),
    ('monthly', 'Monthly'),
    ('yearly', 'Yearly'),
]

INCOME_SOURCE_CHOICES = [
    ('Salary', 'Salary'),
    ('Business', 'Business'),
    ('Freelance', 'Freelance'),
    ('Gift', 'Gift'),
    ('Investment', 'Investment'),
    ('Other', 'Other'),
]


class Profile(models.Model):
    """One-to-one extension of Django's User for app-specific settings."""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    phone_number = models.CharField(max_length=20, blank=True, default='',
                                     help_text='E.164 format, e.g. +2348012345678 — used for WhatsApp reminders')
    email_verified = models.BooleanField(default=False)
    whatsapp_reminders_enabled = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'Profile({self.user.username})'


class Expense(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='expenses')
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    category = models.CharField(max_length=32, choices=CATEGORY_CHOICES, default='Other')
    date = models.DateField()
    note = models.CharField(max_length=255, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', '-created_at']

    def __str__(self):
        return f'{self.category} - {self.amount} on {self.date}'


class Income(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='incomes')
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    source = models.CharField(max_length=32, choices=INCOME_SOURCE_CHOICES, default='Salary')
    date = models.DateField()
    note = models.CharField(max_length=255, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', '-created_at']

    def __str__(self):
        return f'{self.source} - {self.amount} on {self.date}'


class Bill(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='bills')
    name = models.CharField(max_length=120)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    date = models.DateField(help_text='Next due date')
    repeat = models.CharField(max_length=10, choices=REPEAT_CHOICES, default='monthly')
    reminder_sent_for = models.DateField(null=True, blank=True,
                                          help_text='Due date a reminder was last sent for (avoids duplicate sends)')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['date']

    def __str__(self):
        return f'{self.name} - {self.amount} due {self.date}'


class Goal(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='goals')
    name = models.CharField(max_length=120)
    target = models.DecimalField(max_digits=12, decimal_places=2)
    current = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    date = models.DateField(null=True, blank=True, help_text='Optional target date')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.name} ({self.current}/{self.target})'


class Budget(models.Model):
    """A monthly spending limit for one category."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='budgets')
    category = models.CharField(max_length=32, choices=CATEGORY_CHOICES)
    monthly_limit = models.DecimalField(max_digits=12, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['category']
        unique_together = ('user', 'category')

    def __str__(self):
        return f'{self.category} limit: {self.monthly_limit}'
