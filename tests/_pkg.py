"""Load the plugin folder as the package `ideacut` with a stand-in Hermes host."""
import importlib.util
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(data_dir):
    host = types.ModuleType('plugins')
    storage = types.ModuleType('plugins.plugin_storage')
    storage.plugin_data_dir = lambda name: Path(data_dir)
    host.plugin_storage = storage
    sys.modules['plugins'] = host
    sys.modules['plugins.plugin_storage'] = storage
    if 'ideacut' not in sys.modules:
        spec = importlib.util.spec_from_file_location('ideacut', ROOT / '__init__.py', submodule_search_locations=[str(ROOT)])
        module = importlib.util.module_from_spec(spec)
        sys.modules['ideacut'] = module
        spec.loader.exec_module(module)
    return sys.modules['ideacut']


class Context:
    def __init__(self):
        self.tools, self.rpcs = {}, {}

    def register_tool(self, **kwargs):
        self.tools[kwargs['name']] = kwargs

    def register_rpc(self, name, handler):
        self.rpcs[name] = handler
