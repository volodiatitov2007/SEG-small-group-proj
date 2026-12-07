from django import forms
from django.contrib.auth.forms import (
    AuthenticationForm,
    PasswordChangeForm,
    SetPasswordMixin,
    UserCreationForm,
)

from .csv_import import CODED_COLUMNS, C_SCORE_COLUMN, REQUIRED_COLUMNS
from .models import Project, User
from .policies import AttainmentSpreadRule, EthnicityRule, GenderRule, SameAttributeRule, TeamSizeRule, rule_from_dict
from .policies.evaluator import team_size_problem


class BootstrapFormMixin:
    """Add Bootstrap's CSS classes to the input widgets of a form."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs['class'] = 'form-check-input'
            else:
                field.widget.attrs['class'] = 'form-control'


PRIORITY_CHOICES = [(1, '1 (high)'), (2, '2 (medium)'), (3, '3 (low)')]
MAX_UPLOAD_MEGABYTES = 1


class PolicyForm(BootstrapFormMixin, forms.Form):
    """Form to create or edit a policy with team size and optional attribute rules."""

    name = forms.CharField(max_length=100)
    min_size = forms.IntegerField(label='Smallest team size', min_value=1, initial=4)
    max_size = forms.IntegerField(label='Largest team size', min_value=1, initial=5)
    use_gender_rule = forms.BooleanField(
        label='Use the gender representation rule',
        required=False,
        initial=True,
        help_text='Avoid a student being the only one of their disclosed gender in a team.',
    )
    gender_priority = forms.TypedChoiceField(
        label='Gender rule priority', choices=PRIORITY_CHOICES, coerce=int, initial=1,
    )
    use_ethnicity_rule = forms.BooleanField(
        label='Use the ethnicity rule',
        required=False,
        help_text='Avoid a student being the only one of their disclosed ethnicity in a team.',
    )
    ethnicity_priority = forms.TypedChoiceField(
        label='Ethnicity rule priority', choices=PRIORITY_CHOICES, coerce=int, initial=2, required=False, empty_value=2,
    )
    use_attainment_rule = forms.BooleanField(
        label='Use the attainment spread rule',
        required=False,
        help_text='Keep the gap between the highest and lowest c-score in each team small. '
                  'Students with no c-score are skipped.',
    )
    attainment_priority = forms.TypedChoiceField(
        label='Attainment rule priority', choices=PRIORITY_CHOICES, coerce=int, initial=2,
        required=False, empty_value=2,
    )
    attainment_max_range = forms.IntegerField(
        label='Largest mark range before a team is flagged',
        min_value=0,
        max_value=100,
        initial=30,
        required=False,
        help_text='Only teams whose gap between highest and lowest c-score is over this are shown as unmet. '
                  'Leave it empty for 30; 0 flags every team with any gap.',
    )
    use_same_attribute_rule = forms.BooleanField(
        label='Use the same-attribute rule',
        required=False,
        help_text='Prefer teams where every student has the same value.',
    )
    same_attribute = forms.ChoiceField(label='Attribute', required=False)
    same_attribute_priority = forms.TypedChoiceField(
        label='Same-attribute rule priority', choices=PRIORITY_CHOICES, coerce=int, initial=2,
        required=False, empty_value=2,
    )

    FIXED_COLUMNS = set(REQUIRED_COLUMNS) | set(CODED_COLUMNS) | {C_SCORE_COLUMN}

    def __init__(self, *args, project, policy=None, **kwargs):
        self.project = project
        self.policy = policy
        self.unreadable_rules = []
        same_attribute_choices = self._same_attribute_choices()
        if policy is not None and 'initial' not in kwargs:
            kwargs['initial'] = self._initial_from(policy)
        super().__init__(*args, **kwargs)
        self.fields['same_attribute'].choices = same_attribute_choices
        if not same_attribute_choices:
            self.fields['same_attribute'].choices = [('', 'No extra attributes in the latest cohort')]
            self.fields['use_same_attribute_rule'].disabled = True
            self.fields['use_same_attribute_rule'].help_text = 'Upload a cohort with an extra attribute column to use this rule.'

    def _initial_from(self, policy):
        """Fill the fields from a saved policy, noting any stored rule that cannot be read."""
        initial = {
            'name': policy.name, 'use_gender_rule': False, 'use_ethnicity_rule': False,
            'use_attainment_rule': False,
            'use_same_attribute_rule': False,
        }
        for data in policy.rules:
            try:
                rule = rule_from_dict(data)
            except (ValueError, TypeError, AttributeError):
                self.unreadable_rules.append(data.get('key') if isinstance(data, dict) else str(data))
                continue
            if isinstance(rule, TeamSizeRule):
                initial.update(min_size=rule.min_size, max_size=rule.max_size)
            elif isinstance(rule, GenderRule):
                initial.update(use_gender_rule=True, gender_priority=rule.priority)
            elif isinstance(rule, EthnicityRule):
                initial.update(use_ethnicity_rule=True, ethnicity_priority=rule.priority)
            elif isinstance(rule, AttainmentSpreadRule):
                initial.update(
                    use_attainment_rule=True,
                    attainment_priority=rule.priority,
                    attainment_max_range=rule.max_range,
                )
            elif isinstance(rule, SameAttributeRule):
                initial.update(
                    use_same_attribute_rule=True,
                    same_attribute=rule.attribute,
                    same_attribute_priority=rule.priority,
                )
        return initial

    def _same_attribute_choices(self):
        """Offer imported extra columns, retaining a saved selection while editing a policy."""
        cohort = self.project.cohorts.order_by('-uploaded_at', '-pk').first()
        attributes = []
        if cohort is not None:
            attributes = [
                column for column in cohort.columns
                if column not in self.FIXED_COLUMNS
            ]
        if self.policy is not None:
            for data in self.policy.rules:
                try:
                    rule = rule_from_dict(data)
                except (ValueError, TypeError, AttributeError):
                    continue
                if isinstance(rule, SameAttributeRule) and rule.attribute not in attributes:
                    attributes.append(rule.attribute)
        if not attributes:
            return []
        return [('', 'Select an attribute')] + [
            (attribute, attribute.replace('_', ' ').capitalize())
            for attribute in attributes
        ]

    def clean_name(self):
        name = self.cleaned_data['name']
        others = self.project.policies.filter(name__iexact=name)
        if self.policy is not None:
            others = others.exclude(pk=self.policy.pk)
        if others.exists():
            raise forms.ValidationError('This project already has a policy with this name.')
        return name

    def clean(self):
        cleaned_data = super().clean()
        min_size, max_size = cleaned_data.get('min_size'), cleaned_data.get('max_size')
        if min_size is not None and max_size is not None:
            if max_size < min_size:
                self.add_error('max_size', 'The largest team size must be at least the smallest.')
            else:
                problem = self._latest_cohort_problem(min_size, max_size)
                if problem:
                    self.add_error('max_size', problem)
        if cleaned_data.get('use_attainment_rule'):
            problem = self._attainment_problem()
            if problem:
                self.add_error('use_attainment_rule', problem)
        if cleaned_data.get('use_same_attribute_rule') and not cleaned_data.get('same_attribute'):
            self.add_error('same_attribute', 'Choose an attribute for this rule.')
        return cleaned_data

    def _latest_cohort(self):
        return self.project.cohorts.order_by('-uploaded_at', '-pk').first()

    def _attainment_problem(self):
        """Explain why the attainment rule cannot be used on the latest cohort, or return None."""
        cohort = self._latest_cohort()
        if cohort is None or not cohort.students.exists():
            return None
        if cohort.students.filter(c_score__isnull=False).exists():
            return None
        return (f'No student in the latest cohort, {cohort.original_filename}, has a c-score, '
                'so the attainment rule cannot be used.')

    def _latest_cohort_problem(self, min_size, max_size):
        """Explain why the latest cohort cannot be split into teams of this size, or return None."""
        cohort = self._latest_cohort()
        if cohort is None:
            return None
        student_count = cohort.students.count()
        if student_count == 0:
            return None
        problem = team_size_problem(student_count, min_size, max_size)
        if problem is None:
            return None
        return f'{problem} That is the latest cohort, {cohort.original_filename}.'

    def build_rules(self):
        """Return the rules chosen in the form. Call only after is_valid()."""
        data = self.cleaned_data
        rules = [TeamSizeRule(data['min_size'], data['max_size'])]
        if data['use_gender_rule']:
            rules.append(GenderRule(priority=data['gender_priority']))
        if data['use_ethnicity_rule']:
            rules.append(EthnicityRule(priority=data['ethnicity_priority']))
        if data['use_attainment_rule']:
            max_range = data['attainment_max_range']
            rules.append(AttainmentSpreadRule(
                priority=data['attainment_priority'], max_range=30 if max_range is None else max_range,
            ))
        if data['use_same_attribute_rule']:
            rules.append(SameAttributeRule(data['same_attribute'], priority=data['same_attribute_priority']))
        return rules

    def save(self):
        """Create or update the policy with the chosen rules, and return it."""
        rules = [rule.to_dict() for rule in self.build_rules()]
        if self.policy is None:
            return self.project.policies.create(name=self.cleaned_data['name'], rules=rules)
        self.policy.name = self.cleaned_data['name']
        self.policy.rules = rules
        self.policy.save()
        return self.policy


class LogInForm(BootstrapFormMixin, AuthenticationForm):
    """Form to log in with a username and password."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Django focuses the username field, which makes the first Tab skip the skip link.
        self.fields['username'].widget.attrs.pop('autofocus', None)


