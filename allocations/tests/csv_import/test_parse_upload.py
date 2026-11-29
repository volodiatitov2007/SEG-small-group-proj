"""Tests of parse_upload in allocations/csv_import.py."""

import io

from django.test import SimpleTestCase

from allocations.csv_import import parse_upload


def csv_file(text):
    """Turn CSV text into a file-like object, as if it had been uploaded."""
    return io.BytesIO(text.encode('utf-8'))


REGISTRATIONS = 'first_name,last_name,email\nAda,Lovelace,ada@example.org\nAlan,Turing,alan@example.org\n'


class ParseUploadTestCase(SimpleTestCase):
    """Tests of reading a registrations file together with an optional marks file."""

    def test_without_a_marks_file_it_reads_the_registrations_file(self):
        result = parse_upload(csv_file(REGISTRATIONS))
        self.assertEqual(len(result.rows), 2)
        self.assertEqual(result.missing_c_scores, [])

    def test_marks_file_fills_in_c_scores_and_lists_the_students_without_one(self):
        result = parse_upload(csv_file(REGISTRATIONS), csv_file('email,c-score\nada@example.org,57\n'))
        self.assertEqual(result.rows[0]['c_score'], 57)
        self.assertEqual(result.missing_c_scores, ['Alan Turing (alan@example.org)'])

    def test_marks_file_error_is_a_file_error(self):
        result = parse_upload(csv_file(REGISTRATIONS), csv_file('email\nada@example.org\n'))
        self.assertEqual(len(result.file_errors), 1)
        self.assertTrue(result.file_errors[0].message.startswith('Marks file: '))

    def test_bad_row_in_the_marks_file_is_a_warning(self):
        result = parse_upload(csv_file(REGISTRATIONS), csv_file('email,c-score\nada@example.org,101\n'))
        self.assertEqual(result.file_errors, [])
        self.assertIn('This mark was not used.', result.warnings[0].message)
        self.assertIsNone(result.rows[0]['c_score'])

    def test_marks_file_is_not_read_when_the_registrations_file_has_errors(self):
        marks_file = csv_file('email,c-score\nada@example.org,57\n')
        result = parse_upload(csv_file('first_name,last_name\nAda,Lovelace\n'), marks_file)
        self.assertEqual(len(result.file_errors), 1)
        self.assertEqual(marks_file.tell(), 0)
