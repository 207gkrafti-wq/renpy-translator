# -*- coding: utf-8 -*-
"""Language lookup and display helpers."""

from . import consts


def _normalize(value):
    return value.lower().strip().replace("-", "_")


def _collect_translator_names():
    names = set()
    for variants in consts.LANG_CODES.values():
        names.update(variants.keys())
    return frozenset(names)


_available_translators = _collect_translator_names()

# Build a lookup from language names and codes to canonical language names.
_lang_name_lookup = {}
for _language_name, _variants in consts.LANG_CODES.items():
    _lang_name_lookup.setdefault(_normalize(_language_name), _language_name)
    for _codes in _variants.values():
        for _code in _codes:
            _lang_name_lookup.setdefault(_normalize(_code), _language_name)


RU_LANG_NAMES = {
    'Afrikaans': 'Африкаанс',
    'Albanian': 'Албанский',
    'Amharic': 'Амхарский',
    'Arabic': 'Арабский',
    'Armenian': 'Армянский',
    'Azerbaijani': 'Азербайджанский',
    'Basque': 'Баскский',
    'Belarusian': 'Белорусский',
    'Bengali': 'Бенгальский',
    'Bosnian': 'Боснийский',
    'Bulgarian': 'Болгарский',
    'Catalan': 'Каталанский',
    'Cebuano': 'Себуанский',
    'Chinese (Simplified)': 'Китайский (упрощённый)',
    'Chinese (Traditional)': 'Китайский (традиционный)',
    'Corsican': 'Корсиканский',
    'Croatian': 'Хорватский',
    'Czech': 'Чешский',
    'Danish': 'Датский',
    'Dutch': 'Нидерландский',
    'English': 'Английский',
    'Esperanto': 'Эсперанто',
    'Estonian': 'Эстонский',
    'Finnish': 'Финский',
    'French': 'Французский',
    'Frisian': 'Фризский',
    'Galician': 'Галисийский',
    'Georgian': 'Грузинский',
    'German': 'Немецкий',
    'Greek': 'Греческий',
    'Gujarati': 'Гуджарати',
    'Haitian': 'Гаитянский креольский',
    'Hausa': 'Хауса',
    'Hawaiian': 'Гавайский',
    'Hebrew': 'Иврит',
    'Hindi': 'Хинди',
    'Hmong': 'Хмонг',
    'Hungarian': 'Венгерский',
    'Icelandic': 'Исландский',
    'Igbo': 'Игбо',
    'Indonesian': 'Индонезийский',
    'Irish': 'Ирландский',
    'Italian': 'Итальянский',
    'Japanese': 'Японский',
    'Javanese': 'Яванский',
    'Kannada': 'Каннада',
    'Kazakh': 'Казахский',
    'Khmer': 'Кхмерский',
    'Kinyarwanda': 'Киньяруанда',
    'Korean': 'Корейский',
    'Kurdish': 'Курдский',
    'Kyrgyz': 'Киргизский',
    'Lao': 'Лаосский',
    'Latin': 'Латинский',
    'Latvian': 'Латышский',
    'Lithuanian': 'Литовский',
    'Luxembourgish': 'Люксембургский',
    'Macedonian': 'Македонский',
    'Malagasy': 'Малагасийский',
    'Malay': 'Малайский',
    'Malayalam': 'Малаялам',
    'Maltese': 'Мальтийский',
    'Maori': 'Маори',
    'Marathi': 'Маратхи',
    'Mongolian': 'Монгольский',
    'Myanmar': 'Бирманский',
    'Nepali': 'Непальский',
    'Norwegian': 'Норвежский',
    'Nyanja': 'Ньянджа',
    'Odia': 'Ория',
    'Pashto': 'Пушту',
    'Persian': 'Персидский',
    'Polish': 'Польский',
    'Portuguese': 'Португальский',
    'Punjabi': 'Пенджабский',
    'Romanian': 'Румынский',
    'Russian': 'Русский',
    'Samoan': 'Самоанский',
    'Scots Gaelic': 'Шотландский гэльский',
    'Serbian': 'Сербский',
    'Sesotho': 'Сесото',
    'Shona': 'Шона',
    'Sindhi': 'Синдхи',
    'Sinhala': 'Сингальский',
    'Slovak': 'Словацкий',
    'Slovenian': 'Словенский',
    'Somali': 'Сомали',
    'Spanish': 'Испанский',
    'Sundanese': 'Сунданский',
    'Swahili': 'Суахили',
    'Swedish': 'Шведский',
    'Tagalog': 'Тагальский',
    'Tajik': 'Таджикский',
    'Tamil': 'Тамильский',
    'Tatar': 'Татарский',
    'Telugu': 'Телугу',
    'Thai': 'Тайский',
    'Turkish': 'Турецкий',
    'Turkmen': 'Туркменский',
    'Ukrainian': 'Украинский',
    'Urdu': 'Урду',
    'Uyghur': 'Уйгурский',
    'Uzbek': 'Узбекский',
    'Vietnamese': 'Вьетнамский',
    'Welsh': 'Валлийский',
    'Xhosa': 'Коса',
    'Yiddish': 'Идиш',
    'Yoruba': 'Йоруба',
    'Zulu': 'Зулу',
}


def _build_language_choices_ru():
    choices = []
    for language_name, variants in consts.LANG_CODES.items():
        google = variants.get("google")
        if google:
            choices.append((
                google[0],
                RU_LANG_NAMES.get(language_name, language_name)
            ))
    choices.sort(key=lambda item: item[1].casefold())
    return tuple(choices)


LANGUAGE_CHOICES_RU = _build_language_choices_ru()


def _require_translator(translator_name):
    if translator_name not in _available_translators:
        raise ValueError(
            "Translator '{0}' is not found.".format(translator_name)
        )


def get_languages_for_translator(translator_name):
    _require_translator(translator_name)
    for language_name, variants in consts.LANG_CODES.items():
        if translator_name in variants:
            yield language_name


def get_lang_codes_for_translator(translator_name):
    _require_translator(translator_name)
    for variants in consts.LANG_CODES.values():
        if translator_name in variants:
            yield variants[translator_name][0]


def get_lang_name(language_data):
    if not isinstance(language_data, (bytes, str)):
        raise TypeError("Language id should be a string.")
    if isinstance(language_data, bytes):
        language_data = language_data.decode("utf_8", "ignore")
    try:
        return _lang_name_lookup[_normalize(language_data)]
    except KeyError:
        raise ValueError(
            'Code "{0}" is not detected.'.format(language_data)
        )


def get_lang_name_ru(language_data):
    language_name = get_lang_name(language_data)
    return RU_LANG_NAMES.get(language_name, language_name)


def get_lang_code(language_data, translator_name):
    _require_translator(translator_name)
    language_name = get_lang_name(language_data)
    variants = consts.LANG_CODES[language_name]
    if translator_name not in variants:
        raise ValueError(
            "'{0}' translator does not support the {1} language.".format(
                translator_name,
                language_name
            )
        )
    return variants[translator_name][0]
