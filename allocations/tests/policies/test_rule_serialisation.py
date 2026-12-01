import json

from django.test import SimpleTestCase

from allocations.policies import RULES, Rule, SameAttributeRule, TeamSizeRule, rule_from_dict


class RuleSerialisationTestCase(SimpleTestCase):
    """Rules survive a round trip through JSON, so allocation runs can snapshot them."""

    def test_team_size_rule_to_dict(self):
        rule = TeamSizeRule(4, 5, hard=False, priority=2)
        self.assertEqual(
            rule.to_dict(),
            {'key': 'team_size', 'hard': False, 'priority': 2, 'min_size': 4, 'max_size': 5},
        )

    def test_same_attribute_rule_to_dict(self):
        rule = SameAttributeRule('schedule', hard=False, priority=2)
        self.assertEqual(rule.to_dict(), {
            'key': 'same_attribute', 'hard': False, 'priority': 2, 'attribute': 'schedule',
        })

    def test_same_attribute_rule_round_trips_through_json(self):
        rule = SameAttributeRule('schedule', priority=3)
        restored = rule_from_dict(json.loads(json.dumps(rule.to_dict())))
        self.assertEqual(restored, rule)
        self.assertIsInstance(restored, SameAttributeRule)

    def test_round_trip_through_json_gives_equal_rule(self):
        rule = TeamSizeRule(3, 6, hard=True, priority=1)
        restored = rule_from_dict(json.loads(json.dumps(rule.to_dict())))
        self.assertEqual(restored, rule)
        self.assertIsInstance(restored, TeamSizeRule)

    def test_rules_with_different_settings_are_not_equal(self):
        self.assertNotEqual(TeamSizeRule(4, 5), TeamSizeRule(4, 6))

    def test_registry_contains_team_size(self):
        self.assertIs(RULES['team_size'], TeamSizeRule)

    def test_registry_contains_same_attribute(self):
        self.assertIs(RULES['same_attribute'], SameAttributeRule)

    def test_unknown_key_is_rejected_with_a_clear_message(self):
        message = "Unknown rule 'nonsense'. Known rules: attainment, ethnicity, gender, same_attribute, team_size."
        with self.assertRaisesMessage(ValueError, message):
            rule_from_dict({'key': 'nonsense'})

    def test_missing_key_is_rejected(self):
        with self.assertRaisesMessage(ValueError, "Unknown rule 'None'."):
            rule_from_dict({'hard': True})


class BaseRuleTestCase(SimpleTestCase):
    """Tests of the behaviour every rule inherits from Rule."""

    def test_base_rule_has_no_parameters(self):
        self.assertEqual(Rule(hard=True).to_dict(), {'key': 'base', 'hard': True, 'priority': 1})

    def test_base_rule_cannot_check_teams(self):
        with self.assertRaises(NotImplementedError):
            Rule(hard=True).check_team('Team 1', [])

    def test_repr_shows_settings(self):
        self.assertIn("'min_size': 4", repr(TeamSizeRule(4, 5)))
