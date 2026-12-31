
init -7 python in _renpy_translator:

    import builtins as _builtins
    import threading
    import time

    class RenpyTranslator(SingleTone):
        """Ren'Py integration layer for cached Google translations."""

        # Screen texts are collected for a few frames and sent as one batch,
        # keeping rendering independent from network latency.
        _ASYNC_BATCH_MAX_TEXTS = 24
        _ASYNC_BATCH_MAX_CHARS = 4500
        _ASYNC_DEBOUNCE = 0.05
        _ASYNC_RETRY_SECONDS = 20.0
        _SERVICE_ERROR_NOTIFY_INTERVAL = 60.0
        _SERVICE_UNAVAILABLE_MESSAGE = (
            "Нет доступа к Google Переводчику. "
            "Проверьте подключение к интернету."
        )

        # Fallback Cyrillic font for games whose custom font is Latin-only.
        _FONT_FALLBACK = "RenpyTranslatorOtherFiles/DejaVuSans.ttf"
        _FONT_ALREADY_CYRILLIC = frozenset((
            "DejaVuSans.ttf",
            "DejaVuSans-Bold.ttf",
            "RenpyTranslatorOtherFiles/DejaVuSans.ttf",
        ))
        _CYRILLIC_RANGES = (
            (0x0400, 0x052F),
            (0x1C80, 0x1C8F),
            (0x2DE0, 0x2DFF),
            (0xA640, 0xA69F),
            (0xFE2E, 0xFE2F),
        )
        _font_group_cache = {}

        _user_setting_file = path.join(
            _paths._translator_data_folder,
            "_renpy_translator_setting.json"
        )

        LANGUAGE_SETTING_KEYS = (
            "gameLanguage",
            "directionOfTranslation"
        )

        DEFAULT_SETTING = {
            "gameLanguage": None,
            "directionOfTranslation": None,
            "translatedTextFontSizePercent": 100,
            "translateCharacterName": False
        }

        # Panel labels and language names must not be passed to replace_text.
        UI_TEXT_SKIP = frozenset((
            "RenpyTranslator",
            "Перевод Google",
            "Приостановить перевод",
            "Возобновить перевод",
            "Включить перевод",
            "Перевод имён персонажей: вкл",
            "Перевод имён персонажей: выкл",
            "Язык оригинала",
            "Язык перевода",
            "Шрифт перевода",
            "Сброс",
            "Очистить кэш переводов",
            "Очистить кэш переводов?",
            "Новые переводы сохраняются автоматически.",
            "Все сохранённые переводы будут удалены.",
            "Да, очистить",
            "Отмена",
            "Назад",
            "Выберите язык оригинала",
            "Выберите язык перевода",
            _SERVICE_UNAVAILABLE_MESSAGE
        ))

        def __init__(self):
            if self.initialized:
                return

            self._gui = store._renpy_translator_gui.GUI(translator=self)
            # Translation is always off after launch until the player opts in.
            self._translator_switcher_value = False
            self._resolved_languages_cache = {}
            self._replace_cache = {}
            self._translated_outputs_cache = {}
            self._cache_lock = threading.RLock()
            self._async_lock = threading.RLock()
            self._async_queue = []
            self._async_pending = set()
            self._async_failed_until = {}
            self._async_event = threading.Event()
            self._async_stop = threading.Event()
            self._async_thread = None
            self._async_generation = 0
            self._needs_refresh = False
            self._last_service_error_seq = 0
            self._service_notify_until = 0.0
            self._service_error_pending = False
            self._setting = dict(self.DEFAULT_SETTING)

            need_save = self._load_setting()
            self._translator_object = google_translator.Translator()
            self._replace_skip_texts = set(self.UI_TEXT_SKIP)
            try:
                for _code, name_ru in self._translator_object.get_language_choices_ru():
                    self._replace_skip_texts.add(name_ru)
            except Exception:
                pass
            if need_save:
                self._save_setting()
            self.initialized = True

        def _load_setting(self):
            """Loads persisted settings and reports whether to rewrite them."""
            if not path.isfile(self._user_setting_file):
                return True
            try:
                with open(self._user_setting_file, "rb") as setting_file:
                    loaded = json.load(setting_file)
            except Exception:
                return True
            if not hasattr(loaded, "get"):
                return False

            for key in self.LANGUAGE_SETTING_KEYS:
                value = loaded.get(key)
                if isinstance(value, str) and value.strip():
                    self._setting[key] = value.strip()

            font_size = loaded.get("translatedTextFontSizePercent")
            if font_size is not None and not isinstance(font_size, bool):
                try:
                    font_size = int(round(float(font_size)))
                except (TypeError, ValueError):
                    font_size = None
            else:
                font_size = None
            if font_size is not None:
                gui = store._renpy_translator_gui
                self._setting["translatedTextFontSizePercent"] = max(
                    gui.TRANSLATED_FONT_SIZE_MIN,
                    min(gui.TRANSLATED_FONT_SIZE_MAX, font_size)
                )

            name_translation = loaded.get("translateCharacterName")
            if isinstance(name_translation, bool):
                self._setting["translateCharacterName"] = name_translation
            return False

        @property
        def _translator_switcher(self):
            return bool(getattr(self, "_translator_switcher_value", False))

        @_translator_switcher.setter
        def _translator_switcher(self, value):
            value = bool(value)
            old = bool(getattr(self, "_translator_switcher_value", False))
            if value == old:
                return
            self._translator_switcher_value = value
            if hasattr(self, "_async_lock"):
                try:
                    self._reset_async_state(clear_failed=True)
                except Exception:
                    pass
            # Screens cache displayables between interactions; invalidate them
            # so toggling immediately switches between translated and original.
            try:
                self._invalidate_screen_texts()
            except Exception:
                pass
            try:
                renpy.restart_interaction()
            except Exception:
                pass

        @property
        def translate_character_name(self):
            """Whether the speaker name widget on say/nvl screens is translated."""
            return bool(self._setting.get("translateCharacterName", False))

        @translate_character_name.setter
        def translate_character_name(self, value):
            value = bool(value)
            if value == self.translate_character_name:
                return
            self._setting["translateCharacterName"] = value
            self._save_setting()
            try:
                self._invalidate_screen_texts()
            except Exception:
                pass
            try:
                renpy.restart_interaction()
            except Exception:
                pass

        @classmethod
        def _get_runtime_context(cls):
            context = getattr(cls, "_runtime_context", None)
            if context is None:
                context = threading.local()
                cls._runtime_context = context
            return context

        @classmethod
        def _install_runtime_hooks(cls):
            """Installs guarded hooks around Ren'Py text layout and updates."""
            try:
                import renpy.display.behavior as behavior
                from renpy.text.text import Text as RenpyText
                from renpy.text.text import TextSegment
            except Exception:
                return

            if not getattr(
                TextSegment, "_renpy_translator_subsegment_hooked", False
            ):
                original_subsegment = TextSegment.subsegment

                def hooked_subsegment(segment_self, text):
                    try:
                        translator = getattr(store, "renpy_translator", None)
                        if (
                            (translator is not None)
                            and translator._translator_switcher
                        ):
                            segment_self.font = cls._get_font_group(
                                segment_self.font
                            )
                    except Exception:
                        pass
                    return original_subsegment(segment_self, text)

                TextSegment.subsegment = hooked_subsegment
                TextSegment._renpy_translator_subsegment_hooked = True

            if getattr(RenpyText, "_renpy_translator_update_hooked", False):
                return

            original_update = RenpyText.update
            context = cls._get_runtime_context()
            Input = behavior.Input

            def hooked_update(text_self, *args, **kwargs):
                previous_widget = getattr(context, "text_widget", None)
                previous_name_translated = getattr(
                    context, "character_name_translated", False
                )
                context.text_widget = text_self
                context.character_name_translated = False
                is_input = isinstance(text_self, Input)
                if is_input:
                    context.input_depth = (
                        getattr(context, "input_depth", 0) + 1
                    )
                try:
                    result = original_update(text_self, *args, **kwargs)
                finally:
                    try:
                        if (
                            getattr(
                                context,
                                "character_name_translated",
                                False
                            )
                            or hasattr(
                                text_self,
                                "_renpy_translator_original_style"
                            )
                        ):
                            name_translated = bool(
                                getattr(
                                    context,
                                    "character_name_translated",
                                    False
                                )
                            ) and cls._in_character_name_context()
                            cls._apply_character_name_font(
                                text_self, name_translated
                            )
                    except Exception:
                        pass
                    context.text_widget = previous_widget
                    context.character_name_translated = (
                        previous_name_translated
                    )
                    if is_input:
                        context.input_depth = max(
                            0, getattr(context, "input_depth", 1) - 1
                        )
                return result

            RenpyText.update = hooked_update
            RenpyText._renpy_translator_update_hooked = True

        @classmethod
        def _in_input_context(cls):
            return getattr(cls._get_runtime_context(), "input_depth", 0) > 0

        @staticmethod
        def _widget_is_character_name(screen, widget):
            if screen is None:
                return False
            try:
                widgets = screen.widgets
            except Exception:
                return False
            if not hasattr(widgets, "items"):
                return False
            for widget_id, value in widgets.items():
                if value is not widget:
                    continue
                name = str(widget_id)
                if name == "who" or (
                    name.startswith("who") and name[3:].isdigit()
                ):
                    return True
            return False

        @classmethod
        def _in_character_name_context(cls):
            widget = getattr(
                cls._get_runtime_context(), "text_widget", None
            )
            if widget is None:
                return False
            for screen_name in ("say", "nvl"):
                try:
                    screen = renpy.get_screen(screen_name)
                except Exception:
                    screen = None
                if cls._widget_is_character_name(screen, widget):
                    return True
            return False

        @classmethod
        def turn_on(cls):
            cls._install_runtime_hooks()
            translator = cls()

            for callback_list, callback in (
                (config.quit_callbacks, translator._shutdown),
                (config.periodic_callbacks, translator._periodic),
                (
                    config.build_styles_callbacks,
                    translator._fix_styles_for_fonts
                ),
            ):
                if not any(
                    getattr(item, "__self__", None) is translator
                    for item in callback_list
                ):
                    callback_list.append(callback)

            # Say and menu statements pass through this filter, including the
            # relative font-size tag for translated text.
            config.say_menu_text_filter = translator

            # All other display strings go through Ren'Py's replace_text hook.
            previous_replace = getattr(config, "replace_text", None)
            if getattr(previous_replace, "__self__", None) is not translator:
                translator._previous_replace_text = previous_replace
            config.replace_text = translator.replace_text

            # Clicks and keys must not dismiss dialogue behind the open panel.
            previous_dismiss = getattr(config, "say_allow_dismiss", None)
            if getattr(previous_dismiss, "__self__", None) is not translator:
                translator._previous_say_allow_dismiss = previous_dismiss
            config.say_allow_dismiss = translator._say_allow_dismiss

            setattr(store, "renpy_translator", translator)

            # Visible in-game and in all menus, not just on overlay screens.
            always_shown = getattr(config, "always_shown_screens", None)
            for screen_name in (
                "renpy_translator_gui",
                "renpy_translator_gear_button"
            ):
                if screen_name in config.overlay_screens:
                    config.overlay_screens.remove(screen_name)
                if always_shown is not None:
                    if screen_name not in always_shown:
                        always_shown.append(screen_name)
                elif screen_name not in config.overlay_screens:
                    config.overlay_screens.append(screen_name)

        def _save_setting(self):
            data = {
                key: self._setting[key]
                for key in self.DEFAULT_SETTING
            }
            encoded = json.dumps(
                data,
                ensure_ascii=False,
                separators=(",", ":")
            ).encode("utf_8")
            utils.save_data_to_file(encoded, self._user_setting_file)

        @classmethod
        def _get_font_group(cls, font):
            """Returns a FontGroup with DejaVuSans fallback for Cyrillic."""
            if not isinstance(font, str):
                return font
            if font in cls._FONT_ALREADY_CYRILLIC:
                return font
            group = cls._font_group_cache.get(font)
            if group is not None:
                return group
            try:
                from renpy.text.font import FontGroup
                if not renpy.loadable(cls._FONT_FALLBACK):
                    return font
                group = FontGroup()
                group.add(font, None, None)
                for start, end in cls._CYRILLIC_RANGES:
                    group.add(cls._FONT_FALLBACK, start, end)
            except Exception:
                return font
            cls._font_group_cache[font] = group
            return group

        def _fix_styles_for_fonts(self):
            """Wraps named style fonts into Cyrillic-capable FontGroups."""
            try:
                import renpy.style as renpy_style
            except Exception:
                return
            try:
                if not renpy.loadable(self._FONT_FALLBACK):
                    return
            except Exception:
                return
            try:
                styles = list(renpy_style.styles.values())
            except Exception:
                return
            try:
                font_props = tuple(
                    name for name in renpy_style.prefixed_all_properties
                    if (name == "font") or name.endswith("_font")
                )
            except Exception:
                font_props = ("font",)

            for style in styles:
                for prop in font_props:
                    try:
                        font = getattr(style, prop)
                    except Exception:
                        continue
                    group = self._get_font_group(font)
                    if group is font:
                        continue
                    try:
                        setattr(style, prop, group)
                    except Exception:
                        pass

        def _invalidate_screen_texts(self):
            """Clears cached screen displayables and marks Text widgets dirty."""
            try:
                import renpy.display.screen as screen_module
                import renpy.game as game
                from renpy.text.text import Text as RenpyText
            except Exception:
                return
            try:
                contexts = list(getattr(game, "contexts", ()) or ())
            except Exception:
                contexts = []
            try:
                current = game.context()
                if current not in contexts:
                    contexts.append(current)
            except Exception:
                pass

            roots = []
            seen_roots = set()
            for context in contexts:
                try:
                    layer_values = list(
                        context.scene_lists.layers.values()
                    )
                except Exception:
                    continue
                for layer_entries in layer_values:
                    try:
                        entries = list(layer_entries)
                    except Exception:
                        continue
                    for entry in entries:
                        displayable = getattr(entry, "displayable", None)
                        if displayable is None:
                            continue
                        if id(displayable) in seen_roots:
                            continue
                        seen_roots.add(id(displayable))
                        roots.append(displayable)

            screens = []
            seen_screens = set()

            def find_screen(displayable):
                if isinstance(
                    displayable, screen_module.ScreenDisplayable
                ):
                    screen_id = id(displayable)
                    if screen_id not in seen_screens:
                        seen_screens.add(screen_id)
                        screens.append(displayable)

            for root in roots:
                try:
                    root.visit_all(find_screen)
                except Exception:
                    pass
            for screen in screens:
                for attr in ("cache", "miss_cache", "use_cache"):
                    value = getattr(screen, attr, None)
                    clear = getattr(value, "clear", None)
                    if callable(clear):
                        try:
                            clear()
                        except Exception:
                            pass

            def mark_text(displayable):
                if isinstance(displayable, RenpyText):
                    try:
                        displayable.dirty = True
                        displayable.displayables = None
                    except Exception:
                        pass

            for root in roots:
                try:
                    root.visit_all(mark_text)
                except Exception:
                    pass

        def _mark_service_error(self):
            try:
                sequence = self._translator_object.get_web_error_seq()
            except Exception:
                return
            with self._async_lock:
                if sequence <= self._last_service_error_seq:
                    return
                self._last_service_error_seq = sequence
                now = time.time()
                if now >= self._service_notify_until:
                    self._service_notify_until = (
                        now + self._SERVICE_ERROR_NOTIFY_INTERVAL
                    )
                    self._service_error_pending = True

        def _show_pending_service_error(self):
            with self._async_lock:
                if not self._service_error_pending:
                    return
                self._service_error_pending = False
            try:
                renpy.notify(self._SERVICE_UNAVAILABLE_MESSAGE)
            except Exception:
                pass

        def _periodic(self):
            """Ren'Py periodic callback that refreshes screens after batches."""
            try:
                self._mark_service_error()
                self._show_pending_service_error()
            except Exception:
                pass
            with self._async_lock:
                if not self._needs_refresh:
                    return
                self._needs_refresh = False
            if not self._translator_switcher:
                return
            try:
                self._invalidate_screen_texts()
                renpy.restart_interaction()
            except Exception:
                pass

        def _shutdown(self):
            self._async_stop.set()
            self._async_event.set()
            thread = self._async_thread
            if (thread is not None) and (
                thread is not threading.current_thread()
            ):
                try:
                    thread.join(timeout=1.5)
                except Exception:
                    pass
            try:
                self._translator_object.shutdown()
            except Exception:
                pass

        def _reset_async_state(self, clear_failed=False):
            with self._async_lock:
                self._async_generation += 1
                self._async_queue = []
                self._async_pending.clear()
                self._needs_refresh = False
                if clear_failed:
                    self._async_failed_until.clear()

        def _ensure_async_worker(self):
            thread = self._async_thread
            if (thread is not None) and thread.is_alive():
                return
            with self._async_lock:
                thread = self._async_thread
                if (thread is not None) and thread.is_alive():
                    return
                thread = threading.Thread(
                    target=self._async_worker_loop
                )
                thread.name = "RenpyTranslatorAsync"
                thread.daemon = True
                self._async_thread = thread
                thread.start()

        def _enqueue_translation(self, text, dest, src):
            key = (src, dest, text)
            now = time.time()
            with self._async_lock:
                if key in self._async_pending:
                    return
                failed_until = self._async_failed_until.get(key)
                if (failed_until is not None) and (failed_until > now):
                    return
                self._async_pending.add(key)
                self._async_queue.append((
                    self._async_generation,
                    src,
                    dest,
                    text,
                ))
                self._async_event.set()
            self._ensure_async_worker()

        def _take_async_batch(self):
            batch = []
            total_chars = 0
            with self._async_lock:
                generation = self._async_generation
                while self._async_queue:
                    item = self._async_queue[0]
                    item_gen, src, dest, text = item
                    if item_gen != generation:
                        self._async_queue.pop(0)
                        self._async_pending.discard((src, dest, text))
                        continue
                    if not self._translator_switcher:
                        self._async_queue.pop(0)
                        self._async_pending.discard((src, dest, text))
                        continue
                    if batch and (
                        (len(batch) >= self._ASYNC_BATCH_MAX_TEXTS)
                        or (
                            total_chars + len(text)
                            > self._ASYNC_BATCH_MAX_CHARS
                        )
                    ):
                        break
                    self._async_queue.pop(0)
                    batch.append(item)
                    total_chars += len(text)
            return batch

        def _async_worker_loop(self):
            while not self._async_stop.is_set():
                if not self._async_event.wait(0.5):
                    continue
                self._async_event.clear()
                if self._async_stop.wait(self._ASYNC_DEBOUNCE):
                    break
                while not self._async_stop.is_set():
                    batch = self._take_async_batch()
                    if not batch:
                        break
                    try:
                        self._process_async_batch(batch)
                    except Exception:
                        pass

        def _process_async_batch(self, batch):
            groups = {}
            for generation, src, dest, text in batch:
                groups.setdefault((generation, src, dest), []).append(text)

            added = False
            for (generation, src, dest), texts in groups.items():
                results = None
                try:
                    results = self._translator_object.translate_many(
                        texts,
                        dest,
                        src,
                        _update_on_hdd=True
                    )
                except Exception:
                    results = None
                now = time.time()
                if not isinstance(results, (_builtins.list, _builtins.tuple)):
                    results = []
                for index, text in enumerate(texts):
                    key = (src, dest, text)
                    result = (
                        results[index]
                        if index < len(results)
                        else None
                    )
                    success = (
                        isinstance(result, str)
                        and bool(result.strip())
                    )
                    if not success:
                        with self._async_lock:
                            if generation != self._async_generation:
                                continue
                            self._async_pending.discard(key)
                            self._async_failed_until[key] = (
                                now + self._ASYNC_RETRY_SECONDS
                            )
                        continue

                    leading = text[:len(text) - len(text.lstrip())]
                    trailing = text[len(text.rstrip()):]
                    translated = leading + result.strip() + trailing
                    with self._async_lock:
                        if generation != self._async_generation:
                            continue
                        if key not in self._async_pending:
                            continue
                        self._async_pending.discard(key)
                        self._async_failed_until.pop(key, None)
                    with self._cache_lock:
                        self._replace_cache[text] = translated
                        outputs = self._translated_outputs_cache.get(dest)
                        if outputs is not None:
                            self._add_translated_output(outputs, result)
                    if translated != text:
                        added = True
            try:
                self._mark_service_error()
            except Exception:
                pass
            if added:
                with self._async_lock:
                    self._needs_refresh = True

        def set_language(self, field, code):
            if field not in self.LANGUAGE_SETTING_KEYS:
                return
            try:
                self._translator_object.get_lang_code(code)
            except Exception:
                return
            self._setting[field] = code
            self._resolved_languages_cache.clear()
            self._reset_async_state(clear_failed=True)
            with self._cache_lock:
                self._replace_cache.clear()
            self._save_setting()

        @property
        def translated_font_size_percent(self):
            return self._setting["translatedTextFontSizePercent"]

        def set_translated_font_size(self, percent):
            """Sets the translated text size percentage (50 to 150)."""
            gui = store._renpy_translator_gui
            try:
                percent = int(round(float(percent)))
            except (TypeError, ValueError):
                return
            percent = max(
                gui.TRANSLATED_FONT_SIZE_MIN,
                min(gui.TRANSLATED_FONT_SIZE_MAX, percent)
            )
            self._setting["translatedTextFontSizePercent"] = percent
            self._save_setting()

        def step_translated_font_size(self, delta):
            try:
                delta = int(delta)
            except (TypeError, ValueError):
                return
            self.set_translated_font_size(
                self.translated_font_size_percent + delta
            )

        def _translated_text_size_tag(self):
            """Returns a relative Ren'Py size tag for translated text."""
            percent = self.translated_font_size_percent
            if percent == 100:
                return ""
            base = 0
            try:
                base = int(store.style.say_dialogue.size)
            except Exception:
                base = 0
            if base <= 0:
                try:
                    base = int(store.style.default.size)
                except Exception:
                    base = 30
            delta = int(round(base * (percent - 100) / 100.0))
            if delta == 0:
                return ""
            return "{{size={:+d}}}".format(delta)

        def get_language_choices(self):
            return self._translator_object.get_language_choices_ru()

        def get_selected_language_code(self, field):
            if field == "gameLanguage":
                return self.game_language
            return self.direction_of_translation

        def get_language_display(self, field):
            return self._translator_object.get_lang_name_ru(
                self.get_selected_language_code(field)
            )

        def backup_database(self):
            return self._translator_object.backup_database()

        def clear_cache(self):
            self._reset_async_state(clear_failed=True)
            with self._cache_lock:
                self._replace_cache.clear()
                self._translated_outputs_cache.clear()
            return self._translator_object.clear_cache()

        @classmethod
        def _add_translated_output(cls, outputs, value):
            if not isinstance(value, str) or not value.strip():
                return
            stripped = value.strip()
            outputs.add(stripped)
            outputs.add(value)
            outputs.add(cls.quote(stripped))
            outputs.add(cls.quote(value))

        def _load_translated_outputs(self, dest):
            outputs = set()
            database = self._translator_object._database
            with self._translator_object._database_lock:
                for texts in database.values():
                    if not hasattr(texts, "values"):
                        continue
                    for dests in texts.values():
                        if not hasattr(dests, "get"):
                            continue
                        value = dests.get(dest)
                        if value is not None:
                            self._add_translated_output(outputs, value)
            with self._cache_lock:
                existing = self._translated_outputs_cache.get(dest)
                if existing is not None:
                    existing.update(outputs)
                    return existing
                self._translated_outputs_cache[dest] = outputs
            return outputs

        def _remember_translated_output(self, dest, value):
            with self._cache_lock:
                outputs = self._translated_outputs_cache.get(dest)
                if outputs is not None:
                    self._add_translated_output(outputs, value)

        @classmethod
        def _mark_character_name_translated(cls):
            try:
                cls._get_runtime_context().character_name_translated = True
            except Exception:
                pass

        @classmethod
        def _apply_character_name_font(cls, widget, translated):
            """Uses the fallback font for a translated character name widget."""
            original = getattr(
                widget, "_renpy_translator_original_style", None
            )
            if not translated:
                if original is not None:
                    restore_style = original
                    try:
                        current_style = getattr(widget, "style", None)
                        if (
                            (current_style is not None)
                            and (current_style.prefix != original.prefix)
                        ):
                            restore_style = original.copy()
                            restore_style.set_prefix(current_style.prefix)
                    except Exception:
                        restore_style = original
                    try:
                        widget.style = restore_style
                    except Exception:
                        return
                    try:
                        del widget._renpy_translator_original_style
                    except Exception:
                        pass
                return
            try:
                if not renpy.loadable(cls._FONT_FALLBACK):
                    return
            except Exception:
                return
            try:
                current_style = getattr(widget, "style", None)
                if original is None:
                    original = current_style
                    widget._renpy_translator_original_style = original
                style = original.copy()
                try:
                    if current_style is not None:
                        style.set_prefix(current_style.prefix)
                except Exception:
                    pass
                style.font = cls._FONT_FALLBACK
                widget.style = style
            except Exception:
                pass

        def _call_previous_replace_text(self, text):
            previous = getattr(self, "_previous_replace_text", None)
            if not callable(previous):
                return text
            if getattr(previous, "__self__", None) is self:
                return text
            if getattr(previous, "__func__", None) is getattr(
                self.replace_text, "__func__", None
            ):
                return text
            try:
                replaced = previous(text)
            except Exception:
                return text
            if isinstance(replaced, str):
                return replaced
            return text

        def replace_text(self, text):
            """config.replace_text hook for all non-dialogue display strings."""
            # Input fields are excluded because per-character translation would
            # corrupt names and other typed values.
            if self._in_input_context():
                return text
            text = self._call_previous_replace_text(text)
            if not self._translator_switcher:
                return text
            if not isinstance(text, str):
                return text

            is_name_context = self._in_character_name_context()
            if not self.translate_character_name and is_name_context:
                return text

            stripped = text.strip()
            if not any(ch.isalpha() for ch in stripped):
                return text
            if stripped in self._replace_skip_texts:
                return text

            cached = None
            with self._cache_lock:
                cached = self._replace_cache.get(text)
            if cached is not None:
                if is_name_context and (cached != text):
                    self._mark_character_name_translated()
                return cached

            try:
                dest = self.direction_of_translation
                src = self.game_language
                with self._cache_lock:
                    outputs = self._translated_outputs_cache.get(dest)
                if outputs is None:
                    outputs = self._load_translated_outputs(dest)
                with self._cache_lock:
                    if (text in outputs) or (stripped in outputs):
                        self._replace_cache[text] = text
                        return text
                result = self._translator_object.get_cached_translation(
                    stripped, dest, src
                )
            except Exception:
                with self._cache_lock:
                    self._replace_cache[text] = text
                return text

            if (not result) or (not isinstance(result, str)):
                # Unknown text: queue it and keep showing the original until
                # the background worker receives the translation.
                try:
                    self._enqueue_translation(text, dest, src)
                except Exception:
                    pass
                return text
            if result.strip() == stripped:
                with self._cache_lock:
                    self._replace_cache[text] = text
                self._remember_translated_output(dest, result)
                return text

            leading = text[:len(text) - len(text.lstrip())]
            trailing = text[len(text.rstrip()):]
            translated = leading + result.strip() + trailing
            with self._cache_lock:
                self._replace_cache[text] = translated
                self._add_translated_output(outputs, result)
            if is_name_context and (translated != text):
                self._mark_character_name_translated()
            return translated

        def _say_allow_dismiss(self):
            """Blocks dismissing dialogue while the translator panel is open."""
            if self._gui.show:
                return False
            previous = getattr(self, "_previous_say_allow_dismiss", None)
            if callable(previous):
                if getattr(previous, "__self__", None) is self:
                    return True
                try:
                    return bool(previous())
                except Exception:
                    return True
            return True

        def __call__(self, text, _update_on_hdd=True, **extra_kwargs):
            if not self._translator_switcher:
                return text

            if isinstance(text, bytes):
                text = text.decode("utf_8", "ignore")
            elif not isinstance(text, str):
                return text

            if not text.strip():
                return text

            try:
                clean_text = self.unquote(text)
                if not clean_text.strip():
                    return text
                dest = self.direction_of_translation
                error_seq = self._translator_object.get_web_error_seq()
                params = {
                    "text": clean_text,
                    "dest": dest,
                    "src": self.game_language,
                    "_update_on_hdd": _update_on_hdd
                }
                result = self._translator_object.translate(**params)
            except Exception:
                try:
                    self._mark_service_error()
                except Exception:
                    pass
                return text

            if (
                self._translator_object.get_web_error_seq() != error_seq
            ) or (not result):
                try:
                    self._mark_service_error()
                except Exception:
                    pass
                return text
            self._remember_translated_output(dest, result)
            translated = self.quote(result)
            try:
                size_tag = self._translated_text_size_tag()
            except Exception:
                size_tag = ""
            return size_tag + translated

        @staticmethod
        def _substitute(s, scope=None):
            """Substitutes variables in a text string."""
            result = renpy.substitutions.substitute(
                s,
                scope=scope,
                force=True,
                translate=False
            )
            if isinstance(result, (bytes, str)):
                return result
            return result[0]

        @classmethod
        def unquote(cls, s, scope=None):
            """Converts formatted Ren'Py text into plain text."""
            try:
                s = cls._substitute(s, scope)
            except (KeyError, ValueError):
                pass
            try:
                s %= renpy.tag_quoting_dict
            except (KeyError, ValueError):
                pass
            return renpy.translation.dialogue.notags_filter(s)

        @staticmethod
        def quote(s):
            """Escapes Ren'Py special characters: '{', '[', and '%'."""
            for old, new in (("{", "{{"), ("[", "[["), ("%", "%%")):
                s = s.replace(old, new)
            return s

        @property
        def game_language(self):
            """Source language: user choice, game language, then English."""
            selected = self._setting["gameLanguage"]
            cache_key = ("game", selected, _preferences.language)
            cached = self._resolved_languages_cache.get(cache_key)
            if cached is not None:
                return cached

            if selected is not None:
                try:
                    code = self._translator_object.get_lang_code(selected)
                except Exception:
                    pass
                else:
                    self._resolved_languages_cache[cache_key] = code
                    return code

            code = self.detect_game_language_code()
            if not code:
                code = self._translator_object.get_lang_code("English")
            self._resolved_languages_cache[cache_key] = code
            return code

        @property
        def direction_of_translation(self):
            """Target language: user choice, system locale, then Russian."""
            selected = self._setting["directionOfTranslation"]
            cache_key = ("direction", selected)
            cached = self._resolved_languages_cache.get(cache_key)
            if cached is not None:
                return cached

            if selected is not None:
                try:
                    code = self._translator_object.get_lang_code(selected)
                except Exception:
                    pass
                else:
                    self._resolved_languages_cache[cache_key] = code
                    return code

            try:
                code = self.detect_os_language_code()
            except Exception:
                code = None
            if not code:
                code = self._translator_object.get_lang_code("Russian")
            self._resolved_languages_cache[cache_key] = code
            return code

        def detect_game_language_code(self):
            if not _preferences.language:
                return None
            try:
                return self._translator_object.get_lang_code(
                    _preferences.language
                )
            except Exception:
                return None

        def detect_os_language_code(self):
            if renpy.version(tuple=True) < (7, 1, 2):
                return None
            locale, region = renpy.translation.detect_user_locale()
            lang_name = None
            if locale is not None:
                lang_name = config.locale_to_language_function(
                    locale, region
                )
            for variant in (locale, region, lang_name):
                if not variant:
                    continue
                try:
                    return self._translator_object.get_lang_code(variant)
                except Exception:
                    continue
            return None

    RenpyTranslator.turn_on()
