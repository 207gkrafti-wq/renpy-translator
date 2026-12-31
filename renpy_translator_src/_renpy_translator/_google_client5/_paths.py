# -*- coding: utf-8 -*-
"""Storage paths for the Google Translate backend."""

from os import path

from .. import _paths

_DATABASE_SCHEMA_VERSION = "1.0"
DATABASE_FOLDER = path.join(
    _paths.DATABASE_FOLDER,
    "Google (client5)",
    _DATABASE_SCHEMA_VERSION
)
LEGACY_LOCAL_DATABASE_FOLDER = path.join(
    _paths.LEGACY_LOCAL_DATABASE_FOLDER,
    "Google (client5)",
    _DATABASE_SCHEMA_VERSION
)
