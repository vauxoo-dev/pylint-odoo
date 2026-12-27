import os
import re

from astroid import nodes
from pylint.checkers.base import BasicChecker, NameChecker
from pylint.checkers.variables import VariablesChecker
from pylint_plugin_utils import suppress_message

from .. import misc

# Names that Odoo expects in odoo/modules/migration.py: x.y.z/pre-migration.py
MIGRATION_SCRIPT_RE = re.compile(r"(pre|post|end)-.*\.py$")
MIGRATION_VERSION_RE = re.compile(r"(saas~)?\d+(\.(saas~)?\d+)+$")


def is_manifest_file(node):
    """Verify if the node file is a manifest file
    :return: Boolean `True` if is manifest file else `False`"""
    filename = os.path.basename(node.root().file)
    is_manifest = filename in misc.MANIFEST_FILES
    return is_manifest


def is_migration_path(node):
    """module/x.y.z/migrations/pre-migration.py path has a few false negatives

    Considering that standard method is:
        def migrate(cr, version):

    - invalid-name (C0103) for module and argument name
    e.g. "pre-migration.py" instead of pre_migration.py
    e.g. "cr" for cursor

    - unused-argument (W0613) for argument
    e.g. "version" for version of Odoo

    node: can be module or functiondef
    """

    # get 'migrations' from 'module/migrations/x.y.z/pre-migration.py'
    version_path, script = os.path.split(node.root().file)
    parent_path, version = os.path.split(version_path)
    # Odoo also runs 'module/upgrades/x.y.z/pre-migration.py' and, with
    # --upgrade-path=folder, 'folder/module/x.y.z/pre-migration.py'
    is_script = MIGRATION_SCRIPT_RE.match(script) and MIGRATION_VERSION_RE.match(version)
    if os.path.basename(parent_path) != "migrations" and not is_script:
        return False

    # pre-migration.py
    # def migrate(cr, version):
    if (
        isinstance(node, nodes.Module)
        and "-" in node.name
        or isinstance(node, nodes.FunctionDef)
        and node.name == "migrate"
    ):
        return True
    return False


def is_executable(node):
    """Name of executable files could be executable-file or executable-file.py
    instead of executable_file.py
    So, excluding this check if it is the case
    """
    if isinstance(node, nodes.Module) and os.access(node.file, os.X_OK):
        with open(node.file, encoding="UTF-8") as file_obj:
            shebang = file_obj.readline().startswith("#!")
        return shebang
    return False


def apply_augmentations(linter):
    """Apply suppression rules."""

    # W0104 - pointless-statement
    # manifest file have a valid pointless-statement dict
    suppress_message(linter, BasicChecker.visit_expr, "pointless-statement", is_manifest_file)

    # C0103 - invalid-name and W0613 - unused-argument for migrations/
    suppress_message(linter, NameChecker.visit_module, "invalid-name", is_migration_path)
    suppress_message(linter, NameChecker.visit_module, "invalid-name", is_executable)
    suppress_message(linter, NameChecker.visit_functiondef, "invalid-name", is_migration_path)
    suppress_message(linter, VariablesChecker.leave_functiondef, "unused-argument", is_migration_path)
