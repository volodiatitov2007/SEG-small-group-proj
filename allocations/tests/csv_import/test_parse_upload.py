"""Tests of parse_upload in allocations/csv_import.py."""

import io
from pathlib import Path

from django.test import SimpleTestCase

from allocations.csv_import import parse_upload

FIXTURES = Path(__file__).resolve().parent.parent / 'fixtures' / 'csv'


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


class KeatsSampleFilesTestCase(SimpleTestCase):
    """Tests with the sample registrations and marks files published on KEATS with the addendum."""

    def parse(self, marks=True):
        with open(FIXTURES / 'sample_registrations_file.csv', 'rb') as registrations_file:
            if not marks:
                return parse_upload(registrations_file)
            with open(FIXTURES / 'sample_marks_file.csv', 'rb') as marks_file:
                return parse_upload(registrations_file, marks_file)

    def test_both_files_give_300_students_each_with_a_c_score(self):
        result = self.parse()
        self.assertEqual(len(result.rows), 300)
        self.assertTrue(all(row['c_score'] is not None for row in result.rows))

    def test_both_files_have_no_problems_or_mismatches(self):
        result = self.parse()
        self.assertEqual(result.file_errors, [])
        self.assertEqual(result.bad_rows, [])
        self.assertEqual(result.warnings, [])
        self.assertEqual(result.missing_c_scores, [])
        self.assertEqual(result.marks_only, [])

    def test_first_student_is_matched_to_their_mark(self):
        self.assertEqual(self.parse().rows[0], {
            'first_name': 'Rahul',
            'last_name': 'Khan',
            'email': 'rahul.khan@students.example',
            'gender': 2,
            'ethnicity': 1,
            'c_score': 57,
            'extra': {'schedule': '1: Yes', 'ambition': '1: Exceed workload'},
        })

    def test_registrations_file_alone_imports_everyone_without_a_c_score(self):
        result = self.parse(marks=False)
        self.assertEqual(len(result.rows), 300)
        self.assertTrue(all(row['c_score'] is None for row in result.rows))
