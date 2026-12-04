"""Answer the project/schedule questions of project #14 (Measurement_02 walkthrough).

Restores parity with the original Measurement_02 project (schedule 2017-01-01
to 2017-07-31) so the renderer's conditional `dmp/project` block (emitted only
when both start and end are answered) is exercised.

Idempotent; run with the instance python from the edo-fresh root.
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

DECISIONS = {
    'project/schedule/project_start': '2017-01-01',
    'project/schedule/project_end': '2017-07-31',
}

project = Project.objects.get(title__startswith='Active power generation')
print('project:', project.id, project.title)

from rdmo.questions.models import Question  # noqa: E402

questions = {}
for question in Question.objects.filter_by_catalog(project.catalog).select_related('attribute'):
    if question.attribute and question.attribute.uri not in questions:
        questions[question.attribute.uri] = question

for path, text in DECISIONS.items():
    attribute = Attribute.objects.get(path=path)
    question = questions.get(attribute.uri)
    # take value_type/unit from the question, like the UI import does —
    # a wrong value_type breaks Value.value parsing (e.g. 'datetime')
    value_type = question.value_type if question else 'text'
    unit = question.unit or '' if question else ''
    value, created = Value.objects.get_or_create(
        project=project,
        attribute=attribute,
        snapshot=None,
        set_prefix='',
        set_index=0,
        collection_index=0,
        defaults={'text': text, 'value_type': value_type, 'unit': unit},
    )
    if not created:
        value.text = text
        value.value_type = value_type
        value.unit = unit
        value.save()
    print(f'  {path} = {text} (value_type={value_type}) ({"created" if created else "updated"})')

print('done')
