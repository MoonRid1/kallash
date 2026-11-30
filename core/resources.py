import sys
import os


def resource_path(path):
    if hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, path)
    return os.path.join(os.path.abspath("."), path)


def external_path(path: str):
    import sys
    import os

    if getattr(sys, 'frozen', False):
        return os.path.join(os.path.dirname(sys.executable), path)

    return os.path.join(os.path.abspath("."), path)