class PasswordForm(BootstrapFormMixin, PasswordChangeForm):
    """Form for a logged in user to change their own password."""

    # Replace Django's new_password1 and new_password2 fields with clearer names.
    new_password1 = None
    new_password2 = None
    new_password, new_password_confirmation = SetPasswordMixin.create_password_fields(
        label1='New password', label2='New password confirmation'
    )
    field_order = ['old_password', 'new_password', 'new_password_confirmation']

    def clean(self):
        self.validate_passwords('new_password', 'new_password_confirmation')
        self.validate_password_for_user(self.user, 'new_password_confirmation')
        return super().clean()

    def save(self, commit=True):
        return self.set_password_and_save(self.user, 'new_password', commit=commit)


class ProfileForm(BootstrapFormMixin, forms.ModelForm):
    """Form for a logged in user to edit their own profile."""

    class Meta:
        model = User
        fields = ['username', 'first_name', 'last_name', 'email']


class UserCreateForm(BootstrapFormMixin, UserCreationForm):
    """Form for a superuser to create a new user, including a password."""

    # Replace Django's password1 and password2 fields with clearer names.
    password1 = None
    password2 = None
    password, password_confirmation = SetPasswordMixin.create_password_fields()

    class Meta:
        model = User
        fields = ['username', 'first_name', 'last_name', 'email', 'is_superuser']

    def validate_passwords(self, password1_field_name='password', password2_field_name='password_confirmation'):
        super().validate_passwords(password1_field_name, password2_field_name)

    def validate_password_for_user(self, user, password_field_name='password_confirmation'):
        super().validate_password_for_user(user, password_field_name)

    def set_password_and_save(self, user, password_field_name='password', commit=True):
        return super().set_password_and_save(user, password_field_name, commit)


