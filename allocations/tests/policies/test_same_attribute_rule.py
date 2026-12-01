from django.test import SimpleTestCase

from allocations.policies import SameAttributeRule, StudentView


def student(student_id, schedule):
    return StudentView(
        id=student_id,
        name=f'Student {student_id}',
        extra={'schedule': schedule} if schedule is not None else {},
    )


class SameAttributeRuleTestCase(SimpleTestCase):
    def setUp(self):
        self.rule = SameAttributeRule('schedule')
        self.students = [
            student(1, '1: Yes'),
            student(2, '1: Yes'),
            student(3, '2: No'),
            student(4, '2: No'),
            student(5, '3: Only once'),
        ]
        self.rule.prepare(self.students)

    def test_singleton_value_is_reported_when_another_student_shares_it_in_cohort(self):
        violations = self.rule.check_team('Team 1', [self.students[0], self.students[2]])
        self.assertEqual(len(violations), 1)
        self.assertEqual(violations[0].rule, 'same_attribute')
        self.assertEqual(violations[0].amount, 2)
        self.assertIn('schedule "1: Yes" (Student 1)', violations[0].message)
        self.assertIn('schedule "2: No" (Student 3)', violations[0].message)

    def test_matching_value_in_team_is_not_reported(self):
        self.assertEqual(self.rule.check_team('Team 1', self.students[:2]), [])

    def test_value_that_only_occurs_once_in_cohort_is_not_reported(self):
        self.assertEqual(self.rule.check_team('Team 1', [self.students[4]]), [])

    def test_missing_or_blank_values_are_ignored(self):
        students = [student(1, None), student(2, '  ')]
        self.rule.prepare(students)
        self.assertEqual(self.rule.check_team('Team 1', students), [])

    def test_attribute_name_must_not_be_blank(self):
        with self.assertRaisesMessage(ValueError, 'Choose an attribute for the same-attribute rule.'):
            SameAttributeRule('   ')
