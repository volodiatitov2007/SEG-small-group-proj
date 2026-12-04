"""Tests of the cohort views in allocations/views/cohort_views.py."""

from datetime import timedelta
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from allocations.models import AllocationRun, Cohort, Project, Student
from allocations.tests.helpers import create_superuser, create_user, log_in_url_for, messages_in

FIXTURES = Path(__file__).resolve().parent.parent / 'fixtures' / 'csv'


class CohortDetailViewTestCase(TestCase):
    """Tests of the page that shows the students in a cohort."""

    def setUp(self):
        self.user = create_user()
        project = Project.objects.create(name='SEG 2026', owner=self.user)
        self.cohort = Cohort.objects.create(project=project, original_filename='cohort.csv')
        Student.objects.create(
            cohort=self.cohort, first_name='Ada', last_name='Lovelace', email='ada@example.org',
            gender=1, ethnicity=4, c_score=57,
        )
        self.url = reverse('cohort_detail', args=[self.cohort.id])
        self.client.force_login(self.user)

    def test_cohort_detail_url(self):
        self.assertEqual(self.url, f'/cohorts/{self.cohort.id}/')

    def test_logged_out_user_is_redirected_to_log_in(self):
        self.client.logout()
        response = self.client.get(self.url)
        self.assertRedirects(response, log_in_url_for(self.url))

    def test_page_shows_the_cohort_and_its_students(self):
        response = self.client.get(self.url)
        self.assertTemplateUsed(response, 'cohort_detail.html')
        self.assertContains(response, 'cohort.csv')
        self.assertContains(response, 'Ada Lovelace')
        self.assertContains(response, 'ada@example.org')
        self.assertContains(response, '1 student</p>')

    def test_page_links_back_to_the_project(self):
        response = self.client.get(self.url)
        self.assertContains(response, reverse('project_detail', args=[self.cohort.project.id]))

    def test_gender_and_ethnicity_are_shown_as_words(self):
        response = self.client.get(self.url)
        self.assertContains(response, '<td>Woman</td>', html=True)
        self.assertContains(response, '<td>White</td>', html=True)

    def test_missing_c_score_is_shown_as_a_dash(self):
        Student.objects.filter(email='ada@example.org').update(c_score=None)
        response = self.client.get(self.url)
        self.assertContains(response, '<td>—</td>', html=True)

    def add_students(self, count):
        """Add count more students to the cohort."""
        Student.objects.bulk_create(
            Student(cohort=self.cohort, first_name='Student', last_name=f'{number:03}', email=f's{number}@example.org')
            for number in range(count)
        )

    def test_short_cohort_has_no_page_links(self):
        response = self.client.get(self.url)
        self.assertNotContains(response, 'Page 1 of')

    def test_long_cohort_is_split_into_pages_of_50(self):
        self.add_students(119)
        response = self.client.get(self.url)
        self.assertContains(response, '120 students')
        self.assertContains(response, 'Page 1 of 3')
        self.assertEqual(len(response.context['page']), 50)
        self.assertContains(response, '?page=2')

    def test_last_page_shows_the_remaining_students(self):
        self.add_students(119)
        response = self.client.get(self.url, {'page': 3})
        self.assertContains(response, 'Page 3 of 3')
        self.assertEqual(len(response.context['page']), 20)
        self.assertNotContains(response, 'Next')

    def test_page_that_is_not_a_number_shows_the_first_page(self):
        response = self.client.get(self.url, {'page': 'abc'})
        self.assertEqual(response.context['page'].number, 1)

    def test_other_users_cohort_gives_404(self):
        other_project = Project.objects.create(name='Theirs', owner=create_superuser())
        other_cohort = Cohort.objects.create(project=other_project, original_filename='theirs.csv')
        response = self.client.get(reverse('cohort_detail', args=[other_cohort.id]))
        self.assertEqual(response.status_code, 404)

    def test_missing_cohort_gives_404(self):
        response = self.client.get(reverse('cohort_detail', args=[999]))
        self.assertEqual(response.status_code, 404)


