"""Read-only financial release audit. No financial records are created or modified."""
from time import perf_counter

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from finance.models import FinancialEvent, FinancialProfile, LedgerEntry
from journal.services import validate_full_journal


class Command(BaseCommand):
    help = 'Audit Noot journal integrity. Explicitly select --user-id or --all-users.'

    def add_arguments(self, parser):
        selection = parser.add_mutually_exclusive_group(required=True)
        selection.add_argument('--user-id', help='Internal user primary key (not an email address)')
        selection.add_argument('--all-users', action='store_true', help='Review all users with completed setup')
        parser.add_argument('--reports', action='store_true', help='Also build read-only Dashboard and Analytics reports')

    def handle(self, *args, **options):
        users = get_user_model().objects
        if options['user_id']:
            try:
                users = users.filter(pk=int(options['user_id']))
            except (TypeError, ValueError):
                raise CommandError('Provide a valid integer user ID.')
        else:
            users = users.filter(financialprofile__setup_complete=True)
        ids = list(users.order_by('pk').values_list('pk', flat=True))
        if not ids:
            raise CommandError('No matching configured accounts were found.')
        failures = []
        duration = []
        for user_id in ids:
            user = get_user_model().objects.get(pk=user_id)
            p = FinancialProfile.objects.filter(user=user, setup_complete=True).first()
            if p is None:
                failures.append((user_id, 'Financial profile missing or incomplete'))
                continue
            start = perf_counter()
            before = (
                FinancialEvent.objects.filter(user=user).count(),
                LedgerEntry.objects.filter(event__user=user).count(),
                FinancialProfile.objects.get(pk=user_id).revision,
            )
            try:
                validate_full_journal(user, p)
                if options['reports']:
                    from dashboard.services import dashboard_context
                    from analytics.services import analytics_context
                    dashboard = dashboard_context(p)['dashboard']
                    analytics = analytics_context(p)['analytics']
                    if dashboard['cash'] != analytics['cash']:
                        raise ValidationError('Dashboard and Analytics cash totals disagree.')
                after = (
                    FinancialEvent.objects.filter(user=user).count(),
                    LedgerEntry.objects.filter(event__user=user).count(),
                    FinancialProfile.objects.get(pk=user_id).revision,
                )
                if after != before:
                    raise ValidationError('Read-only audit changed the financial record count or revision.')
            except Exception as exc:
                # Do not print transaction descriptions, emails, monetary amounts or private user data.
                failures.append((user_id, type(exc).__name__))
            duration.append(round((perf_counter() - start) * 1000, 2))
        self.stdout.write(f'Accounts checked: {len(ids)}; reconciled: {len(ids)-len(failures)}; failures: {len(failures)}')
        if duration:
            self.stdout.write(f'Slowest account audit: {max(duration):.2f} ms')
        for pk, reason in failures:
            self.stderr.write(f'Account #{pk}: {reason}')
        if failures:
            raise CommandError('Financial release audit FAILED; inspect and reconcile before beta.')
        self.stdout.write(self.style.SUCCESS('FINANCIAL JOURNAL AUDIT: PASS'))
