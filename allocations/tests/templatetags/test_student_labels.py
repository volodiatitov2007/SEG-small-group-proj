"""Tests of the filters in allocations/templatetags/student_labels.py."""

from django.template import Context, Template
from django.test import SimpleTestCase

from allocations.templatetags.student_labels import ethnicity_label, gender_label


class GenderLabelTestCase(SimpleTestCase):
    """Tests of showing a gender code as words."""

    def test_each_code_has_a_name(self):
        expected = {0: 'Not given', 1: 'Woman', 2: 'Man', 3: 'Other/Non-binary'}
        for code, name in expected.items():
            with self.subTest(code=code):
                self.assertEqual(gender_label(code), name)

    def test_no_gender_column_shows_a_dash(self):
        self.assertEqual(gender_label(None), '-')

    def test_unknown_code_shows_the_code(self):
        self.assertEqual(gender_label(9), '9')


class EthnicityLabelTestCase(SimpleTestCase):
    """Tests of showing an ethnicity code as words."""

    def test_each_code_has_a_name(self):
        expected = {
            0: 'Not given',
            1: 'Asian or Asian British',
            2: 'Black, Black British, Caribbean or African',
            3: 'Mixed or multiple ethnic groups',
            4: 'White',
            5: 'Other ethnic group',
        }
        for code, name in expected.items():
            with self.subTest(code=code):
                self.assertEqual(ethnicity_label(code), name)

    def test_no_ethnicity_column_shows_a_dash(self):
        self.assertEqual(ethnicity_label(None), '-')

    def test_unknown_code_shows_the_code(self):
        self.assertEqual(ethnicity_label(9), '9')


class LabelsInTemplatesTestCase(SimpleTestCase):
    """Tests that the filters can be loaded and used in a template."""

    def test_filters_work_in_a_template(self):
        template = Template('{% load student_labels %}{{ gender|gender_label }} / {{ ethnicity|ethnicity_label }}')
        self.assertEqual(template.render(Context({'gender': 1, 'ethnicity': 4})), 'Woman / White')
