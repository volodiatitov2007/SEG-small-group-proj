"""Tests of the Cohort model and how deleting it affects students and runs."""

from django.db.models import RestrictedError
from django.test import TestCase

from allocations.models import AllocationRun, Cohort, Project, Student, Team, TeamMembership
from allocations.tests.helpers import create_user


class CohortModelTestCase(TestCase):
    """Tests of the Cohort model."""

    def setUp(self):
        self.project = Project.objects.create(name='SEG 2026', owner=create_user())
        self.cohort = Cohort.objects.create(project=self.project, original_filename='cohort.csv')
        self.student = Student.objects.create(
            cohort=self.cohort, first_name='Ada', last_name='Lovelace', email='ada@example.org',
        )

    def add_run(self):
        """Allocate the student into a team in a new run of the cohort."""
        run = AllocationRun.objects.create(project=self.project, cohort=self.cohort, status=AllocationRun.Status.OK)
        team = Team.objects.create(run=run, name='Team 1')
        TeamMembership.objects.create(team=team, student=self.student)
        return run

    def test_string_is_the_file_name(self):
        self.assertEqual(str(self.cohort), 'cohort.csv')

    def test_columns_start_empty(self):
        self.assertEqual(self.cohort.columns, [])

    def test_deleting_a_cohort_deletes_its_students(self):
        self.cohort.delete()
        self.assertFalse(Student.objects.exists())

    def test_cohort_used_by_a_run_cannot_be_deleted_on_its_own(self):
        self.add_run()
        with self.assertRaises(RestrictedError):
            self.cohort.delete()
        self.assertTrue(Cohort.objects.exists())

    def test_deleting_the_project_deletes_the_cohort_and_its_runs(self):
        self.add_run()
        self.project.delete()
        self.assertFalse(Cohort.objects.exists())
        self.assertFalse(Student.objects.exists())
        self.assertFalse(AllocationRun.objects.exists())
        self.assertFalse(TeamMembership.objects.exists())

    def test_run_string_names_the_project_and_run(self):
        run = self.add_run()
        self.assertEqual(str(run), f'SEG 2026: run {run.pk}')

    def test_team_string_is_its_name(self):
        run = self.add_run()
        self.assertEqual(str(run.teams.get()), 'Team 1')
