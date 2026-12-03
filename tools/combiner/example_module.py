# An example's own builder, read for what it declares. Every example names its
# builders alike, so each is loaded under a name of its own.

import importlib.util
import pathlib
import sys

EXAMPLES = pathlib.Path(__file__).resolve().parents[2] / "examples"


def example_module(key, stem):
    """The module examples/<key>/<stem>.py, loaded once."""
    name = f"{key.replace('-', '_')}_{stem}"
    if name not in sys.modules:
        directory = EXAMPLES / key
        found = importlib.util.spec_from_file_location(name, directory / f"{stem}.py")
        module = importlib.util.module_from_spec(found)
        # The builder may import a file beside it, as it does when run by hand.
        sys.path.insert(0, str(directory))
        try:
            found.loader.exec_module(module)
        finally:
            sys.path.remove(str(directory))
        sys.modules[name] = module
    return sys.modules[name]
