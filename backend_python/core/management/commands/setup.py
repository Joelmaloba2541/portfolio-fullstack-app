import os
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.db import connection
from django.db.migrations.exceptions import InconsistentMigrationHistory
from django.db.utils import ProgrammingError
from django.utils import timezone
from core.models import Post

User = get_user_model()


class Command(BaseCommand):
    help = 'Setup database with migrations and create default admin user'

    def _table_exists(self, table_name):
        tables = {t.lower() for t in connection.introspection.table_names()}
        return table_name.lower() in tables

    def _repair_migration_history(self, msg=''):
        """Repair known inconsistent migration history states.

        This is mainly for Render/Postgres databases where migrations were applied
        out of order (common with a custom user model: admin.0001 before core.0001).
        We fix the django_migrations records directly because migrate() itself
        refuses to run while history is inconsistent.
        """
        if not self._table_exists('django_migrations'):
            return False

        tables = {t.lower() for t in connection.introspection.table_names()}
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, app, name, applied FROM django_migrations ORDER BY id"
            )
            rows = cursor.fetchall()

        applied = {(app, name) for _, app, name, _ in rows}
        id_by_key = {(app, name): row_id for row_id, app, name, _ in rows}
        admin_rows = [(app, name) for _, app, name, _ in rows if app == 'admin']
        core1_id = id_by_key.get(('core', '0001_initial'))
        admin1_id = id_by_key.get(('admin', '0001_initial'))
        core1_applied = ('core', '0001_initial') in applied
        admin1_applied = ('admin', '0001_initial') in applied

        is_admin_core_order_issue = (
            ('admin.0001_initial' in msg and 'core.0001_initial' in msg)
            or (admin1_applied and core1_applied and admin1_id is not None and core1_id is not None and admin1_id < core1_id)
            or (admin1_applied and not core1_applied)
            or (admin1_applied and 'core_user' in tables and core1_id is None)
        )
        if not is_admin_core_order_issue:
            return False

        self.stdout.write(self.style.WARNING(
            "Detected admin/core migration history mismatch "
            f"(core_user={'core_user' in tables}, django_admin_log={'django_admin_log' in tables}, "
            f"core.0001_applied={core1_applied}, admin.0001_applied={admin1_applied})."
        ))

        now = timezone.now()
        with connection.cursor() as cursor:
            # If core tables exist but core.0001 record is missing, mark it as applied.
            if 'core_user' in tables and not core1_applied:
                self.stdout.write(self.style.WARNING('Marking core.0001_initial as applied (core_user table exists).'))
                cursor.execute(
                    "INSERT INTO django_migrations (app, name, applied) VALUES (%s, %s, %s)",
                    ['core', '0001_initial', now],
                )
                core1_applied = True

            # If admin was applied but core is not (and core tables don't exist),
            # remove admin rows so Django can migrate in correct order.
            if admin_rows and not core1_applied and 'core_user' not in tables:
                self.stdout.write(self.style.WARNING(
                    'Core not applied and core_user missing; removing admin migration records to let migrate run in order.'
                ))
                cursor.execute("DELETE FROM django_migrations WHERE app = %s", ['admin'])
                return True

            # Reorder admin migration records so they come after core.0001.
            if admin_rows and (core1_applied or 'core_user' in tables):
                self.stdout.write(self.style.WARNING('Reordering admin migration records after core.0001_initial...'))
                cursor.execute("DELETE FROM django_migrations WHERE app = %s", ['admin'])
                for app, name in admin_rows:
                    cursor.execute(
                        "INSERT INTO django_migrations (app, name, applied) VALUES (%s, %s, %s)",
                        [app, name, now],
                    )

            # If admin tables exist but admin migrations aren't recorded, mark them
            # as applied so migrate does not try to recreate existing tables.
            if 'django_admin_log' in tables and not admin1_applied:
                self.stdout.write(self.style.WARNING(
                    'Marking admin.0001_initial as applied (django_admin_log table exists).'
                ))
                cursor.execute(
                    "INSERT INTO django_migrations (app, name, applied) VALUES (%s, %s, %s)",
                    ['admin', '0001_initial', now],
                )
                admin1_applied = True

            # If core.0001 was marked applied but core tables are missing, unmark it
            # so migrate can create tables normally.
            if not self._table_exists('core_user') and core1_applied:
                cursor.execute(
                    "SELECT 1 FROM django_migrations WHERE app=%s AND name=%s",
                    ['core', '0001_initial'],
                )
                if cursor.fetchone():
                    self.stdout.write(self.style.WARNING(
                        'core_user table missing but core.0001_initial is recorded; removing core.0001_initial record.'
                    ))
                    cursor.execute(
                        "DELETE FROM django_migrations WHERE app = %s AND name = %s",
                        ['core', '0001_initial'],
                    )

        return True

    def _proactive_repair(self):
        """Repair known bad history before migrate() performs its consistency check."""
        try:
            repaired = self._repair_migration_history(msg='admin.0001_initial core.0001_initial')
            if repaired:
                connection.close()
                connection.ensure_connection()
                self.stdout.write(self.style.WARNING('Applied proactive migration-history repair.'))
        except Exception as e:
            # Don't block fresh deploys where tables don't exist yet.
            self.stdout.write(self.style.WARNING(f'Proactive migration-history repair skipped: {e}'))

    def handle(self, *args, **options):
        self.stdout.write('Running migrations...')
        from django.core.management import call_command

        # Repair known broken history states before Django's consistency check.
        self._proactive_repair()

        try:
            call_command('migrate')
        except InconsistentMigrationHistory as e:
            msg = str(e)
            self.stdout.write(self.style.WARNING(f'Migration history inconsistency detected: {msg}'))
            fixed = self._repair_migration_history(msg)
            if not fixed:
                # Last resort: fake-initial when core tables already exist.
                if 'admin.0001_initial' in msg and 'core.0001_initial' in msg and self._table_exists('core_user'):
                    self.stdout.write(self.style.WARNING('Fallback: faking core.0001_initial then retrying migrate...'))
                    try:
                        call_command('migrate', 'core', '0001_initial', fake=True)
                    except Exception:
                        pass
                    connection.close()
                    connection.ensure_connection()
                    call_command('migrate')
                else:
                    raise
            else:
                # Ensure DB connection is clean after manual SQL on Postgres.
                connection.close()
                connection.ensure_connection()
                self.stdout.write(self.style.WARNING('Retrying migrations after history repair...'))
                call_command('migrate')
        except ProgrammingError as e:
            # Handle case where tables already exist but migrations are not recorded
            # (e.g. Render persistent DB with out-of-sync migration history).
            msg = str(e)
            if 'already exists' in msg:
                self.stdout.write(self.style.WARNING(f'Table already exists during migrate: {msg}'))
                self.stdout.write(self.style.WARNING('Attempting repair and retry...'))
                self._repair_migration_history(msg='admin.0001_initial core.0001_initial')
                connection.close()
                connection.ensure_connection()
                call_command('migrate')
            else:
                raise

        self.stdout.write('Ensuring superuser exists...')
        admin = User.objects.filter(username='admin').first()
        if not admin:
            admin = User.objects.create_superuser(
                username='admin',
                email='admin@gmail.com',
                password='admin',
                is_admin=True
            )
            self.stdout.write(self.style.SUCCESS('Superuser "admin" created successfully!'))
        else:
            # Keep credentials aligned with project requirement
            changed = False
            if not admin.is_staff:
                admin.is_staff = True; changed = True
            if not admin.is_superuser:
                admin.is_superuser = True; changed = True
            if not getattr(admin, 'is_admin', False):
                admin.is_admin = True; changed = True
            if not admin.email:
                admin.email = 'admin@gmail.com'; changed = True
            # Always ensure known password for this project requirement
            admin.set_password('admin')
            changed = True
            if changed:
                admin.save()
            self.stdout.write(self.style.WARNING('Superuser "admin" already exists (credentials ensured).'))

        # Seed a starter post if none exists (helps first deploy look alive)
        if Post.objects.count() == 0:
            Post.objects.create(
                title='Welcome to My Portfolio Blog',
                content=(
                    'This is a starter post created automatically during setup.\n\n'
                    'You can edit or delete it from the admin dashboard. '
                    'This app is configured to generate new AI blog posts automatically three times a day.'
                ),
                excerpt='Starter post to confirm the blog is working after deployment.',
                category='General',
                tags='portfolio,django,react',
                author=admin,
                status='published',
                featured=True,
            )
            self.stdout.write(self.style.SUCCESS('Created starter blog post.'))

        self.stdout.write('Username: admin')
        self.stdout.write('Password: admin')
        self.stdout.write(self.style.SUCCESS('Setup completed successfully!'))
