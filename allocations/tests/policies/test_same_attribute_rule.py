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

    def test_mixed_team_is_penalised_by_distinct_nonblank_values_minus_one(self):
        members = [student(1, 'A'), student(2, 'A'), student(3, 'B'), student(4, 'B')]
        violations = self.rule.check_team('Team 1', members)
        self.assertEqual(len(violations), 1)
        self.assertEqual(violations[0].rule, 'same_attribute')
        self.assertEqual(violations[0].amount, 1)
        self.assertIn('2 different schedule values', violations[0].message)
        self.assertIn('all students in the team should have the same value', violations[0].message)

    def test_all_same_values_are_not_penalised(self):
        members = [student(1, 'A'), student(2, 'A'), student(3, 'A'), student(4, 'A')]
        self.assertEqual(self.rule.check_team('Team 1', members), [])

    def test_team_of_one_is_not_penalised(self):
        self.assertEqual(self.rule.check_team('Team 1', [student(1, 'A')]), [])

    def test_penalty_is_distinct_value_count_minus_one(self):
        members = [student(1, 'A'), student(2, 'B'), student(3, 'C'), student(4, 'D')]
        violation = self.rule.check_team('Team 1', members)[0]
        self.assertEqual(violation.amount, 3)

    def test_missing_or_blank_values_are_ignored(self):
        members = [student(1, 'A'), student(2, ' '), student(3, None)]
        self.assertEqual(self.rule.check_team('Team 1', members), [])

    def test_attribute_name_must_not_be_blank(self):
        with self.assertRaisesMessage(ValueError, 'Choose an attribute for the same-attribute rule.'):
            SameAttributeRule('   ')

    def test_label_names_the_attribute_in_words(self):
        self.assertEqual(SameAttributeRule('team_role').label, 'Same attribute: Team role')
