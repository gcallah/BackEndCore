"""
The package must not bind a namespace object to a submodule's name, or
`import backendcore.api.<name>` returns the namespace, not the module.
"""
import types

import backendcore.api as bapi
import backendcore.api.sec_manager as sec_manager
import backendcore.api.text as text
import backendcore.api.user_data as user_data


def test_submodule_names_are_modules():
    for mod in (sec_manager, text, user_data):
        assert isinstance(mod, types.ModuleType)


def test_namespaces_registered():
    names = {ns.name for ns in bapi.api.namespaces}
    for mod in (sec_manager, text, user_data):
        assert mod.api.name in names
