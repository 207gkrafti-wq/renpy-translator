# -*- coding: utf-8 -*-
"""Base class shared by network translation backends."""

import json
import os
import threading
from os import path

from . import lang_codes, utils


class TranslatorAbstract(object):
    """Thread-safe translation cache with deferred disk persistence."""

    __version__ = "1.0.0"

    LOGGER = None
    DATABASE_FN = None
    LEGACY_LOCAL_DATABASE_FN = None
    SYMB_LIMIT = None
    TRANSLATOR_NAME = None

    # New translations are coalesced for this many seconds before writing.
    BACKUP_DEBOUNCE = 1.0

    def __init__(self):
        self._database_lock = threading.RLock()
        self._hdd_lock = threading.RLock()

        self._database = {}
        self._dirty = False

        self._backup_event = threading.Event()
        self._writer_stop = threading.Event()
        self._writer_thread = None
        self._writer_lock = threading.Lock()

        self._lang_code_cache = {}
        self._legacy_cleanup_path = None

        self._web_error_lock = threading.Lock()
        self._web_error_seq = 0

        self._load_database()

    def _mark_web_error(self):
        """Records a failed web request so the UI can notify the player."""
        with self._web_error_lock:
            self._web_error_seq += 1

    def get_web_error_seq(self):
        with self._web_error_lock:
            return self._web_error_seq

    @staticmethod
    def _merge_database(target, source):
        changed = False
        for src_lang, texts in source.items():
            if not isinstance(texts, dict):
                continue
            target_texts = target.setdefault(src_lang, {})
            for text, dests in texts.items():
                if not isinstance(dests, dict):
                    continue
                target_dests = target_texts.setdefault(text, {})
                for dest, translation in dests.items():
                    if dest not in target_dests:
                        target_dests[dest] = translation
                        changed = True
        return changed

    def _load_database(self):
        if path.isfile(self.DATABASE_FN):
            try:
                with open(self.DATABASE_FN, "rb") as db_file:
                    database = json.load(db_file)
                if isinstance(database, dict):
                    self._database = database
            except Exception:
                try:
                    os.replace(
                        self.DATABASE_FN,
                        self.DATABASE_FN + ".broken"
                    )
                except OSError:
                    pass

        # Fold the old duplicate cache into the single database. The old file
        # is removed only after the merged database is saved successfully.
        legacy_fn = self.LEGACY_LOCAL_DATABASE_FN
        if legacy_fn and path.isfile(legacy_fn):
            try:
                with open(legacy_fn, "rb") as db_file:
                    legacy = json.load(db_file)
            except Exception:
                legacy = None
            if isinstance(legacy, dict):
                if self._merge_database(self._database, legacy):
                    self._dirty = True
                self._legacy_cleanup_path = legacy_fn

    def _ensure_writer(self):
        if self._writer_thread is not None:
            return
        with self._writer_lock:
            if self._writer_thread is None:
                thread = threading.Thread(target=self._writer_loop)
                thread.name = "RenpyTranslatorBackup"
                thread.daemon = True
                self._writer_thread = thread
                thread.start()

    def _writer_loop(self):
        while not self._writer_stop.is_set():
            if not self._backup_event.wait(0.5):
                continue
            if self._writer_stop.wait(self.BACKUP_DEBOUNCE):
                break
            self._backup_event.clear()
            try:
                self.backup_database(only_dirty=True)
            except Exception:
                pass
        try:
            self.backup_database(only_dirty=True)
        except Exception:
            pass

    def schedule_backup(self):
        """Queues a deferred database write on the background writer."""
        self._ensure_writer()
        self._backup_event.set()

    def shutdown(self):
        self._writer_stop.set()
        self._backup_event.set()
        thread = self._writer_thread
        if (thread is not None) and (thread is not threading.current_thread()):
            thread.join(timeout=3.0)
        try:
            self.backup_database(only_dirty=True)
        except Exception:
            pass

    def backup_database(self, only_dirty=False):
        with self._hdd_lock:
            with self._database_lock:
                if only_dirty and not self._dirty:
                    return
                self._dirty = False
                try:
                    database_dump = json.dumps(
                        self._database,
                        ensure_ascii=False,
                        separators=(",", ":")
                    ).encode("utf_8")
                except Exception:
                    self._dirty = True
                    raise

            try:
                utils.save_data_to_file(database_dump, self.DATABASE_FN)
            except Exception:
                with self._database_lock:
                    self._dirty = True
                raise

            legacy_fn = self._legacy_cleanup_path
            if legacy_fn:
                try:
                    os.remove(legacy_fn)
                except OSError:
                    pass
                self._legacy_cleanup_path = None

    @staticmethod
    def _normalize_text(text):
        if isinstance(text, bytes):
            text = text.decode("utf_8", "ignore")
        elif not isinstance(text, str):
            raise TypeError("'text' should be a string.")
        return text.strip()

    def _get_loaded_translation(self, text, dest, src):
        with self._database_lock:
            lang_db = self._database.get(src)
            if lang_db is None:
                return None
            text_db = lang_db.get(text)
            if text_db is None:
                return None
            return text_db.get(dest)

    def _store_translation(self, text, dest, src, result):
        added = False
        with self._database_lock:
            lang_db = self._database.setdefault(src, {})
            text_db = lang_db.get(text)
            if text_db is None:
                text_db = {}
                lang_db[text] = text_db
            existing = text_db.get(dest)
            if existing is not None:
                result = existing
            else:
                text_db[dest] = result
                self._dirty = True
                added = True
        return result, added

    def translate(self, text, dest, src, _update_on_hdd=True):
        dest = self.get_lang_code(dest)
        src = self.get_lang_code(src)
        text = self._normalize_text(text)
        if not text:
            return ""

        if "\n" in text:
            return "\n".join(
                self.translate(part, dest, src, _update_on_hdd)
                for part in text.split("\n")
            )

        if (self.SYMB_LIMIT is not None) and (len(text) >= self.SYMB_LIMIT):
            text = "{0}...".format(text[:(self.SYMB_LIMIT - 4)].strip())

        cached = self._get_loaded_translation(text, dest, src)
        if cached is not None:
            return cached

        try:
            result = self._web_translate(text, dest, src)
        except Exception:
            self._mark_web_error()
            return text
        if not result:
            self._mark_web_error()
            return text

        result, added = self._store_translation(text, dest, src, result)
        if _update_on_hdd and added:
            self.schedule_backup()
        return result

    def get_cached_translation(self, text, dest, src):
        dest = self.get_lang_code(dest)
        src = self.get_lang_code(src)

        if isinstance(text, bytes):
            text = text.decode("utf_8", "ignore")
        elif not isinstance(text, str):
            return None

        text = text.strip()
        if (not text) or ("\n" in text):
            return None

        if (self.SYMB_LIMIT is not None) and (len(text) >= self.SYMB_LIMIT):
            text = "{0}...".format(text[:(self.SYMB_LIMIT - 4)].strip())
        return self._get_loaded_translation(text, dest, src)

    def translate_many(self, texts, dest, src, _update_on_hdd=True):
        """Translates a batch, returning None for entries that failed."""
        dest = self.get_lang_code(dest)
        src = self.get_lang_code(src)

        results = [None] * len(texts)
        missing_order = []
        missing_indices = {}

        for index, raw_text in enumerate(texts):
            if isinstance(raw_text, bytes):
                text = raw_text.decode("utf_8", "ignore")
            elif isinstance(raw_text, str):
                text = raw_text
            else:
                continue

            text = text.strip()
            if not text:
                results[index] = ""
                continue

            if "\n" in text:
                error_seq = self.get_web_error_seq()
                try:
                    translated = self.translate(
                        text, dest, src, _update_on_hdd
                    )
                except Exception:
                    results[index] = None
                    continue
                if self.get_web_error_seq() != error_seq:
                    results[index] = None
                else:
                    results[index] = translated
                continue

            if (self.SYMB_LIMIT is not None) and (
                len(text) >= self.SYMB_LIMIT
            ):
                text = "{0}...".format(text[:(self.SYMB_LIMIT - 4)].strip())

            cached = self.get_cached_translation(text, dest, src)
            if cached is not None:
                results[index] = cached
                continue

            if text in missing_indices:
                missing_indices[text].append(index)
            else:
                missing_indices[text] = [index]
                missing_order.append(text)

        web_results = {}
        if missing_order:
            try:
                batch = self._web_translate_batch(missing_order, dest, src)
            except Exception:
                batch = None
            if isinstance(batch, (list, tuple)) and len(batch) == len(
                missing_order
            ):
                for text, result in zip(missing_order, batch):
                    if isinstance(result, bytes):
                        result = result.decode("utf_8", "ignore")
                    if isinstance(result, str) and result:
                        web_results[text] = result
                if len(web_results) != len(missing_order):
                    self._mark_web_error()
            else:
                self._mark_web_error()

        added = False
        for text in missing_order:
            result = web_results.get(text)
            if not result:
                continue
            result, was_added = self._store_translation(
                text, dest, src, result
            )
            added = added or was_added
            for index in missing_indices[text]:
                results[index] = result

        if _update_on_hdd and added:
            self.schedule_backup()
        return results

    def _web_translate_batch(self, texts, dest, src):
        return [self._web_translate(text, dest, src) for text in texts]

    def clear_cache(self):
        with self._hdd_lock:
            with self._database_lock:
                self._database.clear()
                self._dirty = False
                self._backup_event.clear()
                files = [self.DATABASE_FN]
                if self._legacy_cleanup_path:
                    files.append(self._legacy_cleanup_path)
                for filename in files:
                    if filename and path.isfile(filename):
                        try:
                            os.remove(filename)
                        except OSError:
                            pass
                self._legacy_cleanup_path = None

    def _web_translate(self, text, dest, src):
        raise NotImplementedError("Should be redefined.")

    def get_lang_code(self, data):
        try:
            code = self._lang_code_cache.get(data)
        except TypeError:
            return lang_codes.get_lang_code(data, self.TRANSLATOR_NAME)
        if code is not None:
            return code
        code = lang_codes.get_lang_code(data, self.TRANSLATOR_NAME)
        self._lang_code_cache[data] = code
        return code

    def get_lang_name(self, data):
        return lang_codes.get_lang_name(data)

    def get_lang_name_ru(self, data):
        return lang_codes.get_lang_name_ru(data)

    def get_language_choices_ru(self):
        return lang_codes.LANGUAGE_CHOICES_RU

    def get_all_lang_codes(self):
        return lang_codes.get_lang_codes_for_translator(self.TRANSLATOR_NAME)
