"""One-off diagnostic script (not a pytest module — run manually).

Replicates ProjectImportMixin.import_file (project-create path): process() the
XML, save the parsed project, then save_import_values with all value keys
"checked" (as the confirm form does by default). Prints the imported dataset
values and deletes the scratch project afterwards, leaving the DB unchanged.

Usage (from the repo root, with the instance python):

    infrastructure/Servers/rdmo-app/env/bin/python \
        infrastructure/edo_infra/scripts/import_xml_once.py \
        infrastructure/Servers/rdmo-app <project.xml>

For reproducible seeding use the shared runner instead:
`testing/rdmo/seed_project.py` (locate-by-title, idempotent).
"""
import sys
import types

rdmo_app = sys.argv[1]
xml_file = sys.argv[2]

sys.path.insert(0, rdmo_app)
import os  # noqa: E402  (after sys.path setup — bootstrap script)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.contrib.auth import get_user_model  # noqa: E402
from django.contrib.sites.models import Site  # noqa: E402
from rdmo.projects.imports import RDMOXMLImport  # noqa: E402
from rdmo.projects.models import Membership, Project, Value  # noqa: E402
from rdmo.projects.utils import save_import_values  # noqa: E402

user = get_user_model().objects.get(username="admin")
request = types.SimpleNamespace(user=user)

import_plugin = RDMOXMLImport("xml", "RDMO XML", "rdmo.projects.imports.RDMOXMLImport")
import_plugin.file_name = xml_file  # type: ignore[assignment]  # import mixin attributes are set by the view layer
import_plugin.request = request  # type: ignore[attr-defined]
import_plugin.current_project = None

assert import_plugin.check(), "check() failed — not a readable project XML"
import_plugin.process()

# -- save like the import view does ---------------------------------------
project = import_plugin.project
project.site = Site.objects.first()
project.save()
Membership.objects.create(project=project, user=user, role="owner")
for value in import_plugin.values:
    value.current = None
checked = [f"{v.attribute.uri}[{v.set_prefix}][{v.set_index}][{v.collection_index}]"
           for v in import_plugin.values if v.attribute]
save_import_values(project, import_plugin.values, checked)

project = Project.objects.get(pk=project.pk)
print("imported project:", project.pk, repr(project.title))
ds = Value.objects.filter(project=project, attribute__path="project/dataset/id")
for v in ds:
    print("  dataset set value:", v.set_index, repr(v.text))
for path in ("project/dataset/description", "project/dataset/format",
             "project/dataset/creation_methods"):
    for v in Value.objects.filter(project=project, attribute__path=path):
        print(f"  {path} (set {v.set_index}):", repr(v.text)[:140])
print("total values:", Value.objects.filter(project=project).count())

project.delete()
print("scratch project deleted; Project count back to",
      Project.objects.count())
