from django.test import TestCase
from django.urls import reverse

from allocations.models import AllocationRun, Cohort, Policy, Project
from allocations.policies import GenderRule, TeamSizeRule
from allocations.tests.helpers import create_user, log_in_url_for, messages_in


class PolicyDeleteViewTestCase(TestCase):
    """Tests of deleting a policy."""

    def setUp(self):
        self.owner = create_user()
        self.other_user = create_user(username='other')
        self.project = Project.objects.create(name='SEG 2026', owner=self.owner)
        self.rules = [TeamSizeRule(4, 5).to_dict(), GenderRule().to_dict()]
        self.policy = Policy.objects.create(project=self.project, name='Reference', rules=self.rules)
        self.url = reverse('policy_delete', kwargs={'policy_id': self.policy.id})
        self.list_url = reverse('policy_list', kwargs={'project_id': self.project.id})
        self.edit_url = reverse('policy_update', kwargs={'policy_id': self.policy.id})

    def test_delete_page_has_breadcrumbs_back_to_the_policies(self):
        self.client.force_login(self.owner)
        response = self.client.get(self.url)
        self.assertContains(
            response, f'<li class="breadcrumb-item"><a href="{self.list_url}">Allocation policies</a></li>', html=True
        )
        self.assertContains(response, '<li class="breadcrumb-item active" aria-current="page">Delete policy</li>', html=True)

    def test_policy_delete_url(self):
        self.assertEqual(self.url, f'/policies/{self.policy.id}/delete/')

    def test_logged_out_user_is_redirected_to_log_in(self):
        self.assertRedirects(self.client.get(self.url), log_in_url_for(self.url))
        self.assertRedirects(self.client.post(self.url), log_in_url_for(self.url))
        self.assertTrue(Policy.objects.filter(pk=self.policy.pk).exists())

    def test_edit_page_links_to_the_delete_page(self):
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(self.edit_url), self.url)

    def test_new_policy_page_has_no_delete_link(self):
        self.client.force_login(self.owner)
        response = self.client.get(reverse('policy_create', kwargs={'project_id': self.project.id}))
        self.assertNotContains(response, 'Delete policy')

    def test_get_asks_for_confirmation_and_deletes_nothing(self):
        self.client.force_login(self.owner)
        response = self.client.get(self.url)
        self.assertTemplateUsed(response, 'policy_confirm_delete.html')
        self.assertContains(response, 'Are you sure you want to delete the policy Reference?')
        self.assertContains(response, self.edit_url)
        self.assertTrue(Policy.objects.filter(pk=self.policy.pk).exists())

    def test_post_deletes_the_policy_and_goes_to_the_list(self):
        self.client.force_login(self.owner)
        response = self.client.post(self.url, follow=True)
        self.assertRedirects(response, self.list_url)
        self.assertFalse(Policy.objects.filter(pk=self.policy.pk).exists())
        self.assertIn('Policy Reference has been deleted.', messages_in(response))

    def test_past_runs_keep_the_rules_they_used(self):
        cohort = Cohort.objects.create(project=self.project, original_filename='cohort.csv')
        run = AllocationRun.objects.create(
            project=self.project, cohort=cohort, status=AllocationRun.Status.OK,
            policy_snapshot={'rules': self.rules},
        )
        self.client.force_login(self.owner)
        self.client.post(self.url)
        run.refresh_from_db()
        self.assertEqual(run.policy_snapshot['rules'], self.rules)

    def test_other_users_cannot_delete_the_policy(self):
        self.client.force_login(self.other_user)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.client.post(self.url).status_code, 404)
        self.assertTrue(Policy.objects.filter(pk=self.policy.pk).exists())
