from django.test import TestCase

from allocations.forms import PolicyForm
from allocations.models import Cohort, Policy, Project, Student
from allocations.policies import AttainmentSpreadRule, EthnicityRule, GenderRule, SameAttributeRule, TeamSizeRule
from allocations.tests.helpers import create_user


class PolicyFormTestCase(TestCase):
    """Tests of the form that creates and edits policies."""

    def setUp(self):
        self.project = Project.objects.create(name='SEG 2026', owner=create_user())
        self.data = {
            'name': 'Reference', 'min_size': 4, 'max_size': 5,
            'use_gender_rule': True, 'gender_priority': 2,
        }

    def form(self, policy=None, **changes):
        return PolicyForm({**self.data, **changes}, project=self.project, policy=policy)

    def test_valid_form(self):
        self.assertTrue(self.form().is_valid())

    def test_builds_team_size_and_gender_rules(self):
        form = self.form()
        form.is_valid()
        self.assertEqual(form.build_rules(), [TeamSizeRule(4, 5), GenderRule(priority=2)])

    def test_unticked_gender_rule_gives_only_team_size(self):
        form = self.form(use_gender_rule='')
        form.is_valid()
        self.assertEqual(form.build_rules(), [TeamSizeRule(4, 5)])

    def test_ticked_ethnicity_rule_is_added_with_its_priority(self):
        form = self.form(use_ethnicity_rule=True, ethnicity_priority=3)
        form.is_valid()
        self.assertEqual(form.build_rules(), [TeamSizeRule(4, 5), GenderRule(priority=2), EthnicityRule(priority=3)])

    def test_ethnicity_rule_is_not_used_unless_ticked(self):
        form = self.form()
        form.is_valid()
        self.assertNotIn(EthnicityRule(priority=2), form.build_rules())

    def test_same_attribute_rule_uses_the_latest_cohorts_extra_columns(self):
        Cohort.objects.create(
            project=self.project,
            original_filename='students.csv',
            columns=['first_name', 'last_name', 'email', 'gender', 'schedule', 'ambition'],
        )
        form = self.form(use_same_attribute_rule=True, same_attribute='schedule', same_attribute_priority=3)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.build_rules()[-1], SameAttributeRule('schedule', priority=3))
        self.assertEqual(list(form.fields['same_attribute'].choices), [
            ('', 'Select an attribute'), ('schedule', 'Schedule'), ('ambition', 'Ambition'),
        ])

    def test_same_attribute_rule_requires_a_selected_attribute(self):
        Cohort.objects.create(project=self.project, original_filename='students.csv', columns=['schedule'])
        form = self.form(use_same_attribute_rule=True)
        self.assertFalse(form.is_valid())
        self.assertIn('Choose an attribute for this rule.', form.errors['same_attribute'])

    def test_same_attribute_rule_is_disabled_when_latest_cohort_has_no_extra_columns(self):
        Cohort.objects.create(
            project=self.project,
            original_filename='students.csv',
            columns=['first_name', 'last_name', 'email', 'gender', 'ethnicity', 'c-score'],
        )
        form = PolicyForm(project=self.project)
        self.assertTrue(form.fields['use_same_attribute_rule'].disabled)
        self.assertEqual(list(form.fields['same_attribute'].choices), [
            ('', 'No extra attributes in the latest cohort'),
        ])

    def test_same_attribute_rule_is_saved_in_the_policy(self):
        Cohort.objects.create(project=self.project, original_filename='students.csv', columns=['schedule'])
        form = self.form(use_same_attribute_rule=True, same_attribute='schedule')
        self.assertTrue(form.is_valid(), form.errors)
        policy = form.save()
        self.assertEqual(policy.rules[-1], SameAttributeRule('schedule', priority=2).to_dict())

    def test_same_attribute_rule_is_restored_when_editing(self):
        Cohort.objects.create(project=self.project, original_filename='students.csv', columns=['schedule'])
        policy = Policy.objects.create(
            project=self.project, name='Existing',
            rules=[TeamSizeRule(4, 5).to_dict(), SameAttributeRule('schedule', priority=3).to_dict()],
        )
        form = PolicyForm(project=self.project, policy=policy)
        self.assertTrue(form.initial['use_same_attribute_rule'])
        self.assertEqual(form.initial['same_attribute'], 'schedule')
        self.assertEqual(form.initial['same_attribute_priority'], 3)

    def test_saved_attribute_stays_a_choice_when_the_latest_cohort_does_not_have_it(self):
        Cohort.objects.create(project=self.project, original_filename='students.csv', columns=['team_role'])
        policy = Policy.objects.create(
            project=self.project, name='Existing',
            rules=[TeamSizeRule(4, 5).to_dict(), SameAttributeRule('schedule', priority=3).to_dict()],
        )
        form = PolicyForm(project=self.project, policy=policy)
        choices = [value for value, label in form.fields['same_attribute'].choices]
        self.assertIn('team_role', choices)
        self.assertIn('schedule', choices)

    def test_save_creates_a_policy_with_saved_rules(self):
        form = self.form()
        form.is_valid()
        policy = form.save()
        self.assertEqual(policy.project, self.project)
        self.assertEqual(policy.name, 'Reference')
        self.assertEqual(policy.rules, [TeamSizeRule(4, 5).to_dict(), GenderRule(priority=2).to_dict()])

    def test_minimum_equal_to_maximum_is_allowed(self):
        self.assertTrue(self.form(min_size=4, max_size=4).is_valid())

    def test_maximum_smaller_than_minimum_is_rejected(self):
        form = self.form(min_size=5, max_size=4)
        self.assertFalse(form.is_valid())
        self.assertIn('The largest team size must be at least the smallest.', form.errors['max_size'])

    def test_minimum_below_one_is_rejected(self):
        self.assertIn('min_size', self.form(min_size=0).errors)

    def test_missing_team_size_is_rejected(self):
        self.assertIn('max_size', self.form(max_size='').errors)

    def test_name_must_not_be_blank(self):
        self.assertIn('name', self.form(name='').errors)

    def test_unknown_priority_is_rejected(self):
        self.assertIn('gender_priority', self.form(gender_priority=4).errors)

    def test_name_already_used_in_the_project_is_rejected_whatever_the_case(self):
        Policy.objects.create(project=self.project, name='Reference')
        form = self.form(name='reference')
        self.assertIn('This project already has a policy with this name.', form.errors['name'])

    def test_name_used_in_another_project_is_allowed(self):
        other_project = Project.objects.create(name='Other', owner=self.project.owner)
        Policy.objects.create(project=other_project, name='Reference')
        self.assertTrue(self.form().is_valid())


