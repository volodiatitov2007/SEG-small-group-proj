"""Time an allocation of the sample cohort under the brief's reference policy.

The time covers allocate() only, not the CSV import or saving to the database.
"""
from pathlib import Path
from types import SimpleNamespace

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from allocations.allocator import OK, allocate
from allocations.csv_import import parse_cohort_csv
from allocations.policies import AttainmentSpreadRule, EthnicityRule, GenderRule, TeamSizeRule, student_view

SAMPLE_CSV = Path(settings.BASE_DIR) / 'allocations/tests/fixtures/csv/sample_student_cohort_data.csv'
TIME_LIMIT_SECONDS = 30


def reference_rules():
    """Return the reference policy rules that exist so far."""
    # shortcut: the same-attribute rule (open PR #28) is added here once it merges
    return [
        TeamSizeRule(4, 5),
        GenderRule(hard=False, priority=1),
        EthnicityRule(priority=1),
        AttainmentSpreadRule(priority=2),
    ]


class Command(BaseCommand):
    help = (
        'Allocate the sample cohort under the reference policy and check allocate() takes under 30 seconds. '
        'The time does not include the CSV import or saving to the database.'
    )

    def add_arguments(self, parser):
        parser.add_argument('--csv', default=str(SAMPLE_CSV), help='Cohort CSV to allocate.')
        parser.add_argument('--seed', type=int, default=0)

    def handle(self, *args, **options):
        with open(options['csv'], 'rb') as cohort_file:
            imported = parse_cohort_csv(cohort_file)
        if imported.file_errors:
            raise CommandError(' '.join(problem.message for problem in imported.file_errors))
        students = [student_view(SimpleNamespace(id=number, **row)) for number, row in enumerate(imported.rows, 1)]
        rules = reference_rules()
        result = allocate(students, rules, seed=options['seed'])

        self.stdout.write(f'Rules: {", ".join(rule.key for rule in rules)}')
        self.stdout.write(f'Students: {len(students)} imported, {len(imported.bad_rows)} rows skipped')
        self.stdout.write(f'Status: {result.status}. {result.message}')
        self.stdout.write(f'Time: {result.duration_seconds:.2f} s for allocate() only (limit {TIME_LIMIT_SECONDS} s)')
        if result.status != OK:
            raise CommandError('The reference policy did not produce an allocation.')
        if result.duration_seconds >= TIME_LIMIT_SECONDS:
            raise CommandError(f'The allocation took {result.duration_seconds:.2f} s, over the limit.')
