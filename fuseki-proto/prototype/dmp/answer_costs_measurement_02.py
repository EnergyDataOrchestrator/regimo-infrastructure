"""Answer the project/costs/** questions of project #14 (Measurement_02 walkthrough).

Decision set (documented on CF1-008-T02): personnel costs in person-months (PM,
as the questions' unit demands), non-personnel costs in Euro. Zeros on
anonymization/security exercise the explicit "no costs" export path.

Idempotent: existing values for the same (project, attribute, set 0/0) are updated.
Run with the instance python from the edo-fresh root.
"""
import os
import sys

RDMO_APP = os.path.abspath(os.path.join(
    os.path.dirname(__file__), '..', '..', '..', 'Servers', 'rdmo-app'))
os.chdir(RDMO_APP)
sys.path.insert(0, RDMO_APP)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

import django  # noqa: E402

django.setup()

from rdmo.domain.models import Attribute  # noqa: E402
from rdmo.projects.models import Project, Value  # noqa: E402
from rdmo.questions.models import Question  # noqa: E402

PROJECT_TITLE = 'Active power generation'

# attribute path suffix -> (text, value_type, unit)
DECISIONS = {
    'creation/personnel':        ('2.0',  'float', 'PM'),
    'creation/non_personnel':    ('5000', 'float', 'Euro'),
    'usage/personnel':           ('0',    'float', 'PM'),
    'usage/non_personnel':       ('1500', 'float', 'Euro'),
    'storage/personnel':         ('0',    'float', 'PM'),
    'storage/non_personnel':     ('2400', 'float', 'Euro'),
    'metadata/personnel':        ('0.5',  'float', 'PM'),
    'metadata/non_personnel':    ('1000', 'float', 'Euro'),
    'pid/personnel':             ('0',    'float', 'PM'),
    'pid/non_personnel':         ('200',  'float', 'Euro'),
    'sensitive_data/anonymization/personnel':     ('0', 'float', 'PM'),
    'sensitive_data/anonymization/non_personnel': ('0', 'float', 'Euro'),
    'sensitive_data/security/personnel':          ('0', 'float', 'PM'),
    'sensitive_data/security/non_personnel':      ('0', 'float', 'Euro'),
    'ipr/personnel':             ('0.25', 'float', 'PM'),
    'ipr/non_personnel':         ('0',    'float', 'Euro'),
    'preservation/personnel':    ('0.5',  'float', 'PM'),
    'preservation/non_personnel': ('1800', 'float', 'Euro'),
}

project = Project.objects.get(title__startswith=PROJECT_TITLE)
print('project:', project.id, project.title)

questions = {}
for question in Question.objects.filter_by_catalog(project.catalog).select_related('attribute'):
    if question.attribute and question.attribute.uri not in questions:
        questions[question.attribute.uri] = question

written = 0
for suffix, (text, value_type, unit) in DECISIONS.items():
    path = f'project/costs/{suffix}'
    attribute = Attribute.objects.get(path=path)
    question = questions.get(attribute.uri)
    value, created = Value.objects.get_or_create(
        project=project,
        attribute=attribute,
        snapshot=None,
        set_prefix='',
        set_index=0,
        collection_index=0,
        defaults={
            'text': text,
            'value_type': value_type,
            'unit': unit,
        },
    )
    if not created:
        value.text = text
        value.value_type = value_type
        value.unit = unit
        value.save()
    written += 1
    print(f'  {path} = {text} {unit} ({"created" if created else "updated"})')

print(f'done: {written} cost values on project {project.id}')
