from functools import partial
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.test import TestCase

from allocations import services
from allocations.models import AllocationRun, Cohort, Policy, Project, Student, User


class UnseedCommandTestCase(TestCase):
    """Tests of the "python manage.py unseed" command."""

    @classmethod
    def setUpTestData(cls):
        # The demo search is cut to 1 s here, test_seed_demo_command runs it in full.
        with mock.patch('allocations.services.run_allocation', partial(services.run_allocation, time_limit=1)):
            call_command('seed', stdout=StringIO())

    def unseed(self):
        output = StringIO()
        call_command('unseed', stdout=output)
        return output.getvalue()

    def test_unseed_deletes_all_users(self):
        output = self.unseed()
        self.assertEqual(User.objects.count(), 0)
        self.assertIn('Deleted 102 users.', output)

    def test_unseed_also_removes_the_demo_project_and_everything_in_it(self):
        self.unseed()
        self.assertEqual(Project.objects.count(), 0)
        self.assertEqual(Cohort.objects.count(), 0)
        self.assertEqual(Student.objects.count(), 0)
        self.assertEqual(Policy.objects.count(), 0)
        self.assertEqual(AllocationRun.objects.count(), 0)


class UnseedEmptyDatabaseTestCase(TestCase):
    """Tests of the "python manage.py unseed" command on an empty database."""

    def test_unseed_on_empty_database(self):
        output = StringIO()
        call_command('unseed', stdout=output)
        self.assertEqual(User.objects.count(), 0)
        self.assertIn('Deleted 0 users.', output.getvalue())
