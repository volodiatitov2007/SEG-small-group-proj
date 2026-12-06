import os
from io import StringIO
from tempfile import NamedTemporaryFile

from django.core.management import CommandError, call_command
from django.test import TestCase


class TimeReferenceCommandTestCase(TestCase):
    """Tests of the "python manage.py time_reference" command."""

    def run_command(self, *args):
        output = StringIO()
        call_command('time_reference', *args, stdout=output)
        return output.getvalue()

    def test_sample_cohort_is_allocated_under_thirty_seconds_and_the_time_is_printed(self):
        output = self.run_command()
        self.assertIn('Rules: team_size, gender, ethnicity, attainment', output)
        self.assertIn('Students: 300 imported, 0 rows skipped', output)
        self.assertIn('Status: ok.', output)
        self.assertRegex(output, r'Time: \d+\.\d\d s for allocate\(\) only \(limit 30 s\)')

    def test_cohort_that_cannot_fill_teams_of_four_to_five_fails_with_a_message(self):
        path = self.write_csv('first_name,last_name,email,gender\nA,One,a@example.org,1\nB,Two,b@example.org,2\n')
        with self.assertRaisesMessage(CommandError, 'did not produce an allocation'):
            self.run_command('--csv', path)

    def test_csv_without_required_columns_fails_with_the_importer_message(self):
        path = self.write_csv('name,email\nA,a@example.org\n')
        with self.assertRaisesMessage(CommandError, "Required columns 'first_name' and 'last_name' are missing"):
            self.run_command('--csv', path)

    def test_default_run_reads_the_two_addendum_files_and_matches_the_marks(self):
        output = self.run_command()
        self.assertIn('Students: 300 imported, 0 rows skipped', output)
        self.assertIn('Marks: 300 students got a mark matched', output)

    def test_explicit_registrations_and_marks_files_are_used(self):
        registrations = self.write_csv(self.small_cohort)
        marks = self.write_csv('email,c-score\na@example.org,50\nb@example.org,60\nz@example.org,70\n')
        output = self.run_command('--registrations', registrations, '--marks', marks)
        self.assertIn('Students: 4 imported, 0 rows skipped', output)
        self.assertIn('Marks: 2 students got a mark matched', output)

    def test_csv_option_reads_the_single_file_sample(self):
        path = self.write_csv(self.small_cohort)
        output = self.run_command('--csv', path)
        self.assertIn('Students: 4 imported, 0 rows skipped', output)
        self.assertIn('Marks: 0 students got a mark matched', output)

    def test_csv_together_with_registrations_or_marks_is_an_error(self):
        path = self.write_csv(self.small_cohort)
        with self.assertRaisesMessage(CommandError, 'not both'):
            self.run_command('--csv', path, '--marks', path)
        with self.assertRaisesMessage(CommandError, 'not both'):
            self.run_command('--csv', path, '--registrations', path)

    def test_marks_file_without_required_columns_fails_with_the_importer_message(self):
        registrations = self.write_csv(self.small_cohort)
        marks = self.write_csv('name,score\nA,50\n')
        with self.assertRaisesMessage(CommandError, "Marks file: Required column 'email' is missing"):
            self.run_command('--registrations', registrations, '--marks', marks)

    small_cohort = (
        'first_name,last_name,email,gender\n'
        'A,One,a@example.org,1\nB,Two,b@example.org,2\nC,Three,c@example.org,1\nD,Four,d@example.org,2\n'
    )

    def write_csv(self, text):
        """Write a CSV to a temporary file and return its path."""
        handle = NamedTemporaryFile('w', suffix='.csv', delete=False)
        self.addCleanup(os.remove, handle.name)
        handle.write(text)
        handle.close()
        return handle.name
