"""Time an allocation of the sample cohort under the brief's reference policy.

The time covers allocate() only, not the CSV import or saving to the database.
"""
from pathlib import Path
from types import SimpleNamespace

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from allocations.allocator import OK, allocate
from allocations.csv_import import parse_upload
from allocations.policies import AttainmentSpreadRule, EthnicityRule, GenderRule, TeamSizeRule, student_view

FIXTURES = Path(settings.BASE_DIR) / 'allocations/tests/fixtures/csv'
SAMPLE_REGISTRATIONS = FIXTURES / 'sample_registrations_file.csv'
SAMPLE_MARKS = FIXTURES / 'sample_marks_file.csv'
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
        parser.add_argument('--csv', help='Single cohort CSV with the c-score included (the old sample format).')
        parser.add_argument('--registrations', help='KEATS registrations file (default: the sample).')
        parser.add_argument('--marks', help='KEATS marks file (default: the sample).')
        parser.add_argument('--seed', type=int, default=0)

    def handle(self, *args, **options):
        imported = self.read_cohort(options)
        if imported.file_errors:
            raise CommandError(' '.join(problem.message for problem in imported.file_errors))
        students = [student_view(SimpleNamespace(id=number, **row)) for number, row in enumerate(imported.rows, 1)]
        rules = reference_rules()
        result = allocate(students, rules, seed=options['seed'])

        self.stdout.write(f'Rules: {", ".join(rule.key for rule in rules)}')
        self.stdout.write(f'Students: {len(students)} imported, {len(imported.bad_rows)} rows skipped')
        scored = sum(row['c_score'] is not None for row in imported.rows)
        if options['csv']:
            self.stdout.write(f'Students with a c-score: {scored}')
        else:
            self.stdout.write(f'Marks: {scored} students got a mark matched')
        self.stdout.write(f'Status: {result.status}. {result.message}')
        self.stdout.write(f'Time: {result.duration_seconds:.2f} s for allocate() only (limit {TIME_LIMIT_SECONDS} s)')
        if result.status != OK:
            raise CommandError('The reference policy did not produce an allocation.')
        if result.duration_seconds >= TIME_LIMIT_SECONDS:
            raise CommandError(f'The allocation took {result.duration_seconds:.2f} s, over the limit.')

    def read_cohort(self, options):
        """Read the single --csv file, or the registrations and marks files, with the upload view's parser."""
        if options['csv']:
            if options['registrations'] or options['marks']:
                raise CommandError('Use --csv on its own, or --registrations with --marks, not both.')
            with open(options['csv'], 'rb') as cohort_file:
                return parse_upload(cohort_file)
        with open(options['registrations'] or SAMPLE_REGISTRATIONS, 'rb') as cohort_file:
            with open(options['marks'] or SAMPLE_MARKS, 'rb') as marks_file:
                return parse_upload(cohort_file, marks_file)
