"""Fill the database with a demo project: the 300 sample students and the reference policy."""
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from allocations import services
from allocations.cohort_import import save_cohort
from allocations.csv_import import parse_upload
from allocations.management.commands.time_reference import SAMPLE_MARKS, SAMPLE_REGISTRATIONS, reference_rules
from allocations.models import Policy, Project, User

OWNER_USERNAME = 'johndoe'
PROJECT_NAME = 'Demo 2026'
POLICY_NAME = 'Reference policy'


class Command(BaseCommand):
    help = 'Create the demo project "Demo 2026" for johndoe: 300 sample students, the reference policy and one run.'

    def add_arguments(self, parser):
        parser.add_argument('--registrations', default=str(SAMPLE_REGISTRATIONS), help='KEATS registrations file.')
        parser.add_argument('--marks', default=str(SAMPLE_MARKS), help='KEATS marks file.')

    def handle(self, *args, **options):
        try:
            owner = User.objects.get(username=OWNER_USERNAME)
        except User.DoesNotExist:
            raise CommandError(f'The user "{OWNER_USERNAME}" does not exist. Run "python manage.py seed" first.')

        existing = Project.objects.filter(name=PROJECT_NAME, owner=owner).first()
        if existing and existing.cohorts.exists():
            self.stdout.write(f'"{PROJECT_NAME}" already has a cohort, so nothing was added.')
            return

        # Read and check the files first, so a bad file fails before anything is saved.
        # The same parser as the upload page, so the demo data goes through the real checks.
        with open(options['registrations'], 'rb') as cohort_file, open(options['marks'], 'rb') as marks_file:
            result = parse_upload(cohort_file, marks_file)
        if result.file_errors:
            raise CommandError(' '.join(problem.message for problem in result.file_errors))

        # The records go in one transaction, so a failure leaves no half-made project behind.
        with transaction.atomic():
            project, project_created = Project.objects.get_or_create(name=PROJECT_NAME, owner=owner)
            policy, _ = Policy.objects.get_or_create(
                project=project, name=POLICY_NAME, defaults={'rules': [rule.to_dict() for rule in reference_rules()]},
            )
            cohort = save_cohort(project, Path(options['registrations']).name, result)

        # The allocation search runs outside that transaction, as run_allocation is designed to:
        # a transaction held open during the search could hold a database lock while it works.
        try:
            # The same call as the Run allocation button, so the results page has a finished run to show.
            run = services.run_allocation(cohort, policy)
        except Exception:
            cohort.delete()
            if project_created:
                project.delete()
            raise

        skipped = len({problem.row_number for problem in result.bad_rows})
        self.stdout.write(
            f'Seeded "{PROJECT_NAME}" for {OWNER_USERNAME}: '
            f'imported {len(result.rows)}, warnings {len(result.warnings)}, skipped {skipped}.'
        )
        self.stdout.write(f'Saved one allocation run: {run.status}, {run.teams.count()} teams.')