class CohortMissingCScoresTestCase(TestCase):
    """Tests of the lasting note on the cohort page about students with no c-score."""

    def setUp(self):
        self.user = create_user()
        project = Project.objects.create(name='SEG 2026', owner=self.user)
        self.cohort = Cohort.objects.create(project=project, original_filename='cohort.csv')
        Student.objects.create(
            cohort=self.cohort, first_name='Ada', last_name='Lovelace', email='ada@example.org', c_score=57,
        )
        self.url = reverse('cohort_detail', args=[self.cohort.id])
        self.client.force_login(self.user)

    def test_no_note_when_every_student_has_a_c_score(self):
        response = self.client.get(self.url)
        self.assertNotContains(response, 'no c-score')

    def test_students_without_a_c_score_are_listed(self):
        Student.objects.create(cohort=self.cohort, first_name='Alan', last_name='Turing', email='alan@example.org')
        response = self.client.get(self.url)
        self.assertContains(response, '1 student has no c-score.')
        self.assertContains(response, 'Alan Turing (alan@example.org)')
        self.assertNotContains(response, 'Ada Lovelace (ada@example.org)')

    def test_note_counts_every_student_without_a_c_score(self):
        for number in range(3):
            Student.objects.create(
                cohort=self.cohort, first_name='Student', last_name=str(number), email=f's{number}@example.org',
            )
        response = self.client.get(self.url)
        self.assertContains(response, '3 students have no c-score.')

    def test_note_is_still_shown_on_later_visits(self):
        Student.objects.create(cohort=self.cohort, first_name='Alan', last_name='Turing', email='alan@example.org')
        self.client.get(self.url)
        response = self.client.get(self.url)
        self.assertContains(response, '1 student has no c-score.')



class CohortDeleteViewTestCase(TestCase):
    """Tests of deleting a cohort."""

    def setUp(self):
        self.user = create_user()
        self.project = Project.objects.create(name='SEG 2026', owner=self.user)
        self.cohort = Cohort.objects.create(project=self.project, original_filename='cohort.csv')
        Student.objects.create(cohort=self.cohort, first_name='Ada', last_name='Lovelace', email='ada@example.org')
        self.url = reverse('cohort_delete', args=[self.cohort.id])
        self.client.force_login(self.user)

    def add_run(self):
        AllocationRun.objects.create(project=self.project, cohort=self.cohort, status=AllocationRun.Status.OK)

    def test_cohort_delete_url(self):
        self.assertEqual(self.url, f'/cohorts/{self.cohort.id}/delete/')

    def test_logged_out_user_is_redirected_to_log_in(self):
        self.client.logout()
        response = self.client.get(self.url)
        self.assertRedirects(response, log_in_url_for(self.url))

    def test_cohort_page_links_to_delete(self):
        response = self.client.get(reverse('cohort_detail', args=[self.cohort.id]))
        self.assertContains(response, self.url)

    def test_get_asks_for_confirmation_and_deletes_nothing(self):
        response = self.client.get(self.url)
        self.assertTemplateUsed(response, 'cohort_confirm_delete.html')
        self.assertContains(response, 'Are you sure you want to delete cohort.csv and its 1 student?')
        self.assertTrue(Cohort.objects.exists())

    def test_post_deletes_the_cohort_and_its_students(self):
        self.client.post(self.url)
        self.assertFalse(Cohort.objects.exists())
        self.assertFalse(Student.objects.exists())

    def test_post_redirects_to_the_project_with_a_message(self):
        response = self.client.post(self.url, follow=True)
        self.assertRedirects(response, reverse('project_detail', args=[self.project.id]))
        self.assertIn('Cohort cohort.csv has been deleted.', messages_in(response))

    def test_cohort_used_by_a_run_explains_why_it_cannot_be_deleted(self):
        self.add_run()
        response = self.client.get(self.url)
        self.assertContains(response, 'is used by 1 allocation run, so it can')
        self.assertNotContains(response, f'action="{self.url}"')

    def test_post_does_not_delete_a_cohort_used_by_a_run(self):
        self.add_run()
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(Cohort.objects.exists())

    def test_other_users_cohort_gives_404_and_is_not_deleted(self):
        other_project = Project.objects.create(name='Theirs', owner=create_superuser())
        other_cohort = Cohort.objects.create(project=other_project, original_filename='theirs.csv')
        response = self.client.post(reverse('cohort_delete', args=[other_cohort.id]))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(Cohort.objects.filter(pk=other_cohort.pk).exists())

    def test_missing_cohort_gives_404(self):
        response = self.client.get(reverse('cohort_delete', args=[999]))
        self.assertEqual(response.status_code, 404)