class UserUpdateForm(BootstrapFormMixin, forms.ModelForm):
    """Form for a superuser to update the details of any user."""

    class Meta:
        model = User
        fields = ['username', 'first_name', 'last_name', 'email', 'is_superuser']


class CohortUploadForm(BootstrapFormMixin, forms.Form):
    """Form to upload a registrations CSV file, and optionally a marks CSV file with the c-scores."""

    file = forms.FileField(
        label='Registrations CSV file',
        help_text=(
            'Columns first_name, last_name and email, and optionally gender, ethnicity, c-score and others. '
            f'Up to {MAX_UPLOAD_MEGABYTES} MB.'
        ),
        widget=forms.FileInput(attrs={'accept': '.csv'}),
    )
    marks_file = forms.FileField(
        label='Marks CSV file (optional)',
        required=False,
        help_text=f'Columns email and c-score. Each c-score is matched to a student by email. Up to {MAX_UPLOAD_MEGABYTES} MB.',
        widget=forms.FileInput(attrs={'accept': '.csv'}),
    )

    def clean_file(self):
        """Only accept a registrations file that is a .csv file and not too big."""
        return _small_csv_file_only(self.cleaned_data['file'])

    def clean_marks_file(self):
        """Only accept a marks file that is a .csv file and not too big, if one was given."""
        return _small_csv_file_only(self.cleaned_data['marks_file'])


def _small_csv_file_only(file):
    """Return the file if its name ends in .csv and it is not too big, or raise a validation error."""
    if file and not file.name.lower().endswith('.csv'):
        raise forms.ValidationError('Please upload a .csv file.')
    if file and file.size > MAX_UPLOAD_MEGABYTES * 1024 * 1024:
        raise forms.ValidationError(f'This file is too big. The largest file you can upload is {MAX_UPLOAD_MEGABYTES} MB.')
    return file


def _csv_file_only(file):
    """Return the file if its name ends in .csv, or raise a validation error."""
    if file and not file.name.lower().endswith('.csv'):
        raise forms.ValidationError('Please upload a .csv file.')
    return file


class ProjectForm(BootstrapFormMixin, forms.ModelForm):
    """Form to create or edit a project."""

    class Meta:
        model = Project
        fields = ['name', 'description']
