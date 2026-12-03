"""Tests of the Student model."""

from django.db import IntegrityError
from django.test import TestCase

from allocations.models import Cohort, Project, Student
from allocations.tests.helpers import create_user


class StudentModelTestCase(TestCase):
    """Tests of the Student model."""

    def setUp(self):
        project = Project.objects.create(name='SEG 2026', owner=create_user())
        self.cohort = Cohort.objects.create(project=project, original_filename='cohort.csv')
        self.other_cohort = Cohort.objects.create(project=project, original_filename='other.csv')

    def create_student(self, cohort=None, first_name='Ada', last_name='Lovelace', email='ada@example.org'):
        return Student.objects.create(
            cohort=cohort or self.cohort, first_name=first_name, last_name=last_name, email=email,
        )

    def test_string_is_the_full_name(self):
        self.assertEqual(str(self.create_student()), 'Ada Lovelace')

    def test_optional_fields_start_empty(self):
        student = self.create_student()
        self.assertIsNone(student.gender)
        self.assertIsNone(student.ethnicity)
        self.assertIsNone(student.c_score)
        self.assertEqual(student.extra, {})

    def test_same_email_twice_in_one_cohort_is_refused(self):
        self.create_student()
        with self.assertRaises(IntegrityError):
            self.create_student(first_name='Ann')

    def test_same_email_in_another_cohort_is_allowed(self):
        self.create_student()
        self.create_student(cohort=self.other_cohort)
        self.assertEqual(Student.objects.count(), 2)

    def test_students_are_ordered_by_last_name_then_first_name(self):
        self.create_student(first_name='Grace', last_name='Hopper', email='grace@example.org')
        self.create_student(first_name='Alan', last_name='Turing', email='alan@example.org')
        self.create_student(first_name='Ada', last_name='Hopper', email='ada.hopper@example.org')
        names = [str(student) for student in Student.objects.all()]
        self.assertEqual(names, ['Ada Hopper', 'Grace Hopper', 'Alan Turing'])
