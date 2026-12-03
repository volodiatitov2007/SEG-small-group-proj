import json

from django.test import SimpleTestCase

from allocations.allocator import OK, allocate
from allocations.policies import (
    AttainmentSpreadRule, GenderRule, StudentView, TeamSizeRule, describe_rules, rule_from_dict,
)
from allocations.policies.rules import MAN, WOMAN
from allocations.policies.evaluator import evaluate, soft_cost


def student(number, c_score, name=None):
    return StudentView(id=number, name=name or f'Student {number}', c_score=c_score)


def team(*c_scores):
    """Make one student per c-score, with ids 1, 2, 3..."""
    return [student(number, c_score) for number, c_score in enumerate(c_scores, start=1)]


class AttainmentSpreadRuleTestCase(SimpleTestCase):
    """Tests of AttainmentSpreadRule on single teams, with no limit so every gap counts."""

    def setUp(self):
        self.rule = AttainmentSpreadRule(max_range=0)

    def check(self, *c_scores):
        return self.rule.check_team('Team 1', team(*c_scores))

    def test_team_with_a_range_gives_one_violation_with_the_range_and_the_marks(self):
        [violation] = self.rule.check_team('Team 7', team(62, 64, 65, 70))
        self.assertEqual(violation.message, 'Team 7 has a mark range of 8 (62 to 70).')
        self.assertEqual(violation.team, 'Team 7')
        self.assertEqual(violation.rule, 'attainment')
        self.assertFalse(violation.hard)

    def test_amount_is_the_range_divided_by_ten(self):
        [violation] = self.check(52, 86)
        self.assertAlmostEqual(violation.amount, 3.4)

    def test_order_of_students_does_not_matter(self):
        [violation] = self.check(86, 52, 70)
        self.assertEqual(violation.message, 'Team 1 has a mark range of 34 (52 to 86).')

    def test_team_where_every_mark_is_equal_passes(self):
        self.assertEqual(self.check(60, 60, 60, 60), [])

    def test_range_is_over_the_present_marks_only(self):
        [violation] = self.check(None, 50, None, 70)
        self.assertEqual(violation.message, 'Team 1 has a mark range of 20 (50 to 70).')
        self.assertAlmostEqual(violation.amount, 2)

    def test_team_with_one_present_mark_is_not_flagged(self):
        self.assertEqual(self.check(None, 90, None, None), [])

    def test_team_where_every_mark_is_none_is_not_flagged(self):
        self.assertEqual(self.check(None, None, None, None), [])

    def test_empty_team_is_not_flagged(self):
        self.assertEqual(self.check(), [])

    def test_zero_is_a_real_mark_not_a_missing_one(self):
        [violation] = self.check(0, 30)
        self.assertEqual(violation.message, 'Team 1 has a mark range of 30 (0 to 30).')

    def test_widest_possible_range(self):
        [violation] = self.check(0, 100)
        self.assertAlmostEqual(violation.amount, 10)

    def test_check_allocation_reports_only_teams_with_a_range(self):
        teams = {'Team 1': team(50, 50), 'Team 2': team(10, 30), 'Team 3': team(None, 80)}
        violations = self.rule.check_allocation(teams)
        self.assertEqual([violation.team for violation in violations], ['Team 2'])


class AttainmentSpreadPriorityTestCase(SimpleTestCase):
    """Tests that priority weights a wide team like every other soft rule."""

    def test_priority_one_costs_more_than_priority_three_for_the_same_range(self):
        teams = {'Team 1': team(40, 60)}
        high = soft_cost([AttainmentSpreadRule(priority=1, max_range=0)], teams)
        low = soft_cost([AttainmentSpreadRule(priority=3, max_range=0)], teams)
        self.assertGreater(high, low)
        self.assertAlmostEqual(high, 2 * 100)
        self.assertAlmostEqual(low, 2 * 1)

    def test_lone_student_under_a_higher_priority_gender_rule_costs_more_than_a_usual_range(self):
        lone_woman = [
            StudentView(id=1, name='Ada', gender=WOMAN), StudentView(id=2, name='Bob', gender=MAN),
            StudentView(id=3, name='Cal', gender=MAN), StudentView(id=4, name='Dan', gender=MAN),
        ]
        gender_cost = soft_cost([GenderRule(priority=1)], {'Team 1': lone_woman})
        for priority in (2, 3):
            range_cost = soft_cost([AttainmentSpreadRule(priority=priority)], {'Team 1': team(40, 70)})
            self.assertLess(range_cost, gender_cost)

    def test_wider_team_costs_more_at_the_same_priority(self):
        rule = AttainmentSpreadRule()
        self.assertGreater(soft_cost([rule], {'Team 1': team(40, 80)}), soft_cost([rule], {'Team 1': team(40, 60)}))


