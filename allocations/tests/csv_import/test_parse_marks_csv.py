"""Tests of parse_marks_csv in allocations/csv_import.py."""

import io

from django.test import SimpleTestCase

from allocations.csv_import import parse_marks_csv


def csv_file(text):
    """Turn CSV text into a file-like object, as if it had been uploaded."""
    return io.BytesIO(text.encode('utf-8'))


class ParseMarksCsvTestCase(SimpleTestCase):
    """Tests of reading a marks file with each student's c-score."""

    HEADER = 'name,email,c-score\n'

    def test_good_rows_give_c_scores_by_lowercased_email(self):
        result = parse_marks_csv(csv_file(
            self.HEADER + 'Ada Lovelace,ADA@example.org,57\nAlan Turing,alan@example.org,0\n'
        ))
        self.assertEqual(result.c_scores, {'ada@example.org': 57, 'alan@example.org': 0})
        self.assertEqual(result.bad_rows, [])
        self.assertEqual(result.file_errors, [])

    def test_name_column_is_optional(self):
        result = parse_marks_csv(csv_file('email,c-score\nada@example.org,57\n'))
        self.assertEqual(result.c_scores, {'ada@example.org': 57})

    def test_missing_c_score_column_is_a_file_error(self):
        result = parse_marks_csv(csv_file('name,email\nAda Lovelace,ada@example.org\n'))
        self.assertEqual([problem.column for problem in result.file_errors], ['c-score'])
        self.assertEqual(result.c_scores, {})

    def test_file_that_is_not_utf8_is_a_file_error(self):
        text = self.HEADER + 'Zo\u00eb Smith,zoe@example.org,57\n'
        result = parse_marks_csv(io.BytesIO(text.encode('latin-1')))
        self.assertIn('could not be read', result.file_errors[0].message)

    def test_empty_c_score_is_a_bad_row(self):
        result = parse_marks_csv(csv_file(self.HEADER + 'Ada Lovelace,ada@example.org,\n'))
        self.assertEqual(result.c_scores, {})
        self.assertEqual(result.bad_rows[0].message, 'Row 2: c-score is empty.')

    def test_invalid_c_score_is_a_bad_row(self):
        for c_score in ['101', '-1', '55.5', 'abc']:
            with self.subTest(c_score=c_score):
                result = parse_marks_csv(csv_file(self.HEADER + f'Ada Lovelace,ada@example.org,{c_score}\n'))
                self.assertEqual(result.c_scores, {})
                self.assertEqual(len(result.bad_rows), 1)

    def test_invalid_email_is_a_bad_row(self):
        result = parse_marks_csv(csv_file(self.HEADER + 'Ada Lovelace,ada@,57\n'))
        self.assertEqual(result.c_scores, {})
        self.assertEqual(result.bad_rows[0].column, 'email')

    def test_same_email_with_the_same_mark_twice_keeps_the_mark(self):
        result = parse_marks_csv(csv_file(self.HEADER + 'Ada,ada@example.org,57\nAda,ada@example.org,57\n'))
        self.assertEqual(result.c_scores, {'ada@example.org': 57})

    def test_same_email_with_different_marks_uses_neither(self):
        result = parse_marks_csv(csv_file(self.HEADER + 'Ada,ada@example.org,57\nAda,ADA@example.org,90\n'))
        self.assertEqual(result.c_scores, {})
        self.assertIn('has a different c-score on row 2, so neither mark is used.', result.bad_rows[-1].message)

    def test_different_marks_for_one_student_do_not_affect_others(self):
        result = parse_marks_csv(csv_file(
            self.HEADER + 'Ada,ada@example.org,57\nAlan,alan@example.org,70\nAda,ada@example.org,90\n'
        ))
        self.assertEqual(result.c_scores, {'alan@example.org': 70})
