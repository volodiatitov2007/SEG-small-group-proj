"""Read and check an uploaded cohort CSV file.

There are no Django views or models in here, so it can be tested on its own.
"""

import csv
import io
from dataclasses import dataclass, field, replace

from django.core.exceptions import ValidationError
from django.core.validators import validate_email

REQUIRED_COLUMNS = ['first_name', 'last_name', 'email']

CODED_COLUMNS = {
    'gender': {0, 1, 2, 3},
    'ethnicity': {0, 1, 2, 3, 4, 5},
}

C_SCORE_COLUMN = 'c-score'


@dataclass
class Problem:
    """Something wrong with the uploaded file."""

    row_number: int | None
    column: str
    value: str
    message: str


@dataclass
class ImportResult:
    """What came out of reading a cohort file."""

    rows: list = field(default_factory=list)  # one clean dict per good row, ready to save as a Student
    bad_rows: list = field(default_factory=list)  # a Problem for each reason a row was skipped
    file_errors: list = field(default_factory=list)  # Problems with the whole file, so nothing is imported
    warnings: list = field(default_factory=list)  # Problems worth showing, but the row is still imported
    columns: list = field(default_factory=list)  # the file's column names, in order
    missing_c_scores: list = field(default_factory=list)  # students with no c-score after the marks file
    marks_only: list = field(default_factory=list)  # emails in the marks file but not in this file


def parse_cohort_csv(uploaded_file):
    """Read a cohort CSV file and return its good rows, bad rows, file errors and warnings."""
    result = ImportResult()
    reader = _read_csv(uploaded_file, result)
    if reader is None:
        return result
    columns = reader.fieldnames or []
    result.columns = columns
    _check_columns(columns, REQUIRED_COLUMNS, result)
    if result.file_errors:
        return result

    seen_emails = {}
    for row_number, row in enumerate(reader, start=2):
        problems_before = len(result.bad_rows)
        _check_required_values(row, row_number, result)
        _check_email(row, row_number, seen_emails, result)
        _check_row_length(row, row_number, columns, result)
        for column, allowed in CODED_COLUMNS.items():
            if column in columns:
                _check_code(row, row_number, column, allowed, result)
        if C_SCORE_COLUMN in columns:
            _check_c_score(row, row_number, result)

        if len(result.bad_rows) == problems_before:
            student = _clean_row(row, columns)
            result.rows.append(student)
            seen_emails[student['email']] = row_number

    if not result.rows:
        result.file_errors.append(Problem(
            row_number=None,
            column='',
            value='',
            message='No students could be imported from this file.',
        ))
    return result


def _read_csv(uploaded_file, result):
    """Return a reader for the rows of an uploaded CSV file, or None if it is not UTF-8 text."""
    try:
        text = uploaded_file.read().decode('utf-8-sig')
    except UnicodeDecodeError:
        result.file_errors.append(Problem(
            row_number=None,
            column='',
            value='',
            message='The file could not be read. Save it as "CSV UTF-8" and upload it again.',
        ))
        return None
    return csv.DictReader(io.StringIO(text))


def _check_columns(columns, required_columns, result):
    """Report, in one message, the required columns that the file does not have."""
    missing = [column for column in required_columns if column not in columns]
    if not missing:
        return
    if len(columns) == 1 and ';' in columns[0]:
        message = ('This file uses semicolons between values. '
                   'Save it as a comma-separated CSV (CSV UTF-8) and upload it again.')
    elif len(missing) == 1:
        message = f"Required column '{missing[0]}' is missing. Columns found: {', '.join(columns)}."
    else:
        names = ', '.join(f"'{column}'" for column in missing[:-1]) + f" and '{missing[-1]}'"
        message = f"Required columns {names} are missing. Columns found: {', '.join(columns)}."
    result.file_errors.append(Problem(row_number=None, column=', '.join(missing), value='', message=message))


def _check_required_values(row, row_number, result):
    """Report any required column that is empty in this row."""
    for column in REQUIRED_COLUMNS:
        value = (row[column] or '').strip()
        if not value:
            result.bad_rows.append(Problem(
                row_number=row_number,
                column=column,
                value='',
                message=f'Row {row_number}: {column} is empty. Every student needs a first name, last name, and email.',
            ))


def _check_row_length(row, row_number, columns, result):
    """Report a row with fewer values than the header, unless it is already reported for something else."""
    if None in row.values() and not any(problem.row_number == row_number for problem in result.bad_rows):
        found = sum(value is not None for value in row.values())
        result.bad_rows.append(Problem(
            row_number=row_number,
            column='',
            value='',
            message=f'Row {row_number}: has {found} value{"s" if found != 1 else ""} but the header has {len(columns)}. '
                    'Every row needs a value for every column.',
        ))


def _check_email(row, row_number, seen_emails, result):
    """Report an email that is invalid, or already used on an earlier row."""
    email = (row['email'] or '').strip()
    if not email:
        return

    try:
        validate_email(email)
    except ValidationError:
        result.bad_rows.append(Problem(
            row_number=row_number,
            column='email',
            value=email,
            message=f"Row {row_number}: '{email}' is not a valid email address.",
        ))
        return

    key = email.lower()
    if key in seen_emails:
        result.bad_rows.append(Problem(
            row_number=row_number,
            column='email',
            value=email,
            message=f'Row {row_number}: {email} is already used on row {seen_emails[key]}.',
        ))


