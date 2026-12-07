"""Tests of the form used to upload a cohort CSV file."""

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase

from allocations.forms import MAX_UPLOAD_MEGABYTES, CohortUploadForm

MAX_UPLOAD_BYTES = MAX_UPLOAD_MEGABYTES * 1024 * 1024


def uploaded_file(name, content=b'first_name,last_name,email\n'):
    """Return a file, as if it had been uploaded with this name."""
    return SimpleUploadedFile(name, content, content_type='text/csv')


class CohortUploadFormTestCase(SimpleTestCase):
    """Tests of the form used to upload a cohort CSV file."""

    def test_form_has_a_registrations_and_a_marks_file_field(self):
        self.assertEqual(list(CohortUploadForm().fields), ['file', 'marks_file'])

    def test_csv_file_is_valid(self):
        form = CohortUploadForm(data={}, files={'file': uploaded_file('cohort.csv')})
        self.assertTrue(form.is_valid())

    def test_capital_letters_in_the_extension_are_fine(self):
        form = CohortUploadForm(data={}, files={'file': uploaded_file('COHORT.CSV')})
        self.assertTrue(form.is_valid())

    def test_file_that_is_not_csv_is_rejected(self):
        form = CohortUploadForm(data={}, files={'file': uploaded_file('cohort.xlsx')})
        self.assertFalse(form.is_valid())
        self.assertIn('Please upload a .csv file.', form.errors['file'])

    def test_no_file_is_rejected(self):
        form = CohortUploadForm(data={}, files={})
        self.assertFalse(form.is_valid())
        self.assertIn('This field is required.', form.errors['file'])

    def test_marks_file_is_optional(self):
        form = CohortUploadForm(data={}, files={'file': uploaded_file('cohort.csv')})
        self.assertTrue(form.is_valid())
        self.assertIsNone(form.cleaned_data['marks_file'])

    def test_marks_file_that_is_not_csv_is_rejected(self):
        files = {'file': uploaded_file('cohort.csv'), 'marks_file': uploaded_file('marks.xlsx')}
        form = CohortUploadForm(data={}, files=files)
        self.assertFalse(form.is_valid())
        self.assertIn('Please upload a .csv file.', form.errors['marks_file'])

    def test_file_at_the_size_limit_is_valid(self):
        form = CohortUploadForm(data={}, files={'file': uploaded_file('cohort.csv', b'a' * MAX_UPLOAD_BYTES)})
        self.assertTrue(form.is_valid())

    def test_file_over_the_size_limit_is_rejected(self):
        form = CohortUploadForm(data={}, files={'file': uploaded_file('cohort.csv', b'a' * (MAX_UPLOAD_BYTES + 1))})
        self.assertFalse(form.is_valid())
        self.assertIn(
            f'This file is too big. The largest file you can upload is {MAX_UPLOAD_MEGABYTES} MB.', form.errors['file']
        )

    def test_marks_file_over_the_size_limit_is_rejected(self):
        files = {
            'file': uploaded_file('cohort.csv'),
            'marks_file': uploaded_file('marks.csv', b'a' * (MAX_UPLOAD_BYTES + 1)),
        }
        form = CohortUploadForm(data={}, files=files)
        self.assertFalse(form.is_valid())
        self.assertIn(
            f'This file is too big. The largest file you can upload is {MAX_UPLOAD_MEGABYTES} MB.',
            form.errors['marks_file'],
        )
