
init -10 python in _renpy_translator:

    import json
    import store
    from os import path
    from store import (
        config,
        _preferences
    )
    from _renpy_translator import (_paths, utils)
    from _renpy_translator._google_client5 import translator as google_translator

    VERSION = (1, 0, 0)

    SingleTone = store.renpy_translator_preinit.SingleTone