class PolicyFormEditTestCase(TestCase):
    """Tests of the form when it edits a saved policy."""

    def setUp(self):
        self.project = Project.objects.create(name='SEG 2026', owner=create_user())
        self.policy = Policy.objects.create(
            project=self.project, name='Reference',
            rules=[TeamSizeRule(3, 6).to_dict(), GenderRule(priority=3).to_dict()],
        )

    def test_fields_start_with_the_saved_rules(self):
        form = PolicyForm(project=self.project, policy=self.policy)
        self.assertEqual(form.initial, {
            'name': 'Reference', 'min_size': 3, 'max_size': 6, 'use_gender_rule': True, 'gender_priority': 3,
            'use_ethnicity_rule': False, 'use_attainment_rule': False, 'use_same_attribute_rule': False,
        })

    def test_gender_rule_starts_unticked_when_the_policy_has_none(self):
        self.policy.rules = [TeamSizeRule(4, 5).to_dict()]
        form = PolicyForm(project=self.project, policy=self.policy)
        self.assertFalse(form.initial['use_gender_rule'])

    def test_ethnicity_rule_starts_ticked_with_its_saved_priority(self):
        self.policy.rules = [TeamSizeRule(4, 5).to_dict(), EthnicityRule(priority=1).to_dict()]
        form = PolicyForm(project=self.project, policy=self.policy)
        self.assertTrue(form.initial['use_ethnicity_rule'])
        self.assertEqual(form.initial['ethnicity_priority'], 1)

    def test_unknown_saved_rule_is_listed_not_raised(self):
        self.policy.rules = [TeamSizeRule(4, 5).to_dict(), {'key': 'old_rule'}]
        form = PolicyForm(project=self.project, policy=self.policy)
        self.assertEqual(form.unreadable_rules, ['old_rule'])
        self.assertEqual(form.initial['min_size'], 4)

    def test_keeping_its_own_name_is_allowed(self):
        data = {'name': 'Reference', 'min_size': 4, 'max_size': 5, 'gender_priority': 1}
        self.assertTrue(PolicyForm(data, project=self.project, policy=self.policy).is_valid())

    def test_save_updates_the_policy_without_creating_another(self):
        data = {'name': 'Renamed', 'min_size': 4, 'max_size': 5, 'gender_priority': 1}
        form = PolicyForm(data, project=self.project, policy=self.policy)
        form.is_valid()
        form.save()
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.name, 'Renamed')
        self.assertEqual(self.policy.rules, [TeamSizeRule(4, 5).to_dict()])
        self.assertEqual(Policy.objects.count(), 1)