class AttainmentSpreadRuleSettingsTestCase(SimpleTestCase):
    """Tests of how AttainmentSpreadRule is set up, saved and described."""

    def test_rule_is_soft_with_medium_priority_by_default(self):
        rule = AttainmentSpreadRule()
        self.assertFalse(rule.hard)
        self.assertEqual(rule.priority, 2)

    def test_rule_cannot_be_hard(self):
        with self.assertRaisesMessage(ValueError, 'The attainment spread rule can only be soft.'):
            AttainmentSpreadRule(hard=True)

    def test_priority_must_be_one_two_or_three(self):
        with self.assertRaises(ValueError):
            AttainmentSpreadRule(priority=4)

    def test_to_dict_includes_the_largest_mark_range(self):
        self.assertEqual(
            AttainmentSpreadRule(priority=3, max_range=30).to_dict(),
            {'key': 'attainment', 'hard': False, 'priority': 3, 'max_range': 30},
        )

    def test_rule_is_limited_to_a_mark_range_of_30_by_default(self):
        self.assertEqual(AttainmentSpreadRule().max_range, 30)

    def test_rule_saved_before_the_largest_mark_range_existed_loads_with_the_default_30(self):
        rule = rule_from_dict({'key': 'attainment', 'hard': False, 'priority': 2})
        self.assertEqual(rule.max_range, 30)

    def test_largest_mark_range_must_be_from_0_to_100(self):
        for max_range in (-1, 101):
            with self.assertRaisesMessage(ValueError, 'The largest mark range must be from 0 to 100.'):
                AttainmentSpreadRule(max_range=max_range)

    def test_describe_names_the_largest_mark_range(self):
        self.assertEqual(
            AttainmentSpreadRule(max_range=30).describe(),
            'Attainment spread, mark range up to 30 (soft, priority 2)',
        )

    def test_round_trip_through_json_gives_equal_rule(self):
        rule = AttainmentSpreadRule(priority=1)
        restored = rule_from_dict(json.loads(json.dumps(rule.to_dict())))
        self.assertEqual(restored, rule)
        self.assertIsInstance(restored, AttainmentSpreadRule)

    def test_saved_hard_attainment_rule_cannot_be_read(self):
        with self.assertRaises(ValueError):
            rule_from_dict({'key': 'attainment', 'hard': True, 'priority': 2})

    def test_describe_names_the_rule_and_its_priority(self):
        self.assertEqual(AttainmentSpreadRule(max_range=0).describe(), 'Attainment spread (soft, priority 2)')
        self.assertEqual(
            describe_rules([AttainmentSpreadRule().to_dict()]),
            ['Attainment spread, mark range up to 30 (soft, priority 2)'],
        )


class AttainmentSpreadAllocationTestCase(SimpleTestCase):
    """Tests that the allocator uses AttainmentSpreadRule to group close marks together."""

    def test_allocator_puts_close_marks_in_the_same_team(self):
        students = team(10, 90, 12, 88, 14, 86, 16, 84)
        rules = [TeamSizeRule(4, 4), AttainmentSpreadRule()]
        result = allocate(students, rules, seed=0, max_steps=500)
        self.assertEqual(result.status, OK)
        groups = sorted(sorted(member.c_score for member in members) for members in result.teams.values())
        self.assertEqual(groups, [[10, 12, 14, 16], [84, 86, 88, 90]])

    def test_students_with_no_mark_never_make_the_allocation_fail(self):
        students = team(None, None, None, None, 50, None, None, None)
        rules = [TeamSizeRule(4, 4), AttainmentSpreadRule()]
        result = allocate(students, rules, seed=0, max_steps=200)
        self.assertEqual(result.status, OK)
        self.assertEqual(evaluate([AttainmentSpreadRule()], result.teams), [])

    def test_three_hundred_students_with_size_and_attainment_finish_well_under_thirty_seconds(self):
        students = [student(number, number % 101) for number in range(1, 301)]
        rules = [TeamSizeRule(4, 5), AttainmentSpreadRule()]
        result = allocate(students, rules)
        self.assertEqual(result.status, OK)
        self.assertLess(result.duration_seconds, 30)


class AttainmentSpreadLimitTestCase(SimpleTestCase):
    """Tests of AttainmentSpreadRule when staff set the largest mark range."""

    def setUp(self):
        self.rule = AttainmentSpreadRule(max_range=30)

    def check(self, *c_scores):
        return self.rule.check_team('Team 1', team(*c_scores))

    def test_team_under_the_limit_is_not_flagged(self):
        self.assertEqual(self.check(40, 55, 60), [])

    def test_team_exactly_at_the_limit_is_not_flagged(self):
        self.assertEqual(self.check(40, 70), [])

    def test_team_over_the_limit_is_flagged_with_the_limit_in_the_message(self):
        [violation] = self.check(40, 52, 82)
        self.assertEqual(violation.message, 'Team 1 has a mark range of 42 (40 to 82), over the limit of 30.')

    def test_amount_is_the_part_over_the_limit_divided_by_ten(self):
        [violation] = self.check(40, 82)
        self.assertAlmostEqual(violation.amount, 1.2)

    def test_students_with_no_c_score_are_still_skipped(self):
        self.assertEqual(self.check(None, 10, None, 35), [])

    def test_allocator_finds_teams_all_under_the_limit_when_it_can(self):
        students = team(10, 90, 12, 88, 14, 86, 16, 84)
        rules = [TeamSizeRule(4, 4), AttainmentSpreadRule(max_range=10)]
        result = allocate(students, rules, seed=0, max_steps=500)
        self.assertEqual(result.status, OK)
        self.assertEqual(evaluate(rules, result.teams), [])
