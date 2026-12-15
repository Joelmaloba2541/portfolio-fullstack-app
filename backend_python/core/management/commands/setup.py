import os
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.db import connection
from django.db.migrations.exceptions import InconsistentMigrationHistory
from core.models import Post

User = get_user_model()


class Command(BaseCommand):
    help = 'Setup database with migrations and create default admin user'

    def _table_exists(self, table_name):
        return table_name in connection.introspection.table_names()

    def handle(self, *args, **options):
        self.stdout.write('Running migrations...')
        from django.core.management import call_command
        try:
            call_command('migrate')
        except InconsistentMigrationHistory as e:
            msg = str(e)
            self.stdout.write(self.style.WARNING(f'Migration history inconsistency detected: {msg}'))
            # Common on existing Render DBs: admin.0001 was applied before core.0001
            # (custom user model). If core tables already exist, align history by faking
            # core's initial migration; otherwise run a normal migrate retry.
            if 'admin.0001_initial' in msg and 'core.0001_initial' in msg and self._table_exists('core_user'):
                self.stdout.write(self.style.WARNING('Repairing by faking core.0001_initial (core tables already exist)...'))
                call_command('migrate', 'core', '0001_initial', fake=True)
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
