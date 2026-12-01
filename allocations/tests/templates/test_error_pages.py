"""Tests of the page not found and server error pages."""

from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.views.defaults import server_error

from allocations.tests.helpers import create_user


class ErrorPagesTestCase(TestCase):
    """Tests that error pages keep the user inside the site."""

    def test_missing_page_uses_the_site_layout(self):
        response = self.client.get('/no-such-page/')
        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, '404.html')
        self.assertTemplateUsed(response, 'base.html')
        self.assertContains(response, 'Page not found', status_code=404)

    def test_missing_page_links_back_to_the_home_page(self):
        response = self.client.get('/no-such-page/')
        self.assertContains(response, f'href="{reverse("home")}"', status_code=404)

    def test_logged_in_user_keeps_the_menu_on_a_missing_page(self):
        self.client.force_login(create_user())
        response = self.client.get(reverse('project_detail', args=[999]))
        self.assertContains(response, f'href="{reverse("project_list")}"', status_code=404)

    def test_server_error_page_explains_what_happened(self):
        response = server_error(RequestFactory().get('/'))
        self.assertEqual(response.status_code, 500)
        self.assertIn('Something went wrong', response.content.decode())
