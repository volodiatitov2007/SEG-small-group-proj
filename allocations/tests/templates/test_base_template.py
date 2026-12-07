import re
from pathlib import Path

from django.conf import settings
from django.templatetags.static import static
from django.test import TestCase
from django.urls import reverse

from allocations.models import Cohort, Policy, Project
from allocations.policies import GenderRule, TeamSizeRule
from allocations.tests.helpers import create_superuser, create_user

BOOTSTRAP_CDN = 'https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css'
TEMPLATES_FOLDER = Path(settings.BASE_DIR) / 'allocations' / 'templates'


class BaseTemplateTestCase(TestCase):
    """Tests of the layout and menu that all pages share."""

    def setUp(self):
        self.user = create_user()
        self.superuser = create_superuser()

    def current_nav_links(self, response):
        """How many menu links are marked as the current page (breadcrumbs use aria-current too)."""
        return len(re.findall(r'class="nav-link"[^>]*aria-current="page"', response.content.decode()))

    def page_urls(self):
        """The URL of every page of the application."""
        return [
            reverse('dashboard'),
            reverse('project_list'),
            reverse('profile'),
            reverse('password'),
            reverse('user_list'),
            reverse('user_create'),
            reverse('user_detail', args=[self.user.id]),
            reverse('user_update', args=[self.user.id]),
            reverse('user_delete', args=[self.user.id]),
        ]

    def test_logged_out_pages_extend_base_template(self):
        for url in [reverse('home'), reverse('log_in')]:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertTemplateUsed(response, 'base.html')

    def test_logged_in_pages_extend_base_template(self):
        self.client.force_login(self.superuser)
        for url in self.page_urls():
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertTemplateUsed(response, 'base.html')

    def test_pages_use_bootstrap_cdn_then_site_css(self):
        response = self.client.get(reverse('home'))
        html = response.content.decode()
        bootstrap = html.index(BOOTSTRAP_CDN)
        site_css = html.index(static('allocations/site.css'))
        self.assertLess(bootstrap, site_css)

    def test_bootstrap_is_not_a_static_file(self):
        # The brief does not allow Bootstrap as static files.
        static_folder = Path(settings.BASE_DIR) / 'allocations' / 'static'
        self.assertEqual(list(static_folder.rglob('bootstrap*')), [])

    def test_pages_load_no_fonts_from_other_hosts(self):
        response = self.client.get(reverse('home'))
        self.assertNotContains(response, 'fonts.googleapis')

    def test_pages_have_skip_link_to_main(self):
        response = self.client.get(reverse('home'))
        self.assertContains(response, 'href="#main"')
        self.assertContains(response, '<main id="main"')

    def test_base_template_has_no_inline_styles(self):
        self.assertNotIn('style="', (TEMPLATES_FOLDER / 'base.html').read_text())

    def test_pages_do_not_contain_javascript(self):
        self.client.force_login(self.superuser)
        for url in self.page_urls():
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertNotContains(response, '<script')

    def test_templates_do_not_contain_javascript(self):
        for template in TEMPLATES_FOLDER.rglob('*.html'):
            with self.subTest(template=template.name):
                self.assertNotIn('<script', template.read_text())

    def test_application_has_no_javascript_files(self):
        app_folder = Path(settings.BASE_DIR) / 'allocations'
        self.assertEqual(list(app_folder.rglob('*.js')), [])

    # The menu

    def test_menu_when_logged_out(self):
        response = self.client.get(reverse('home'))
        self.assertContains(response, f'href="{reverse("log_in")}"')
        self.assertNotContains(response, f'href="{reverse("dashboard")}"')
        self.assertNotContains(response, f'href="{reverse("project_list")}"')
        self.assertNotContains(response, f'href="{reverse("profile")}"')
        self.assertNotContains(response, f'href="{reverse("password")}"')
        self.assertNotContains(response, f'href="{reverse("user_list")}"')
        self.assertNotContains(response, 'Log out')

    def test_menu_of_normal_user(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse('project_list'))
        self.assertContains(response, f'href="{reverse("project_list")}"')
        self.assertContains(response, static('allocations/site.css'))
        self.assertContains(response, f'href="{reverse("profile")}"')
        self.assertContains(response, 'Log out')
        self.assertContains(response, f'href="{reverse("dashboard")}"')
        self.assertNotContains(response, f'href="{reverse("password")}"')
        self.assertNotContains(response, f'href="{reverse("user_list")}"')
        self.assertNotContains(response, f'href="{reverse("log_in")}"')

    def test_menu_of_superuser_also_has_users_option(self):
        self.client.force_login(self.superuser)
        response = self.client.get(reverse('project_list'))
        self.assertContains(response, f'href="{reverse("project_list")}"')
        self.assertContains(response, f'href="{reverse("profile")}"')
        self.assertContains(response, f'href="{reverse("user_list")}"')
        self.assertContains(response, 'Log out')
        self.assertContains(response, f'href="{reverse("dashboard")}"')
        self.assertNotContains(response, f'href="{reverse("password")}"')

    def test_projects_is_current_section_on_project_list(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse('project_list'))
        self.assertContains(
            response, f'<a class="nav-link" href="{reverse("project_list")}" aria-current="page">Projects</a>'
        )
        self.assertEqual(self.current_nav_links(response), 1)

    def test_dashboard_is_current_section_on_dashboard(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse('dashboard'))
        self.assertContains(
            response, f'<a class="nav-link" href="{reverse("dashboard")}" aria-current="page">Dashboard</a>'
        )
        self.assertEqual(self.current_nav_links(response), 1)

    def test_projects_is_current_section_on_project_pages(self):
        project = Project.objects.create(owner=self.user, name='Group project')
        self.client.force_login(self.user)
        cohort = Cohort.objects.create(project=project, original_filename='students.csv', columns=[])
        rules = [TeamSizeRule(4, 5).to_dict(), GenderRule().to_dict()]
        policy = Policy.objects.create(project=project, name='Reference', rules=rules)
        for url in [
            reverse('project_detail', args=[project.id]),
            reverse('policy_list', args=[project.id]),
            reverse('policy_delete', args=[policy.id]),
            reverse('cohort_delete', args=[cohort.id]),
        ]:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(
                    response, f'<a class="nav-link" href="{reverse("project_list")}" aria-current="page">Projects</a>'
                )
                self.assertEqual(self.current_nav_links(response), 1)

    def test_profile_is_current_section_on_profile_and_password(self):
        self.client.force_login(self.user)
        for url in [reverse('profile'), reverse('password')]:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(
                    response, f'<a class="nav-link" href="{reverse("profile")}" aria-current="page">Profile</a>'
                )
                self.assertEqual(self.current_nav_links(response), 1)

    def test_missing_page_renders_the_404_page_with_the_menu(self):
        # A missing URL has no resolver_match, so the menu must not look up url_name on None.
        with self.settings(DEBUG=False):
            response = self.client.get('/no-such-page/')
            self.assertEqual(response.status_code, 404)
            self.assertTemplateUsed(response, '404.html')
            self.assertNotContains(response, 'aria-current', status_code=404)
            self.client.force_login(self.user)
            response = self.client.get('/no-such-page/')
            self.assertContains(response, f'href="{reverse("project_list")}"', status_code=404)
            self.assertNotContains(response, 'aria-current', status_code=404)

    def test_current_menu_link_uses_aria_current_page(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse('project_list'))
        self.assertNotContains(response, 'aria-current="true"')

    def test_users_is_current_section_on_user_pages(self):
        self.client.force_login(self.superuser)
        response = self.client.get(reverse('user_list'))
        self.assertContains(
            response, f'<a class="nav-link" href="{reverse("user_list")}" aria-current="page">Users</a>'
        )

    def test_profile_page_links_to_change_password(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse('profile'))
        self.assertContains(
            response, f'<a class="btn btn-outline-secondary" href="{reverse("password")}">Change password</a>'
        )

    def test_log_out_menu_option_is_a_post_form(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse('project_list'))
        self.assertContains(response, f'<form method="post" action="{reverse("log_out")}">')
        self.assertContains(response, 'csrfmiddlewaretoken')

    # Messages

    def test_success_message_is_shown_as_success_alert(self):
        self.client.force_login(self.user)
        data = {
            'username': 'johndoe',
            'first_name': 'John',
            'last_name': 'Doe',
            'email': 'johndoe@example.org',
        }
        response = self.client.post(reverse('profile'), data, follow=True)
        self.assertContains(response, '<div class="alert alert-success">Your profile has been updated.</div>')

    def test_error_message_is_shown_as_danger_alert(self):
        self.client.force_login(self.superuser)
        url = reverse('user_delete', args=[self.superuser.id])
        response = self.client.post(url, follow=True)
        self.assertContains(response, '<div class="alert alert-danger">You cannot delete your own account.</div>')

    def test_message_is_only_shown_once(self):
        self.client.force_login(self.superuser)
        self.client.post(reverse('user_delete', args=[self.superuser.id]), follow=True)
        response = self.client.get(reverse('dashboard'))
        self.assertNotContains(response, 'alert')
