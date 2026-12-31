# -*- coding: utf-8 -*-
"""Runtime package for the Ren'Py translator."""

import logging

from . import _paths, utils, web_handler

LOGGER = logging.getLogger("renpy_translator")
LOGGER.setLevel(logging.CRITICAL)
LOGGER.addHandler(logging.NullHandler())

current_session = web_handler.WebHandler()