class CohortUploadViewTestCase(TestCase):
    """Tests of uploading a cohort CSV file to a project."""

    def setUp(self):
        self.user = create_user()
        self.project = Project.objects.create(name='SEG 2026', owner=self.user)
        self.url = reverse('cohort_upload', args=[self.project.id])
        self.client.force_login(self.user)

    def upload(self, text, name='cohort.csv', **kwargs):
        """Post CSV text to the upload page as if it were a file."""
        file = SimpleUploadedFile(name, text.encode('utf-8'), content_type='text/csv')
        return self.client.post(self.url, {'file': file}, **kwargs)

    def test_cohort_upload_url(self):
        self.assertEqual(self.url, f'/projects/{self.project.id}/upload/')

    def test_logged_out_user_is_redirected_to_log_in(self):
        self.client.logout()
        response = self.client.get(self.url)
        self.assertRedirects(response, log_in_url_for(self.url))

    def test_get_shows_the_upload_form(self):
        response = self.client.get(self.url)
        self.assertTemplateUsed(response, 'cohort_upload.html')
        self.assertContains(response, 'enctype="multipart/form-data"')
        self.assertEqual(Cohort.objects.count(), 0)

    def test_good_file_saves_a_cohort_with_its_students(self):
        self.upload('first_name,last_name,email\nAda,Lovelace,ada@example.org\nAlan,Turing,alan@example.org\n')
        cohort = Cohort.objects.get()
        self.assertEqual(cohort.project, self.project)
        self.assertEqual(cohort.original_filename, 'cohort.csv')
        self.assertEqual(cohort.students.count(), 2)

    def test_extra_columns_are_kept_for_each_student(self):
        self.upload(
            'first_name,last_name,email,schedule\n'
            'Ada,Lovelace,ada@example.org,1: Yes\n'
            'Alan,Turing,alan@example.org,2: No\n'
            'Grace,Hopper,grace@example.org,1: Yes\n'
            'Katherine,Johnson,katherine@example.org,2: No\n'
            'Tim,Berners-Lee,tim@example.org,1: Yes\n'
        )
        self.assertEqual(Student.objects.count(), 5)
        self.assertEqual(Student.objects.get(email='alan@example.org').extra, {'schedule': '2: No'})

    def test_blank_c_score_is_saved_as_none_with_a_warning(self):
        response = self.upload('first_name,last_name,email,c-score\nAda,Lovelace,ada@example.org,\n', follow=True)
        self.assertIsNone(Student.objects.get().c_score)
        self.assertContains(response, '1 warning</summary>')
        self.assertContains(response, 'c-score is blank')

    def test_good_file_redirects_to_the_cohort_with_a_message(self):
        response = self.upload('first_name,last_name,email\nAda,Lovelace,ada@example.org\n', follow=True)
        cohort = Cohort.objects.get()
        self.assertRedirects(response, reverse('cohort_detail', args=[cohort.id]))
        self.assertIn('Uploaded cohort.csv: imported 1, skipped 0.', messages_in(response))

    def test_bad_rows_are_skipped_and_listed_on_the_cohort_page(self):
        response = self.upload(
            'first_name,last_name,email\nAda,Lovelace,ada@example.org\nBob,Brown,bob@\n', follow=True
        )
        self.assertEqual(Student.objects.count(), 1)
        self.assertIn('Uploaded cohort.csv: imported 1, skipped 1.', messages_in(response))
        self.assertContains(response, 'These rows were skipped')
        self.assertContains(response, 'Row 3:')

    def test_a_row_with_two_problems_counts_as_one_skipped_row(self):
        response = self.upload(
            'first_name,last_name,email\nAda,Lovelace,ada@example.org\n,,bob@\n', follow=True
        )
        self.assertIn('Uploaded cohort.csv: imported 1, skipped 1.', messages_in(response))

    def test_upload_problems_are_only_shown_once(self):
        self.upload('first_name,last_name,email\nAda,Lovelace,ada@example.org\nBob,Brown,bob@\n', follow=True)
        response = self.client.get(reverse('cohort_detail', args=[Cohort.objects.get().id]))
        self.assertNotContains(response, 'These rows were skipped')

    def test_file_error_saves_nothing_and_is_shown(self):
        response = self.upload('first_name,last_name\nAda,Lovelace\n')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Cohort.objects.count(), 0)
        self.assertContains(response, 'Nothing was imported')
        self.assertContains(response, 'Required column')

    def test_file_with_no_good_rows_saves_nothing_and_lists_the_bad_rows(self):
        response = self.upload('first_name,last_name,email\nBob,Brown,bob@\n')
        self.assertEqual(Cohort.objects.count(), 0)
        self.assertContains(response, 'No students could be imported')
        self.assertContains(response, 'Row 2:')

    def test_file_that_is_not_csv_is_rejected(self):
        response = self.upload('first_name,last_name,email\n', name='cohort.xlsx')
        self.assertEqual(Cohort.objects.count(), 0)
        self.assertContains(response, 'Please upload a .csv file.')

    def test_sample_file_imports_300_students_shown_in_pages(self):
        with open(FIXTURES / 'sample_student_cohort_data.csv', 'rb') as file:
            response = self.client.post(self.url, {'file': file}, follow=True)
        self.assertEqual(Student.objects.count(), 300)
        self.assertContains(response, '300 students')
        self.assertContains(response, 'Page 1 of 6')

    def test_other_users_project_gives_404_and_saves_nothing(self):
        other_project = Project.objects.create(name='Theirs', owner=create_superuser())
        response = self.client.post(
            reverse('cohort_upload', args=[other_project.id]),
            {'file': SimpleUploadedFile('c.csv', b'first_name,last_name,email\nAda,Lovelace,ada@example.org\n')},
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(Cohort.objects.count(), 0)

    def upload_with_marks(self, registrations, marks):
        """Post a registrations file and a marks file to the upload page, following the redirect."""
        files = {
            'file': SimpleUploadedFile('registrations.csv', registrations.encode('utf-8')),
            'marks_file': SimpleUploadedFile('marks.csv', marks.encode('utf-8')),
        }
        return self.client.post(self.url, files, follow=True)

    def test_marks_file_gives_students_their_c_scores(self):
        self.upload_with_marks(
            'first_name,last_name,email\nAda,Lovelace,ada@example.org\n', 'name,email,c-score\nAda,ada@example.org,57\n'
        )
        self.assertEqual(Student.objects.get().c_score, 57)

    def test_students_without_a_mark_are_listed_on_the_cohort_page(self):
        response = self.upload_with_marks(
            'first_name,last_name,email\nAda,Lovelace,ada@example.org\nAlan,Turing,alan@example.org\n',
            'name,email,c-score\nAda,ada@example.org,57\n',
        )
        self.assertContains(response, '1 student has no c-score')
        self.assertContains(response, 'Alan Turing (alan@example.org)')

    def test_marks_for_unregistered_students_are_listed_and_not_imported(self):
        response = self.upload_with_marks(
            'first_name,last_name,email\nAda,Lovelace,ada@example.org\n',
            'name,email,c-score\nAda,ada@example.org,57\nBob,bob@example.org,40\n',
        )
        self.assertEqual(Student.objects.count(), 1)
        self.assertContains(response, 'is not registered, so not imported')
        self.assertContains(response, 'bob@example.org')

    def test_broken_marks_file_saves_nothing(self):
        response = self.upload_with_marks(
            'first_name,last_name,email\nAda,Lovelace,ada@example.org\n', 'name,email\nAda,ada@example.org\n'
        )
        self.assertEqual(Cohort.objects.count(), 0)
        self.assertContains(response, 'Marks file: Required column')


class ProjectPageCohortsTestCase(TestCase):
    """Tests of the cohorts section on the project page."""

    def setUp(self):
        self.user = create_user()
        self.project = Project.objects.create(name='SEG 2026', owner=self.user)
        self.url = reverse('project_detail', args=[self.project.id])
        self.client.force_login(self.user)

    def test_project_page_links_to_the_upload_page(self):
        response = self.client.get(self.url)
        self.assertContains(response, reverse('cohort_upload', args=[self.project.id]))

    def test_project_page_links_to_each_cohort_newest_first(self):
        older = Cohort.objects.create(project=self.project, original_filename='older.csv')
        newer = Cohort.objects.create(project=self.project, original_filename='newer.csv')
        Cohort.objects.filter(pk=older.pk).update(uploaded_at=newer.uploaded_at - timedelta(days=1))
        response = self.client.get(self.url)
        self.assertContains(response, reverse('cohort_detail', args=[newer.id]))
        content = response.content.decode()
        self.assertLess(content.index('newer.csv'), content.index('older.csv'))
