"""The concrete allocation rules."""
from .base import Rule, StudentView, Violation


def _students(count: int) -> str:
    return '1 student' if count == 1 else f'{count} students'


class TeamSizeRule(Rule):
    """Every team has between min_size and max_size students (inclusive)."""

    key = 'team_size'

    def __init__(self, min_size: int, max_size: int, hard: bool = True, priority: int = 1):
        super().__init__(hard, priority)
        if min_size < 1:
            raise ValueError('The minimum team size must be at least 1.')
        if min_size > max_size:
            raise ValueError('The minimum team size cannot be larger than the maximum.')
        self.min_size = min_size
        self.max_size = max_size

    @property
    def label(self) -> str:
        return f'Team size {self.min_size}-{self.max_size}'

    def params(self) -> dict:
        return {'min_size': self.min_size, 'max_size': self.max_size}

    def check_team(self, name: str, members: list[StudentView]) -> list[Violation]:
        size = len(members)
        if size < self.min_size:
            return [self.violation(
                name,
                f'{name} has {_students(size)}; the minimum is {self.min_size}.',
                self.min_size - size,
            )]
        if size > self.max_size:
            return [self.violation(
                name,
                f'{name} has {_students(size)}; the maximum is {self.max_size}.',
                size - self.max_size,
            )]
        return []


WOMAN, MAN, OTHER = 1, 2, 3
GENDER_NAMES = {WOMAN: 'woman', MAN: 'man', OTHER: 'other/non-binary student'}


class GenderRule(Rule):
    """No student is the only one of their disclosed gender in a team.

    Women and men (codes 1 and 2) should have at least one team mate of the same gender.
    Where that is impossible, because the student is other/non-binary (code 3) or the only
    one of their gender in the cohort, the team should be gender-diverse instead: it should
    hold more than one disclosed gender. Gender 0 (not provided) and None (no gender column)
    are unknown: those students are skipped, and never count as company for anyone.
    """

    key = 'gender'
    label = 'Gender representation'
    PAIRED_GENDERS = (WOMAN, MAN)

    def __init__(self, hard: bool = False, priority: int = 1):
        super().__init__(hard, priority)
        self._cohort_counts = None  # set by prepare(); None means the cohort is unknown

    def prepare(self, students: list[StudentView]) -> None:
        """Count the students of each disclosed gender in the whole cohort."""
        counts = {}
        for student in students:
            if student.gender:
                counts[student.gender] = counts.get(student.gender, 0) + 1
        self._cohort_counts = counts

    def check_team(self, name: str, members: list[StudentView]) -> list[Violation]:
        by_gender = {}
        for member in members:
            if member.gender:
                by_gender.setdefault(member.gender, []).append(member)
        diverse = len(by_gender) > 1
        problems = []
        for gender, students in sorted(by_gender.items()):
            if len(students) > 1:
                continue
            gender_name = GENDER_NAMES.get(gender, f'student of gender {gender}')
            student = students[0].name
            if self._can_be_paired(gender):
                problems.append(f'only one {gender_name} ({student})')
            elif not diverse:
                problems.append(f'only one {gender_name} ({student}) and no other disclosed gender')
        if not problems:
            return []
        return [self.violation(name, f'{name} has {" and ".join(problems)}.', len(problems))]

    def _can_be_paired(self, gender: int) -> bool:
        """Whether a lone student of this gender should have a team mate of the same gender."""
        if gender not in self.PAIRED_GENDERS:
            return False
        if self._cohort_counts is None:
            return True
        return self._cohort_counts.get(gender, 0) > 1


ETHNICITY_NAMES = {
    1: 'Asian or Asian British student',
    2: 'Black, Black British, Caribbean or African student',
    3: 'student of mixed or multiple ethnic groups',
    4: 'White student',
    5: 'student of another ethnic group',
}