class PolicyFormCohortSizeTestCase(TestCase):
    """Tests that team sizes are checked against the project's latest cohort."""

    def setUp(self):
        self.project = Project.objects.create(name='SEG 2026', owner=create_user())
        self.data = {
            'name': 'Reference', 'min_size': 4, 'max_size': 5,
            'use_gender_rule': True, 'gender_priority': 1,
        }

    def add_cohort(self, filename, student_count):
        cohort = Cohort.objects.create(project=self.project, original_filename=filename)
        Student.objects.bulk_create(
            Student(
                cohort=cohort, first_name='Student', last_name=str(number), email=f's{number}@example.com',
            )
            for number in range(student_count)
        )
        return cohort

    def form(self, **changes):
        return PolicyForm({**self.data, **changes}, project=self.project)

    def test_sizes_the_latest_cohort_cannot_be_split_into_are_rejected(self):
        self.add_cohort('cohort.csv', 20)
        form = self.form(min_size=30, max_size=40)
        self.assertFalse(form.is_valid())
        self.assertIn(
            '20 students cannot be split into teams of 30-40. That is the latest cohort, cohort.csv.',
            form.errors['max_size'],
        )

    def test_sizes_that_fit_the_latest_cohort_are_allowed(self):
        self.add_cohort('cohort.csv', 20)
        self.assertTrue(self.form(min_size=4, max_size=5).is_valid())

    def test_only_the_latest_cohort_is_checked(self):
        self.add_cohort('old.csv', 7)
        self.add_cohort('new.csv', 20)
        self.assertTrue(self.form(min_size=4, max_size=5).is_valid())

    def test_any_sizes_are_allowed_before_a_cohort_is_uploaded(self):
        self.assertTrue(self.form(min_size=400, max_size=500).is_valid())

    def test_a_cohort_with_no_students_is_not_checked(self):
        self.add_cohort('empty.csv', 0)
        self.assertTrue(self.form(min_size=400, max_size=500).is_valid())


