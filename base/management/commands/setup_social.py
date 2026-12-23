"""Management command to set up social login providers."""
from django.core.management.base import BaseCommand
from django.contrib.sites.models import Site
from allauth.socialaccount.models import SocialApp


class Command(BaseCommand):
    help = 'Set up social login providers (GitHub, Google)'

    def add_arguments(self, parser):
        parser.add_argument('--github-client-id', type=str, help='GitHub OAuth client ID')
        parser.add_argument('--github-secret', type=str, help='GitHub OAuth client secret')
        parser.add_argument('--google-client-id', type=str, help='Google OAuth client ID')
        parser.add_argument('--google-secret', type=str, help='Google OAuth client secret')

    def handle(self, *args, **options):
        site = Site.objects.first()
        if not site:
            self.stderr.write('No site found. Run migrations first.')
            return

        # GitHub
        github_id = options.get('github_client_id')
        github_secret = options.get('github_secret')
        if github_id and github_secret:
            app, created = SocialApp.objects.get_or_create(
                provider='github',
                defaults={
                    'name': 'GitHub',
                    'client_id': github_id,
                    'secret': github_secret,
                }
            )
            if not created:
                app.client_id = github_id
                app.secret = github_secret
                app.save()
            app.sites.add(site)
            self.stdout.write(self.style.SUCCESS('GitHub social app configured'))
        else:
            self.stdout.write(self.style.WARNING('GitHub credentials not provided. Skipping.'))

        # Google
        google_id = options.get('google_client_id')
        google_secret = options.get('google_secret')
        if google_id and google_secret:
            app, created = SocialApp.objects.get_or_create(
                provider='google',
                defaults={
                    'name': 'Google',
                    'client_id': google_id,
                    'secret': google_secret,
                }
            )
            if not created:
                app.client_id = google_id
                app.secret = google_secret
                app.save()
            app.sites.add(site)
            self.stdout.write(self.style.SUCCESS('Google social app configured'))
        else:
            self.stdout.write(self.style.WARNING('Google credentials not provided. Skipping.'))

        self.stdout.write(self.style.SUCCESS('Social login setup complete.'))
        self.stdout.write('To configure OAuth providers:')
        self.stdout.write('1. Go to GitHub Settings > Developer settings > OAuth Apps')
        self.stdout.write('   Create an app with callback URL: http://localhost:8000/accounts/github/login/callback/')
        self.stdout.write('2. Go to Google Cloud Console > APIs & Services > Credentials')
        self.stdout.write('   Create OAuth 2.0 Client ID with redirect URI: http://localhost:8000/accounts/google/login/callback/')
        self.stdout.write('3. Run: python manage.py setup_social --github-client-id <id> --github-secret <secret> --google-client-id <id> --google-secret <secret>')