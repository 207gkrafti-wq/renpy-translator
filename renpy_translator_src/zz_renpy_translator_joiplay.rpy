# JoiPlay/Android compatibility: keep saves and persistent data inside the
# game folder instead of the user profile. The leading "zz_" makes Ren'Py
# load this file after the host game's options.rpy and override its
# save_directory setting with <game>/saves.
python early:
    import renpy as _renpy_joiplay_compat
    _renpy_joiplay_compat.config.save_directory = None
    del _renpy_joiplay_compat

define config.save_directory = None