def _check_code(row, row_number, column, allowed, result):
    """Report a gender or ethnicity value that is not one of the allowed codes."""
    value = (row[column] or '').strip()
    if not value:
        result.warnings.append(Problem(
            row_number=row_number,
            column=column,
            value='',
            message=f'Row {row_number}: {column} is blank, so it will be treated as 0 (not provided).',
        ))
        return

    if parse_code(value) not in allowed:
        codes = ', '.join(str(code) for code in sorted(allowed))
        result.bad_rows.append(Problem(
            row_number=row_number,
            column=column,
            value=value,
            message=f"Row {row_number}: {column} '{value}' is not valid. Expected one of: {codes}.",
        ))


def parse_code(value):
    """Return the number before the colon in a value like '2: Man' or '5 : Other', or None."""
    number = value.split(':')[0].strip()
    if not number.isdigit():
        return None
    return int(number)


def _check_c_score(row, row_number, result):
    """Report a c-score that is not a whole number from 0 to 100."""
    value = (row[C_SCORE_COLUMN] or '').strip()
    if not value:
        result.warnings.append(Problem(
            row_number=row_number,
            column=C_SCORE_COLUMN,
            value='',
            message=f'Row {row_number}: c-score is blank, so it will be treated as not provided.',
        ))
        return

    if not value.isdigit() or int(value) > 100:
        result.bad_rows.append(Problem(
            row_number=row_number,
            column=C_SCORE_COLUMN,
            value=value,
            message=f"Row {row_number}: c-score '{value}' is not valid. It must be a whole number from 0 to 100.",
        ))


def _clean_row(row, columns):
    """Turn a row that passed every check into a dict ready to save as a Student."""
    student = {
        'first_name': row['first_name'].strip(),
        'last_name': row['last_name'].strip(),
        'email': row['email'].strip().lower(),
        'gender': None,
        'ethnicity': None,
        'c_score': None,
        'extra': {},
    }
    for column in CODED_COLUMNS:
        if column in columns:
            value = (row[column] or '').strip()
            student[column] = parse_code(value) if value else 0
    if C_SCORE_COLUMN in columns:
        value = (row[C_SCORE_COLUMN] or '').strip()
        student['c_score'] = int(value) if value else None

    known_columns = REQUIRED_COLUMNS + list(CODED_COLUMNS) + [C_SCORE_COLUMN]
    for column in columns:
        if column not in known_columns:
            student['extra'][column] = (row[column] or '').strip()
    return student


MARKS_COLUMNS = ['email', C_SCORE_COLUMN]


@dataclass
class MarksResult:
    """What came out of reading a marks file."""

    c_scores: dict = field(default_factory=dict)  # each good row's c-score, by lowercased email
    bad_rows: list = field(default_factory=list)  # a Problem for each reason a row was skipped
    file_errors: list = field(default_factory=list)  # Problems with the whole file, so no marks are used


def parse_marks_csv(uploaded_file):
    """Read a marks CSV file and return each student's c-score by email, and any problems."""
    result = MarksResult()
    reader = _read_csv(uploaded_file, result)
    if reader is None:
        return result
    _check_columns(reader.fieldnames or [], MARKS_COLUMNS, result)
    if result.file_errors:
        return result

    seen_emails = {}
    conflicting = set()
    for row_number, row in enumerate(reader, start=2):
        problems_before = len(result.bad_rows)
        for column in MARKS_COLUMNS:
            if not (row[column] or '').strip():
                result.bad_rows.append(Problem(row_number, column, '', f'Row {row_number}: {column} is empty.'))
        if len(result.bad_rows) == problems_before:
            _check_email(row, row_number, seen_emails, result)
            _check_c_score(row, row_number, result)

        email = (row['email'] or '').strip().lower()
        c_score = (row[C_SCORE_COLUMN] or '').strip()
        if len(result.bad_rows) == problems_before:
            seen_emails[email] = row_number
            result.c_scores[email] = int(c_score)
        elif email in result.c_scores and c_score.isdigit() and int(c_score) != result.c_scores[email]:
            conflicting.add(email)
            result.bad_rows.append(Problem(
                row_number, C_SCORE_COLUMN, c_score,
                f'Row {row_number}: {email} has a different c-score on row {seen_emails[email]}, '
                'so neither mark is used.',
            ))

    for email in conflicting:
        del result.c_scores[email]
    return result


def apply_marks(result, marks):
    """Fill in each good row's c-score from a marks file, and note the students that do not match."""
    registered = set()
    for row in result.rows:
        registered.add(row['email'])
        if row['email'] in marks.c_scores:
            row['c_score'] = marks.c_scores[row['email']]
        if row['c_score'] is None:
            result.missing_c_scores.append(f"{row['first_name']} {row['last_name']} ({row['email']})")
    result.marks_only = sorted(set(marks.c_scores) - registered)


def parse_upload(cohort_file, marks_file=None):
    """Read a cohort file and, if one is given, a marks file, matching the c-scores to students by email."""
    result = parse_cohort_csv(cohort_file)
    if marks_file is None or result.file_errors:
        return result
    marks = parse_marks_csv(marks_file)
    for problem in marks.file_errors:
        result.file_errors.append(replace(problem, message=f'Marks file: {problem.message}'))
    for problem in marks.bad_rows:
        result.warnings.append(replace(problem, message=f'Marks file: {problem.message} This mark was not used.'))
    if not marks.file_errors:
        apply_marks(result, marks)
    return result
