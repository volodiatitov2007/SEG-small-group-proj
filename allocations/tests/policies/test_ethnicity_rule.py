from django.test import SimpleTestCase

from allocations.allocator import OK, allocate
from allocations.policies import EthnicityRule, StudentView, TeamSizeRule, rule_from_dict
from allocations.policies.evaluator import is_valid

ASIAN, BLACK, MIXED, WHITE, OTHER, NOT_GIVEN = 1, 2, 3, 4, 5, 0


def student(number, ethnicity, name=None):
    return StudentView(id=number, name=name or f'Student {number}', ethnicity=ethnicity)


def cohort(*ethnicities):
    """Make one student per ethnicity code, with ids 1, 2, 3..."""
    return [student(number, ethnicity) for number, ethnicity in enumerate(ethnicities, start=1)]


class EthnicityRuleTestCase(SimpleTestCase):
    """Tests of EthnicityRule on single teams, in a cohort with at least two of each ethnicity."""

    def setUp(self):
        self.rule = EthnicityRule()
        self.rule.prepare(cohort(ASIAN, ASIAN, BLACK, BLACK, MIXED, MIXED, WHITE, WHITE, OTHER, OTHER, NOT_GIVEN))

    def check(self, *ethnicities):
        return self.rule.check_team('Team 1', cohort(*ethnicities))

    def test_two_of_each_ethnicity_pass(self):
        self.assertEqual(self.check(ASIAN, ASIAN, WHITE, WHITE), [])

    def test_team_of_one_ethnicity_passes(self):
        self.assertEqual(self.check(BLACK, BLACK, BLACK, BLACK), [])

    def test_only_student_of_an_ethnicity_is_flagged_with_their_name(self):
        team = [student(1, ASIAN, 'Priya Shah'), student(2, WHITE), student(3, WHITE), student(4, WHITE)]
        [violation] = self.rule.check_team('Team 3', team)
        self.assertEqual(violation.message, 'Team 3 has only one Asian or Asian British student (Priya Shah).')
        self.assertEqual(violation.team, 'Team 3')
        self.assertEqual(violation.amount, 1)

    def test_team_of_four_with_three_and_one_flags_the_one(self):
        [violation] = self.check(WHITE, WHITE, WHITE, BLACK)
        self.assertIn('only one Black, Black British, Caribbean or African student (Student 4)', violation.message)

    def test_two_lone_students_give_one_violation_with_amount_two(self):
        [violation] = self.check(MIXED, OTHER, WHITE, WHITE)
        self.assertEqual(violation.amount, 2)
        self.assertIn('Student 1', violation.message)
        self.assertIn('Student 2', violation.message)

    def test_not_given_ethnicity_is_never_flagged(self):
        self.assertEqual(self.check(NOT_GIVEN, WHITE, WHITE, WHITE), [])

    def test_missing_ethnicity_column_is_never_flagged(self):
        self.assertEqual(self.check(None, WHITE, WHITE, WHITE), [])

    def test_team_where_everyone_is_not_given_passes(self):
        self.assertEqual(self.check(NOT_GIVEN, NOT_GIVEN, None, None), [])

    def test_unknown_ethnicity_does_not_count_as_company(self):
        [violation] = self.check(ASIAN, NOT_GIVEN, NOT_GIVEN, None)
        self.assertEqual(violation.amount, 1)


class EthnicityRuleCohortTestCase(SimpleTestCase):
    """Tests of how the whole cohort decides who can be flagged."""

    def test_only_student_of_an_ethnicity_in_the_cohort_is_not_flagged(self):
        rule = EthnicityRule()
        rule.prepare(cohort(OTHER, WHITE, WHITE, WHITE))
        self.assertEqual(rule.check_team('Team 1', cohort(OTHER, WHITE, WHITE, WHITE)), [])

    def test_without_prepare_a_lone_student_is_flagged(self):
        self.assertEqual(len(EthnicityRule().check_team('Team 1', cohort(OTHER, WHITE, WHITE))), 1)

    def test_prepare_ignores_unknown_ethnicities(self):
        rule = EthnicityRule()
        rule.prepare(cohort(NOT_GIVEN, NOT_GIVEN, None, WHITE))
        self.assertEqual(rule.check_team('Team 1', cohort(WHITE, NOT_GIVEN, None)), [])


class EthnicityRuleSettingsTestCase(SimpleTestCase):
    """Tests of the rule's settings and how it is saved."""

    def test_is_soft_by_default(self):
        self.assertFalse(EthnicityRule().hard)

    def test_violation_carries_rule_settings(self):
        [violation] = EthnicityRule(hard=True, priority=2).check_team('Team 1', cohort(ASIAN, WHITE, WHITE))
        self.assertEqual(violation.rule, 'ethnicity')
        self.assertTrue(violation.hard)
        self.assertEqual(violation.priority, 2)

    def test_to_dict(self):
        self.assertEqual(EthnicityRule(priority=2).to_dict(), {'key': 'ethnicity', 'hard': False, 'priority': 2})

    def test_round_trip_through_rule_from_dict_gives_equal_rule(self):
        rule = EthnicityRule(hard=True, priority=3)
        restored = rule_from_dict(rule.to_dict())
        self.assertEqual(restored.to_dict(), rule.to_dict())

    def test_describe(self):
        self.assertEqual(EthnicityRule(priority=2).describe(), 'Ethnicity (soft, priority 2)')


class EthnicityRuleWithAllocatorTestCase(SimpleTestCase):
    """A hard ethnicity rule must not make an ordinary cohort impossible."""

    def allocate(self, students):
        rules = [TeamSizeRule(4, 5), EthnicityRule(hard=True)]
        result = allocate(students, rules, time_limit=5.0, seed=0)
        self.assertEqual(result.status, OK, result.message)
        self.assertTrue(is_valid(rules, result.teams))

    def test_one_student_of_an_ethnicity_can_still_be_allocated(self):
        self.allocate(cohort(OTHER, WHITE, WHITE, WHITE, WHITE, WHITE, WHITE, WHITE, WHITE))

    def test_two_students_of_an_ethnicity_are_placed_together(self):
        self.allocate(cohort(ASIAN, ASIAN, WHITE, WHITE, WHITE, WHITE, WHITE, WHITE, WHITE))

    def test_mixed_cohort_with_unknowns_can_be_allocated(self):
        self.allocate(cohort(ASIAN, ASIAN, BLACK, BLACK, BLACK, WHITE, WHITE, NOT_GIVEN, None))
