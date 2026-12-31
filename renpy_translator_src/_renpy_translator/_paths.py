# -*- coding: utf-8 -*-
"""Persistent storage locations for translator settings and databases."""

from os import path

from . import utils

if utils.renpy:
    _save_dir = getattr(utils.renpy.config, "savedir", None)
    if not _save_dir:
        _save_dir = path.join(utils.renpy.config.gamedir, "saves")
    _translator_data_folder = path.abspath(
        path.join(_save_dir, "renpy_translator")
    )
else:
    _translator_data_folder = path.abspath("renpy_translator")

DATABASE_FOLDER = path.join(_translator_data_folder, "database")
LEGACY_LOCAL_DATABASE_FOLDER = path.join(
    _translator_data_folder,
    "local translations"
)
