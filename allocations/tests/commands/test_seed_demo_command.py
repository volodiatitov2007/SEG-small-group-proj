import os
from io import StringIO
from tempfile import NamedTemporaryFile
from unittest import mock

from django.core.management import CommandError, call_command
from django.db import connection
from django.test import TestCase

from allocations import services
from allocations.management.commands.time_reference import reference_rules
from allocations.models import AllocationRun, Cohort, Policy, Project, Student, User

REGISTRATIONS_HEADER = 'first_name,last_name,email,gender,ethnicity\n'
MARKS_HEADER = 'name,email,c-score\n'


class SeedDemoCommandTestCase(TestCase):
    """Tests of the "python manage.py seed_demo" command."""

    def setUp(self):
        self.johndoe = User.objects.create_user(
            username='johndoe', first_name='John', last_name='Doe', email='johndoe@example.org', password='Allocation123',
        )

    def run_command(self, *args):
        output = StringIO()
        call_command('seed_demo', *args, stdout=output)
        return output.getvalue()

    def write_csv(self, text):
        file = NamedTemporaryFile('w', suffix='.csv', delete=False, encoding='utf-8')
        self.addCleanup(os.remove, file.name)
        file.write(text)
        file.close()
        return file.name

    def test_creates_the_demo_project_owned_by_johndoe(self):
        self.run_command()
        project = Project.objects.get(name='Demo 2026')
        self.assertEqual(project.owner, self.johndoe)

    def test_loads_all_300_sample_students_into_one_cohort(self):
        self.run_command()
        cohort = Cohort.objects.get(project__name='Demo 2026')
        self.assertEqual(cohort.students.count(), 300)

    def test_prints_how_many_rows_were_imported_warned_about_and_skipped(self):
        output = self.run_command()
        self.assertIn('imported 300, warnings 0, skipped 0', output)

    def test_creates_one_policy_with_the_reference_rules(self):
        self.run_command()
        policy = Policy.objects.get(project__name='Demo 2026')
        self.assertEqual(policy.name, 'Reference policy')
        self.assertEqual(policy.rules, [rule.to_dict() for rule in reference_rules()])
        team_size = policy.rules[0]
        self.assertEqual((team_size['key'], team_size['min_size'], team_size['max_size']), ('team_size', 4, 5))

    def test_every_student_gets_a_c_score_from_the_marks_file(self):
        self.run_command()
        self.assertFalse(Student.objects.filter(c_score__isnull=True).exists())

    def test_saves_one_finished_run_of_the_300_students_in_60_teams(self):
        output = self.run_command()
        run = AllocationRun.objects.get()
        self.assertEqual(run.status, 'ok')
        self.assertEqual(run.project.name, 'Demo 2026')
        self.assertEqual(run.policy_snapshot['rules'], Policy.objects.get().rules)
        self.assertEqual(run.teams.count(), 60)
        self.assertIn('Saved one allocation run: ok, 60 teams.', output)

    def test_running_it_twice_does_not_duplicate_anything(self):
        self.run_command()
        output = self.run_command()
        self.assertEqual(Project.objects.filter(name='Demo 2026').count(), 1)
        self.assertEqual(Cohort.objects.count(), 1)
        self.assertEqual(Student.objects.count(), 300)
        self.assertEqual(Policy.objects.count(), 1)
        self.assertEqual(AllocationRun.objects.count(), 1)
        self.assertIn('already has a cohort', output)

    def test_fails_with_a_message_when_johndoe_does_not_exist(self):
        self.johndoe.delete()
        with self.assertRaisesMessage(CommandError, 'Run "python manage.py seed" first'):
            self.run_command()
        self.assertEqual(Project.objects.count(), 0)

    def test_skips_and_counts_bad_rows_and_saves_a_missing_c_score_with_a_warning(self):
        registrations = self.write_csv(
            REGISTRATIONS_HEADER
            + 'Ann,One,ann@example.org,1,2\n'
            + 'Ben,Two,ben@example.org,2,4\n'
            + 'Cat,Three,not-an-email,1,1\n'
        )
        marks = self.write_csv(MARKS_HEADER + '"One, Ann",ann@example.org,70\n')
        output = self.run_command('--registrations', registrations, '--marks', marks)
        self.assertIn('imported 2, warnings 0, skipped 1', output)
        students = Student.objects.order_by('email')
        self.assertEqual([student.email for student in students], ['ann@example.org', 'ben@example.org'])
        self.assertEqual(students[0].c_score, 70)
        self.assertIsNone(students[1].c_score)

    def test_a_file_with_a_missing_required_column_fails_and_saves_nothing(self):
        registrations = self.write_csv('name,email\nAnn,ann@example.org\n')
        marks = self.write_csv(MARKS_HEADER)
        with self.assertRaises(CommandError):
            self.run_command('--registrations', registrations, '--marks', marks)
        self.assertEqual(Project.objects.count(), 0)
        self.assertEqual(Policy.objects.count(), 0)
        self.assertEqual(Cohort.objects.count(), 0)
        self.assertEqual(Student.objects.count(), 0)
        self.assertEqual(AllocationRun.objects.count(), 0)

    def test_a_failure_after_parsing_leaves_no_project_policy_or_cohort_behind(self):
        with mock.patch('allocations.management.commands.seed_demo.services.run_allocation', side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.run_command()
        self.assertEqual(Project.objects.count(), 0)
        self.assertEqual(Policy.objects.count(), 0)
        self.assertEqual(Cohort.objects.count(), 0)
        self.assertEqual(Student.objects.count(), 0)

    def test_the_allocation_search_runs_outside_the_database_transaction(self):
        open_transactions = len(connection.savepoint_ids)
        seen = []
        real_run_allocation = services.run_allocation

        def run_allocation_and_note_transactions(cohort, policy):
            seen.append(len(connection.savepoint_ids))
            return real_run_allocation(cohort, policy)

        with mock.patch('allocations.management.commands.seed_demo.services.run_allocation',
                        side_effect=run_allocation_and_note_transactions):
            self.run_command()
        self.assertEqual(seen, [open_transactions])
