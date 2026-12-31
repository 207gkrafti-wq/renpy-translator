# -*- coding: utf-8 -*-
"""Small file-writing and Ren'Py integration helpers."""

import os
import sys
from os import path

try:
    from renpy import defaultstore as store
    from renpy import exports as renpy
except ImportError:
    renpy = store = None


class _DataSaver(object):
    """Atomically writes bytes or text to a file."""

    __version__ = "1.0.0"

    def __init__(self, data, out_fn):
        if isinstance(data, str):
            self.__bytedata = data.encode("utf_8")
        elif isinstance(data, bytes):
            self.__bytedata = data
        else:
            raise ValueError("'data' should be a string or bytes.")

        if not isinstance(out_fn, (bytes, str)):
            raise TypeError("'out_fn' should be a string.")

        if not isinstance(out_fn, str):
            out_fn = out_fn.decode(self._get_filesystemencoding())
        self.__filename = path.abspath(out_fn)

    @classmethod
    def save(cls, data, out_fn):
        return cls(data, out_fn)._save()

    @staticmethod
    def _get_filesystemencoding():
        return sys.getfilesystemencoding() or "utf_8"

    @classmethod
    def _create_dir_for_file(cls, filename):
        if not isinstance(filename, str):
            filename = filename.decode(cls._get_filesystemencoding())
        filename = path.abspath(filename)
        directory = path.dirname(filename)
        if not path.isdir(directory):
            os.makedirs(directory)

    def _save(self):
        temp_fn = "{0}.tmp".format(self.__filename)
        self._create_dir_for_file(temp_fn)
        with open(temp_fn, "wb") as write_file:
            write_file.write(self.__bytedata)
        try:
            os.replace(temp_fn, self.__filename)
        except OSError:
            if path.isfile(self.__filename):
                os.remove(self.__filename)
            os.rename(temp_fn, self.__filename)


save_data_to_file = _DataSaver.save
create_dir_for_file = _DataSaver._create_dir_for_file
