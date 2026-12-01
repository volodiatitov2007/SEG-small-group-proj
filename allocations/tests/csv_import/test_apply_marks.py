"""Tests of apply_marks in allocations/csv_import.py."""

import io

from django.test import SimpleTestCase

from allocations.csv_import import MarksResult, apply_marks, parse_cohort_csv


def registrations(text):
    """Read registrations CSV text, as if the file had been uploaded."""
    return parse_cohort_csv(io.BytesIO(text.encode('utf-8')))


class ApplyMarksTestCase(SimpleTestCase):
    """Tests of matching a marks file to the students of a registrations file."""

    def setUp(self):
        self.result = registrations(
            'first_name,last_name,email\n'
            'Ada,Lovelace,ada@example.org\n'
            'Alan,Turing,alan@example.org\n'
        )

    def test_c_scores_are_matched_by_email(self):
        apply_marks(self.result, MarksResult(c_scores={'ada@example.org': 57, 'alan@example.org': 80}))
        self.assertEqual([row['c_score'] for row in self.result.rows], [57, 80])
        self.assertEqual(self.result.missing_c_scores, [])
        self.assertEqual(self.result.marks_only, [])

    def test_registered_student_without_a_mark_is_listed(self):
        apply_marks(self.result, MarksResult(c_scores={'ada@example.org': 57}))
        self.assertIsNone(self.result.rows[1]['c_score'])
        self.assertEqual(self.result.missing_c_scores, ['Alan Turing (alan@example.org)'])

    def test_mark_for_a_student_who_is_not_registered_is_listed_and_not_imported(self):
        marks = MarksResult(c_scores={'ada@example.org': 57, 'alan@example.org': 80, 'bob@example.org': 40})
        apply_marks(self.result, marks)
        self.assertEqual(self.result.marks_only, ['bob@example.org'])
        self.assertEqual(len(self.result.rows), 2)

    def test_marks_file_replaces_a_c_score_from_the_registrations_file(self):
        result = registrations('first_name,last_name,email,c-score\nAda,Lovelace,ada@example.org,10\n')
        apply_marks(result, MarksResult(c_scores={'ada@example.org': 57}))
        self.assertEqual(result.rows[0]['c_score'], 57)

    def test_c_score_from_the_registrations_file_is_kept_when_marks_has_none(self):
        result = registrations('first_name,last_name,email,c-score\nAda,Lovelace,ada@example.org,10\n')
        apply_marks(result, MarksResult())
        self.assertEqual(result.rows[0]['c_score'], 10)
        self.assertEqual(result.missing_c_scores, [])
