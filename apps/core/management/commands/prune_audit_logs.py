"""
Management command to prune old audit log entries.
Keeps the audit log table from growing unbounded.

Usage:
    python manage.py prune_audit_logs               # Delete logs older than 2 years (default)
    python manage.py prune_audit_logs --days 365     # Delete logs older than 1 year
    python manage.py prune_audit_logs --dry-run      # Preview without deleting
"""
from __future__ import annotations

from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.core.models import AuditLog


class Command(BaseCommand):
    help = 'Delete audit log entries older than the specified number of days.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--days',
            type=int,
            default=730,
            help='Delete entries older than this many days (default: 730 = 2 years)',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Preview the number of records that would be deleted without actually deleting.',
        )

    def handle(self, *args, **options):
        days = options['days']
        dry_run = options['dry_run']
        cutoff = timezone.now() - timedelta(days=days)

        queryset = AuditLog.objects.filter(timestamp__lt=cutoff)
        count = queryset.count()

        if dry_run:
            self.stdout.write(
                self.style.WARNING(
                    f'[DRY RUN] Would delete {count} audit log entries older than {cutoff.date()}.'
                )
            )
        else:
            deleted, _ = queryset.delete()
            self.stdout.write(
                self.style.SUCCESS(
                    f'Deleted {deleted} audit log entries older than {cutoff.date()}.'
                )
            )
