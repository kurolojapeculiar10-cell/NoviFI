from django.core.management.base import BaseCommand
from django.utils import timezone

from tracker.models import Bill
from tracker.notifications import send_whatsapp
from tracker import coach


class Command(BaseCommand):
    help = 'Send WhatsApp reminders for bills due tomorrow, to users who have opted in.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--days-before', type=int, default=1,
            help='How many days before the due date to remind (default: 1).'
        )

    def handle(self, *args, **options):
        days_before = options['days_before']
        today = timezone.localdate()
        sent = 0
        skipped = 0

        for bill in Bill.objects.select_related('user__profile').all():
            days_until = coach.days_between(today, bill.date)
            if days_until != days_before:
                continue

            profile = getattr(bill.user, 'profile', None)
            if not profile or not profile.whatsapp_reminders_enabled or not profile.phone_number:
                skipped += 1
                continue

            if bill.reminder_sent_for == bill.date:
                continue  # already reminded for this due date

            message = (
                f"Naira Coach: {bill.name} ({coach.format_naira(bill.amount)}) "
                f"is due {'tomorrow' if days_before == 1 else f'in {days_before} days'}."
            )
            if send_whatsapp(profile.phone_number, message):
                bill.reminder_sent_for = bill.date
                bill.save(update_fields=['reminder_sent_for'])
                sent += 1

        self.stdout.write(self.style.SUCCESS(f'Reminders sent: {sent}. Skipped (not opted in): {skipped}.'))
