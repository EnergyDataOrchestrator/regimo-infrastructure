"""Headless import of a RDMO project XML into the local instance.

Replicates ProjectImportMixin.import_file() for a *new* project, without HTTP.
Run with the instance python from the edo-fresh root:

    infrastructure/Servers/rdmo-app/env/bin/python \
        infrastructure/fuseki-proto/prototype/dmp/import_measurement_02.py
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

from django.contrib.sites.models import Site  # noqa: E402
from django.test import RequestFactory  # noqa: E402

from rdmo.projects.imports import RDMOXMLImport  # noqa: E402
from rdmo.projects.models import Membership, Project  # noqa: E402
from rdmo.projects.utils import (  # noqa: E402
    save_import_snapshot_values,
    save_import_values,
)
from rdmo.questions.models import Question  # noqa: E402

XML = os.path.abspath(os.path.join(
    os.path.dirname(__file__),
    '..', '..', '..', 'fixtures', 'rdmo',
    'datapackage-active-power-generation-through-a-photovoltaic-installation-in-february-2023.project.xml',
))

if Project.objects.filter(title__startswith='Measurement_02').exists():
    print('SKIP: a Measurement_02 project already exists:', list(
        Project.objects.filter(title__startswith='Measurement_02').values_list('id', 'title')))
    sys.exit(0)

# pick the owner of an existing project as the membership owner
owner = Membership.objects.filter(role='owner').select_related('user').first().user
print('owner:', owner.username)

rf = RequestFactory()
request = rf.get('/projects/import/')
request.user = owner  # type: ignore[attr-defined]  # RequestFactory requests don't carry a user until assigned

plugin = RDMOXMLImport(key='xml', label='RDMO XML', class_name='rdmo.projects.imports.RDMOXMLImport')
plugin.request = request  # type: ignore[attr-defined]
plugin.current_project = None
plugin.file_name = XML  # type: ignore[assignment]  # import mixin attributes are set by the view layer
plugin.source_title = 'headless import'  # type: ignore[assignment]

if not plugin.check():
    print('ERROR: check() failed for', XML)
    sys.exit(1)

plugin.process()
print('parsed values:', len(plugin.values))
print('parsed snapshots:', len(plugin.snapshots))
print('catalog:', plugin.catalog.uri)

# attach questions (replicates ProjectImportMixin.update_values for a new project)
questions = {}
for question in Question.objects.filter_by_catalog(plugin.catalog).select_related('attribute'):
    if question.attribute and question.attribute.uri not in questions:
        questions[question.attribute.uri] = question
for value in plugin.values:
    if value.attribute:
        value.pk = None
        value.question = questions.get(value.attribute.uri)
        value.current = None
for snapshot in plugin.snapshots:
    snapshot.pk = None
    for value in snapshot.snapshot_values:
        if value.attribute:
            value.pk = None
            value.question = questions.get(value.attribute.uri)
            value.current = None

# create project + membership (replicates import_file() for current_project=None)
plugin.project.site = Site.objects.get_current()
plugin.project.save()
Membership.objects.create(project=plugin.project, user=owner, role='owner')

checked = [
    f'{value.attribute.uri}[{value.set_prefix}][{value.set_index}][{value.collection_index}]'
    for value in plugin.values if value.attribute
]
save_import_values(plugin.project, plugin.values, checked)
save_import_snapshot_values(plugin.project, plugin.snapshots, checked)

print('created project id:', plugin.project.pk, '|', plugin.project.title)