class EthnicityRule(Rule):
    """No student is the only one of their disclosed ethnicity in a team.

    A student is only flagged when a team mate of the same ethnicity is possible, that is when the
    cohort has at least two students of that ethnicity. Ethnicity 0 (not provided) and None (no
    ethnicity column) are unknown: those students are skipped, and never count as company for anyone.
    """

    key = 'ethnicity'
    label = 'Ethnicity'

    def __init__(self, hard: bool = False, priority: int = 1):
        super().__init__(hard, priority)
        self._cohort_counts = None  # set by prepare(); None means the cohort is unknown

    def prepare(self, students: list[StudentView]) -> None:
        """Count the students of each disclosed ethnicity in the whole cohort."""
        counts = {}
        for student in students:
            if student.ethnicity:
                counts[student.ethnicity] = counts.get(student.ethnicity, 0) + 1
        self._cohort_counts = counts

    def check_team(self, name: str, members: list[StudentView]) -> list[Violation]:
        by_ethnicity = {}
        for member in members:
            if member.ethnicity:
                by_ethnicity.setdefault(member.ethnicity, []).append(member)
        problems = []
        for ethnicity, students in sorted(by_ethnicity.items()):
            if len(students) == 1 and self._can_be_paired(ethnicity):
                ethnicity_name = ETHNICITY_NAMES.get(ethnicity, f'student of ethnicity {ethnicity}')
                problems.append(f'only one {ethnicity_name} ({students[0].name})')
        if not problems:
            return []
        return [self.violation(name, f'{name} has {" and ".join(problems)}.', len(problems))]

    def _can_be_paired(self, ethnicity: int) -> bool:
        """Whether a lone student of this ethnicity could have a team mate of the same ethnicity."""
        if self._cohort_counts is None:
            return True
        return self._cohort_counts.get(ethnicity, 0) > 1


class AttainmentSpreadRule(Rule):
    """Each team's c-scores sit close together: the gap from highest to lowest is kept small.

    This rule is soft only, because almost every team has some gap, so it is minimised rather
    than met. Students with no c-score (None) are skipped, never treated as 0, and a team with
    fewer than two scored students is never flagged. The amount is the gap divided by 10, so a
    usual gap of 20-40 marks costs 2-4: at a lower priority it costs less than one lone student
    under a higher-priority gender or ethnicity rule.

    Only a team whose gap is over max_range is flagged, and the amount is the part over it. The
    default of 30 marks keeps the results page to the teams that matter; 0 flags every team with
    any gap.
    """

    key = 'attainment'

    def __init__(self, hard: bool = False, priority: int = 2, max_range: int = 30):
        if hard:
            raise ValueError('The attainment spread rule can only be soft.')
        if not 0 <= max_range <= 100:
            raise ValueError('The largest mark range must be from 0 to 100.')
        super().__init__(hard, priority)
        self.max_range = max_range

    @property
    def label(self) -> str:
        if self.max_range:
            return f'Attainment spread, mark range up to {self.max_range}'
        return 'Attainment spread'

    def params(self) -> dict:
        return {'max_range': self.max_range}

    def check_team(self, name: str, members: list[StudentView]) -> list[Violation]:
        scores = sorted(member.c_score for member in members if member.c_score is not None)
        if len(scores) < 2:
            return []
        lowest, highest = scores[0], scores[-1]
        width = highest - lowest
        if width <= self.max_range:
            return []
        message = f'{name} has a mark range of {width} ({lowest} to {highest})'
        if self.max_range:
            message += f', over the limit of {self.max_range}'
        return [self.violation(name, f'{message}.', (width - self.max_range) / 10)]


class SameAttributeRule(Rule):
    """Avoid leaving a student as the only team member with a given extra-field value."""

    key = 'same_attribute'

    def __init__(self, attribute: str, hard: bool = False, priority: int = 1):
        super().__init__(hard, priority)
        if not isinstance(attribute, str) or not attribute.strip():
            raise ValueError('Choose an attribute for the same-attribute rule.')
        self.attribute = attribute.strip()
        self._cohort_counts = None

    @property
    def label(self) -> str:
        return f'Same attribute: {self.attribute.replace("_", " ").capitalize()}'

    def params(self) -> dict:
        return {'attribute': self.attribute}

    def prepare(self, students: list[StudentView]) -> None:
        """Count nonblank values for this attribute in the whole cohort."""
        counts = {}
        for student in students:
            value = self._value(student)
            if value is not None:
                counts[value] = counts.get(value, 0) + 1
        self._cohort_counts = counts

    def check_team(self, name: str, members: list[StudentView]) -> list[Violation]:
        by_value = {}
        for member in members:
            value = self._value(member)
            if value is not None:
                by_value.setdefault(value, []).append(member)

        problems = []
        for value, students in sorted(by_value.items()):
            if len(students) == 1 and self._can_be_paired(value):
                problems.append(f'only one student with {self.attribute} "{value}" ({students[0].name})')
        if not problems:
            return []
        return [self.violation(name, f'{name} has {" and ".join(problems)}.', len(problems))]

    def _value(self, student: StudentView) -> str | None:
        value = student.extra.get(self.attribute)
        if value is None:
            return None
        value = str(value).strip()
        return value or None

    def _can_be_paired(self, value: str) -> bool:
        """Only flag a singleton when the cohort contains another student with that value."""
        if self._cohort_counts is None:
            return True
        return self._cohort_counts.get(value, 0) > 1
