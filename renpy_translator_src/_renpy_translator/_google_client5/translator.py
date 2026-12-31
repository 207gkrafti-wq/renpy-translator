# -*- coding: utf-8 -*-
"""Google Translate implementation using the clients5 endpoint."""

from os import path

from .. import current_session, translator_abstract
from . import LOGGER, _paths


class Translator(translator_abstract.TranslatorAbstract):
    """Translates text through Google's lightweight clients5 API."""

    __version__ = "1.0.0"

    TRANSLATOR_NAME = "google"
    LOGGER = LOGGER.getChild("Translator")
    DATABASE_FN = path.join(_paths.DATABASE_FOLDER, "translations.json")
    LEGACY_LOCAL_DATABASE_FN = path.join(
        _paths.LEGACY_LOCAL_DATABASE_FOLDER,
        "translations.json"
    )
    URL = "https://clients5.google.com/translate_a/t"
    SYMB_LIMIT = 5000
    REQUEST_TIMEOUT = 4

    @staticmethod
    def _response_text(payload):
        result = ""
        for sentence in payload.get("sentences", ()):
            if "trans" in sentence:
                result += sentence["trans"]
        return result

    def _web_translate(self, text, dest, src):
        params = {
            "client": "dict-chrome-ex",
            "sl": self.get_lang_code(src),
            "tl": self.get_lang_code(dest),
            "q": text
        }
        request = current_session.get(
            self.URL,
            params=params,
            timeout=self.REQUEST_TIMEOUT
        )
        payload = request.json()
        if isinstance(payload, dict):
            return self._response_text(payload)
        return "".join(payload)

    def _web_translate_batch(self, texts, dest, src):
        """Translates several texts in one request, preserving their order."""
        params = [
            ("client", "dict-chrome-ex"),
            ("sl", self.get_lang_code(src)),
            ("tl", self.get_lang_code(dest)),
        ]
        params.extend(("q", text) for text in texts)
        request = current_session.get(
            self.URL,
            params=params,
            timeout=self.REQUEST_TIMEOUT
        )
        payload = request.json()

        if isinstance(payload, list):
            if len(payload) != len(texts):
                raise ValueError(
                    "Google batch response size mismatch: {0} != {1}".format(
                        len(payload), len(texts)
                    )
                )
            results = []
            for item in payload:
                if isinstance(item, str):
                    results.append(item)
                elif isinstance(item, (list, tuple)):
                    results.append("".join(
                        str(part) for part in item if part is not None
                    ))
                elif isinstance(item, dict):
                    results.append("".join(
                        str(answer.get("trans", ""))
                        for answer in item.get("sentences", ())
                    ))
                else:
                    results.append(None)
            return results

        if isinstance(payload, dict) and (len(texts) == 1):
            return [self._response_text(payload)]

        raise ValueError(
            "Unexpected Google batch response type: {0}".format(
                type(payload).__name__
            )
        )
