"""
Management command: backup_db
─────────────────────────────
Creates a timestamped backup of the database.

• SQLite  → file copy to BACKUP_DIR
• PostgreSQL → pg_dump to BACKUP_DIR

Usage:
    python manage.py backup_db                  # default: keep last 10
    python manage.py backup_db --keep 5         # keep last 5 backups
    python manage.py backup_db --dir /tmp/bak   # custom directory
"""

import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = 'Create a timestamped database backup (SQLite copy or pg_dump).'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dir',
            type=str,
            default=None,
            help='Directory to store backups (default: <BASE_DIR>/backups/)',
        )
        parser.add_argument(
            '--keep',
            type=int,
            default=10,
            help='Number of recent backups to retain (default: 10).',
        )

    def handle(self, *args, **options):
        db_conf = settings.DATABASES['default']
        engine = db_conf['ENGINE']
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

        # Resolve backup directory
        backup_dir = Path(options['dir']) if options['dir'] else Path(settings.BASE_DIR) / 'backups'
        backup_dir.mkdir(parents=True, exist_ok=True)

        if 'sqlite3' in engine:
            self._backup_sqlite(db_conf, backup_dir, timestamp)
        elif 'postgresql' in engine or 'postgis' in engine:
            self._backup_postgres(db_conf, backup_dir, timestamp)
        else:
            raise CommandError(f'Unsupported database engine: {engine}')

        # Prune old backups
        self._prune(backup_dir, keep=options['keep'])
        self.stdout.write(self.style.SUCCESS('Backup complete.'))

    # ── SQLite ───────────────────────────────────────────────────────────
    def _backup_sqlite(self, db_conf, backup_dir, timestamp):
        src = Path(db_conf['NAME'])
        if not src.exists():
            raise CommandError(f'SQLite database not found: {src}')
        dst = backup_dir / f'db_backup_{timestamp}.sqlite3'
        shutil.copy2(str(src), str(dst))
        size_mb = dst.stat().st_size / (1024 * 1024)
        self.stdout.write(f'  SQLite backup → {dst}  ({size_mb:.2f} MB)')

    # ── PostgreSQL ───────────────────────────────────────────────────────
    def _backup_postgres(self, db_conf, backup_dir, timestamp):
        dst = backup_dir / f'db_backup_{timestamp}.sql.gz'
        env = {
            'PGPASSWORD': db_conf.get('PASSWORD', ''),
        }
        cmd = [
            'pg_dump',
            '-h', db_conf.get('HOST', 'localhost'),
            '-p', str(db_conf.get('PORT', '5432')),
            '-U', db_conf.get('USER', 'postgres'),
            '-Fc',  # custom compressed format
            '-f', str(dst),
            db_conf['NAME'],
        ]
        try:
            import os
            full_env = {**os.environ, **env}
            result = subprocess.run(
                cmd, env=full_env, capture_output=True, text=True, timeout=300,
            )
            if result.returncode != 0:
                raise CommandError(f'pg_dump failed: {result.stderr}')
        except FileNotFoundError:
            raise CommandError('pg_dump not found. Is PostgreSQL client installed?')
        size_mb = dst.stat().st_size / (1024 * 1024)
        self.stdout.write(f'  PostgreSQL backup → {dst}  ({size_mb:.2f} MB)')

    # ── Retention ────────────────────────────────────────────────────────
    def _prune(self, backup_dir, keep):
        """Keep only the most recent `keep` backup files."""
        backups = sorted(
            [f for f in backup_dir.iterdir() if f.name.startswith('db_backup_')],
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        for old in backups[keep:]:
            old.unlink()
            self.stdout.write(f'  Pruned old backup: {old.name}')
