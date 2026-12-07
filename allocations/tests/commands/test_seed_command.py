from functools import partial
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.test import TestCase

from allocations import services
from allocations.models import AllocationRun, Cohort, Policy, Project, User


class SeedCommandTestCase(TestCase):
    """Tests of the "python manage.py seed" command."""

    @classmethod
    def setUpTestData(cls):
        # One seed is shared by the class; seeding again skips the demo run.
        # The demo search is cut to 1 s here, test_seed_demo_command runs it in full.
        with mock.patch('allocations.services.run_allocation', partial(services.run_allocation, time_limit=1)):
            call_command('seed', stdout=StringIO())

    def seed(self):
        output = StringIO()
        call_command('seed', stdout=output)
        return output.getvalue()

    def test_seed_creates_102_users(self):
        self.seed()
        self.assertEqual(User.objects.count(), 102)

    def test_seed_creates_superuser_janedoe(self):
        self.seed()
        user = User.objects.get(username='janedoe')
        self.assertEqual(user.get_full_name(), 'Jane Doe')
        self.assertEqual(user.email, 'janedoe@example.org')
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.is_staff)
        self.assertTrue(user.check_password('Allocation123'))

    def test_seed_creates_normal_user_johndoe(self):
        self.seed()
        user = User.objects.get(username='johndoe')
        self.assertEqual(user.get_full_name(), 'John Doe')
        self.assertEqual(user.email, 'johndoe@example.org')
        self.assertFalse(user.is_superuser)
        self.assertFalse(user.is_staff)
        self.assertTrue(user.check_password('Allocation123'))

    def test_janedoe_is_the_only_superuser(self):
        self.seed()
        superusers = User.objects.filter(is_superuser=True)
        self.assertEqual([user.username for user in superusers], ['janedoe'])

    def test_only_superusers_are_staff(self):
        self.seed()
        staff = User.objects.filter(is_staff=True)
        self.assertEqual([user.username for user in staff], ['janedoe'])

    def test_seed_creates_sample_users(self):
        self.seed()
        user = User.objects.get(username='alice.ahmed')
        self.assertEqual(user.first_name, 'Alice')
        self.assertEqual(user.last_name, 'Ahmed')
        self.assertEqual(user.email, 'alice.ahmed@example.org')
        self.assertFalse(user.is_superuser)
        self.assertTrue(user.check_password('Allocation123'))

    def test_seeded_users_are_valid(self):
        self.seed()
        for user in User.objects.all():
            user.full_clean()

    def test_seeding_twice_does_not_create_duplicates(self):
        self.seed()
        self.seed()
        self.assertEqual(User.objects.count(), 102)

    def test_seed_keeps_existing_users(self):
        User.objects.create_user(
            username='alicechen',
            first_name='Alice',
            last_name='Chen',
            email='alicechen@example.org',
            password='Allocation123',
        )
        self.seed()
        self.assertEqual(User.objects.count(), 103)

    def test_seed_reports_how_to_log_in(self):
        output = self.seed()
        self.assertIn('The database now contains 102 users.', output)
        self.assertIn('janedoe', output)
        self.assertIn('johndoe', output)
        self.assertIn('Allocation123', output)

    def test_seed_also_creates_the_demo_project_for_johndoe_with_a_finished_run(self):
        self.seed()
        project = Project.objects.get(name='Demo 2026')
        self.assertEqual(project.owner.username, 'johndoe')
        self.assertEqual(Cohort.objects.filter(project=project).count(), 1)
        self.assertEqual(Policy.objects.filter(project=project).count(), 1)
        self.assertEqual(AllocationRun.objects.get(project=project).status, 'ok')

    def test_seeding_twice_does_not_duplicate_the_demo_project(self):
        self.seed()
        self.seed()
        self.assertEqual(Project.objects.count(), 1)
        self.assertEqual(AllocationRun.objects.count(), 1)
