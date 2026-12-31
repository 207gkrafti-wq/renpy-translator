
init -39:

    style renpy_translator_text is default:
        font "RenpyTranslatorOtherFiles/DejaVuSans.ttf"
        size _renpy_translator_gui.base_font_size
        color "#eef3fb"

    style renpy_translator_label_text is renpy_translator_text:
        size _renpy_translator_gui.label_font_size
        color "#ffffff"

    style renpy_translator_hint_text is renpy_translator_text:
        size _renpy_translator_gui.hint_font_size
        color "#a9b6c9"

    style renpy_translator_button is default:
        xfill True
        background Solid("#ffffff12")
        hover_background Solid("#ffffff28")
        selected_background Solid("#2f6fd066")
        selected_hover_background Solid("#3f82e884")
        insensitive_background Solid("#ffffff08")
        xpadding _renpy_translator_gui.button_xpadding
        ypadding _renpy_translator_gui.button_ypadding

    style renpy_translator_button_text is renpy_translator_text:
        color "#eef3fb"
        hover_color "#ffffff"
        selected_color "#ffffff"
        insensitive_color "#667386"

    style renpy_translator_window is default:
        background Solid("#101623f2")
        xpadding _renpy_translator_gui.panel_padding
        ypadding _renpy_translator_gui.panel_padding

    style renpy_translator_vbar is vscrollbar:
        xsize _renpy_translator_gui.scrollbar_width
        unscrollable "hide"
        base_bar Solid("#ffffff18")
        thumb Solid("#8ab4f8e6")
        hover_thumb Solid("#b6d2ff")
        thumb_offset 2

    style renpy_translator_backdrop is default:
        background None
        hover_background None
        xpadding 0
        ypadding 0
