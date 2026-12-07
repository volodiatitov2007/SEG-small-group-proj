"""Tests of the helpers that turn saved policies and violations into text for the results pages."""
from django.test import SimpleTestCase

from allocations.views.results_views import _policy_lines, _violation_groups


class PolicyLinesTestCase(SimpleTestCase):
    """Tests of how a run's saved policy is described on the results pages."""

    def test_saved_rules_are_described_with_their_details(self):
        snapshot = [{'key': 'gender', 'hard': False, 'priority': 1}]
        self.assertEqual(_policy_lines(snapshot), ['Gender (soft, high priority)'])

    def test_rule_with_its_details_under_params_is_described(self):
        snapshot = [{'key': 'team_size', 'params': {'min_size': 4, 'max_size': 5}, 'hard': True}]
        self.assertEqual(_policy_lines(snapshot), ['Team size: Min size 4, Max size 5 (hard)'])

    def test_rule_that_is_not_a_dict_is_shown_as_text(self):
        self.assertEqual(_policy_lines(['Teams of 4 to 5']), ['Teams of 4 to 5'])

    def test_snapshot_that_is_only_text_is_shown_as_one_line(self):
        self.assertEqual(_policy_lines('Reference policy'), ['Reference policy'])

    def test_empty_snapshot_gives_no_lines(self):
        self.assertEqual(_policy_lines(None), [])
        self.assertEqual(_policy_lines(''), [])


class ViolationGroupsTestCase(SimpleTestCase):
    """Tests of how unmet rules are grouped on the results page."""

    def test_violation_without_a_priority_has_no_priority_in_its_label(self):
        groups = _violation_groups([{'rule': 'team_size', 'hard': True, 'team': 'Team 1'}])
        self.assertEqual([group['label'] for group in groups], ['Team size (hard)'])

    def test_violation_with_a_priority_has_it_in_its_label(self):
        groups = _violation_groups([{'rule': 'gender', 'hard': False, 'priority': 2, 'team': 'Team 1'}])
        self.assertEqual([group['label'] for group in groups], ['Gender (soft) - Medium priority'])