class PolicyFormAttainmentTestCase(TestCase):
    """Tests of the attainment spread rule in the policy form."""

    def setUp(self):
        self.project = Project.objects.create(name='SEG 2026', owner=create_user())
        self.data = {
            'name': 'Reference', 'min_size': 4, 'max_size': 5,
            'use_gender_rule': True, 'gender_priority': 1,
            'use_attainment_rule': True, 'attainment_priority': 2,
        }

    def form(self, policy=None, **changes):
        return PolicyForm({**self.data, **changes}, project=self.project, policy=policy)

    def add_cohort(self, filename, c_scores):
        cohort = Cohort.objects.create(project=self.project, original_filename=filename)
        Student.objects.bulk_create(
            Student(
                cohort=cohort, first_name='Student', last_name=str(number), email=f's{number}@example.com',
                c_score=c_score,
            )
            for number, c_score in enumerate(c_scores)
        )

    def test_ticked_attainment_rule_is_added_with_its_priority(self):
        form = self.form(attainment_priority=3)
        self.assertTrue(form.is_valid())
        self.assertEqual(
            form.build_rules(), [TeamSizeRule(4, 5), GenderRule(priority=1), AttainmentSpreadRule(priority=3)],
        )

    def test_unticked_attainment_rule_is_left_out(self):
        form = self.form(use_attainment_rule='')
        self.assertTrue(form.is_valid())
        self.assertEqual(form.build_rules(), [TeamSizeRule(4, 5), GenderRule(priority=1)])

    def test_attainment_rule_is_unticked_on_a_new_form(self):
        self.assertFalse(PolicyForm(project=self.project).fields['use_attainment_rule'].initial)

    def test_saved_attainment_rule_round_trips_through_the_policy(self):
        form = self.form()
        form.is_valid()
        policy = form.save()
        saved_rules = Policy.objects.get(pk=policy.pk).rules
        self.assertIn({'key': 'attainment', 'hard': False, 'priority': 2, 'max_range': 30}, saved_rules)

    def test_editing_starts_with_the_saved_attainment_rule(self):
        policy = Policy.objects.create(
            project=self.project, name='Reference',
            rules=[TeamSizeRule(4, 5).to_dict(), AttainmentSpreadRule(priority=3).to_dict()],
        )
        initial = PolicyForm(project=self.project, policy=policy).initial
        self.assertTrue(initial['use_attainment_rule'])
        self.assertEqual(initial['attainment_priority'], 3)

    def test_unknown_priority_is_rejected(self):
        self.assertFalse(self.form(attainment_priority=4).is_valid())

    def test_missing_priority_means_medium(self):
        form = self.form(attainment_priority='')
        self.assertTrue(form.is_valid())
        self.assertEqual(form.build_rules()[-1], AttainmentSpreadRule(priority=2))

    def test_attainment_rule_is_rejected_when_no_student_in_the_latest_cohort_has_a_c_score(self):
        self.add_cohort('cohort.csv', [None] * 8)
        form = self.form()
        self.assertFalse(form.is_valid())
        self.assertIn(
            'No student in the latest cohort, cohort.csv, has a c-score, '
            'so the attainment rule cannot be used.',
            form.errors['use_attainment_rule'],
        )

    def test_policy_without_the_attainment_rule_is_fine_when_nobody_has_a_c_score(self):
        self.add_cohort('cohort.csv', [None] * 8)
        self.assertTrue(self.form(use_attainment_rule='').is_valid())

    def test_attainment_rule_is_allowed_when_some_students_have_a_c_score(self):
        self.add_cohort('cohort.csv', [None, None, 55, None, None, None, None, None])
        self.assertTrue(self.form().is_valid())

    def test_only_the_latest_cohort_is_checked_for_c_scores(self):
        self.add_cohort('old.csv', [60] * 8)
        self.add_cohort('new.csv', [None] * 8)
        self.assertFalse(self.form().is_valid())

    def test_attainment_rule_is_allowed_before_a_cohort_is_uploaded(self):
        self.assertTrue(self.form().is_valid())

    def test_largest_mark_range_is_saved_with_the_attainment_rule(self):
        form = self.form(attainment_max_range=30)
        self.assertTrue(form.is_valid())
        self.assertEqual(form.build_rules()[-1], AttainmentSpreadRule(priority=2, max_range=30))

    def test_empty_largest_mark_range_means_the_default_30(self):
        form = self.form(attainment_max_range='')
        self.assertTrue(form.is_valid())
        self.assertEqual(form.build_rules()[-1].max_range, 30)

    def test_largest_mark_range_of_zero_is_kept_so_every_gap_is_flagged(self):
        form = self.form(attainment_max_range=0)
        self.assertTrue(form.is_valid())
        self.assertEqual(form.build_rules()[-1].max_range, 0)

    def test_largest_mark_range_starts_at_30_on_a_new_form(self):
        self.assertEqual(PolicyForm(project=self.project).fields['attainment_max_range'].initial, 30)

    def test_largest_mark_range_over_100_is_rejected(self):
        form = self.form(attainment_max_range=101)
        self.assertFalse(form.is_valid())
        self.assertIn('attainment_max_range', form.errors)

    def test_negative_largest_mark_range_is_rejected(self):
        self.assertFalse(self.form(attainment_max_range=-1).is_valid())

    def test_editing_starts_with_the_saved_largest_mark_range(self):
        policy = Policy.objects.create(
            project=self.project, name='Reference',
            rules=[TeamSizeRule(4, 5).to_dict(), AttainmentSpreadRule(max_range=25).to_dict()],
        )
        self.assertEqual(PolicyForm(project=self.project, policy=policy).initial['attainment_max_range'], 25)
