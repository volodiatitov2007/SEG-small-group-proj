# Group Allocation system by Team Moose
A group allocation system developed for the Small Group Project assignment of the Software Engineering Group Project module at King's College London.

## Team members
The members of the team are:
- Ali Almuhaysh
- Alice Chen
- Wasif Tariq
- Esther Opeche
- Vladimir Titov

## Deployment

The system has been deployed at [https://moose.pythonanywhere.com](https://moose.pythonanywhere.com)


## Getting started

```
python3.12 -m venv venv
source venv/bin/activate          # On Windows: venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed             # Adds sample users and the demo project
python manage.py runserver
```

Then open <http://127.0.0.1:8000/> and log in as `janedoe` (a superuser) or
`johndoe` (a normal user). Both have the password `Allocation123`.

Run `python manage.py unseed` to delete all users again. This also deletes the
demo project, because a user's projects are deleted with them.

## Run the demo

`python manage.py seed` also creates the project "Demo 2026" for `johndoe`. It
holds the 300 sample students from the KEATS sample files (registrations and
marks), a policy called "Reference policy", and one finished allocation run.
You can also create just the demo project with `python manage.py seed_demo`.
It is safe to run twice: the second run changes nothing.

Log in as `johndoe`, open Projects, then Demo 2026. From there you can open the
cohort, look at the policy, see the finished run, run a new allocation and
download the result as a CSV file.

## Tests

Run all tests with `python manage.py test`. You can also run a part of them,
for example `python manage.py test allocations.tests.views`. 

[Coverage.py](https://coverage.readthedocs.io/) measures which parts of the
code the tests run. Its settings are in `.coveragerc`.

```
coverage run manage.py test       # Run the tests while measuring coverage
coverage report                   # Show the coverage of each file
coverage html                     # Write a detailed report to htmlcov/
```

Open `htmlcov/index.html` in a browser to see exactly which lines and
branches are not tested. The report leaves out code that is not ours or that
is not worth testing, such as the virtual environment, migrations, settings
and the tests themselves.