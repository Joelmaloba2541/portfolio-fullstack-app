import os
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from core.models import Post

User = get_user_model()


class Command(BaseCommand):
    help = 'Setup database with migrations and create default admin user'

    def handle(self, *args, **options):
        self.stdout.write('Running migrations...')
        from django.core.management import call_command
        call_command('migrate')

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
