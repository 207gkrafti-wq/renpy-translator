
init -37 python in _renpy_translator_gui:

    class GUI(SingleTone):
        """Holds the panel page and visibility state."""

        PAGES = frozenset(("main", "source", "target", "confirm_clear"))

        def __init__(self, translator):
            if self.initialized:
                return
            self._translator = translator
            self._page = "main"
            self.initialized = True

        @property
        def page(self):
            return self._page

        def set_page(self, page):
            if page in self.PAGES:
                self._page = page

        def select_language(self, field, code):
            self._translator.set_language(field, code)
            self._page = "main"

        @property
        def show(self):
            """Whether the settings panel is currently visible."""
            name = self.get_persistent_name("show")
            if getattr(persistent, name) is None:
                setattr(persistent, name, False)
            return getattr(persistent, name)

        @show.setter
        def show(self, new_status):
            new_status = bool(new_status)
            if new_status != self.show:
                name = self.get_persistent_name("show")
                setattr(persistent, name, new_status)
            self._sync_modal()

        def _sync_modal(self):
            """Keeps an already displayed panel screen modal in sync."""
            try:
                screen = renpy.get_screen("renpy_translator_gui")
            except Exception:
                screen = None
            if screen is not None:
                screen.modal = bool(self.show)

        def toggle_show(self):
            """Toggles the overlay panel without entering the game menu."""
            self._page = "main"
            self.show = not self.show

        @staticmethod
        def get_persistent_name(name):
            return "renpy_translator_{0}".format(name)
