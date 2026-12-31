
init -38:

    screen renpy_translator_panel_scroll():
        style_prefix "renpy_translator"

        hbox:
            xfill True
            yfill True
            spacing _renpy_translator_gui.row_spacing

            viewport id "translator_scroll":
                xsize _renpy_translator_gui.scroll_content_width
                yfill True
                mousewheel True
                draggable True
                arrowkeys True
                pagekeys True
                has vbox
                spacing _renpy_translator_gui.row_spacing
                transclude

            vbar value YScrollValue("translator_scroll"):
                style "renpy_translator_vbar"
                yfill True

    screen renpy_translator_main_page():
        style_prefix "renpy_translator"

        use renpy_translator_panel_scroll:
            text "RenpyTranslator" style "renpy_translator_label_text"
            text "Перевод Google" style "renpy_translator_hint_text"

            null height _renpy_translator_gui.row_spacing

            textbutton ("Приостановить перевод" if renpy_translator._translator_switcher else "Включить перевод"):
                action ToggleField(renpy_translator, "_translator_switcher")

            textbutton ("Перевод имён персонажей: вкл" if renpy_translator.translate_character_name else "Перевод имён персонажей: выкл"):
                action ToggleField(renpy_translator, "translate_character_name")

            $ source_name = renpy_translator.get_language_display("gameLanguage")
            $ target_name = renpy_translator.get_language_display("directionOfTranslation")

            button:
                style "renpy_translator_button"
                action Function(renpy_translator._gui.set_page, "source")
                vbox:
                    xfill True
                    spacing 2
                    text "Язык оригинала" style "renpy_translator_hint_text"
                    text source_name style "renpy_translator_button_text"

            button:
                style "renpy_translator_button"
                action Function(renpy_translator._gui.set_page, "target")
                vbox:
                    xfill True
                    spacing 2
                    text "Язык перевода" style "renpy_translator_hint_text"
                    text target_name style "renpy_translator_button_text"

            $ _font_size = renpy_translator.translated_font_size_percent
            $ _font_text = "{}%".format(_font_size)

            hbox:
                xfill True
                spacing _renpy_translator_gui.row_spacing

                text "Шрифт перевода" style "renpy_translator_hint_text":
                    yalign 0.5

                textbutton "−":
                    style "renpy_translator_button"
                    xfill False
                    xminimum 84
                    text_align 0.5
                    sensitive _font_size > _renpy_translator_gui.TRANSLATED_FONT_SIZE_MIN
                    action Function(
                        renpy_translator.step_translated_font_size,
                        -_renpy_translator_gui.TRANSLATED_FONT_SIZE_STEP
                    )

                text _font_text style "renpy_translator_button_text":
                    xsize 130
                    text_align 0.5

                textbutton "+":
                    style "renpy_translator_button"
                    xfill False
                    xminimum 84
                    text_align 0.5
                    sensitive _font_size < _renpy_translator_gui.TRANSLATED_FONT_SIZE_MAX
                    action Function(
                        renpy_translator.step_translated_font_size,
                        _renpy_translator_gui.TRANSLATED_FONT_SIZE_STEP
                    )

                if _font_size != _renpy_translator_gui.TRANSLATED_FONT_SIZE_DEFAULT:
                    textbutton "Сброс":
                        style "renpy_translator_button"
                        xfill False
                        xminimum 120
                        text_align 0.5
                        action Function(
                            renpy_translator.set_translated_font_size,
                            _renpy_translator_gui.TRANSLATED_FONT_SIZE_DEFAULT
                        )

            null height _renpy_translator_gui.row_spacing

            textbutton "Очистить кэш переводов":
                action Function(renpy_translator._gui.set_page, "confirm_clear")

            text "Новые переводы сохраняются автоматически." style "renpy_translator_hint_text"

    screen renpy_translator_language_page(field, title):
        style_prefix "renpy_translator"

        vbox:
            xfill True
            yfill True
            spacing _renpy_translator_gui.row_spacing

            text title style "renpy_translator_label_text"

            textbutton "Назад":
                action Function(renpy_translator._gui.set_page, "main")

            hbox:
                xfill True
                yfill True
                spacing _renpy_translator_gui.row_spacing

                viewport id "translator_scroll":
                    xsize _renpy_translator_gui.scroll_content_width
                    yfill True
                    mousewheel True
                    draggable True
                    arrowkeys True
                    pagekeys True
                    has vbox
                    spacing _renpy_translator_gui.row_spacing

                    $ selected_code = renpy_translator.get_selected_language_code(field)

                    for code, name_ru in renpy_translator.get_language_choices():
                        textbutton name_ru:
                            action Function(renpy_translator._gui.select_language, field, code)
                            selected (code == selected_code)

                vbar value YScrollValue("translator_scroll"):
                    style "renpy_translator_vbar"
                    yfill True

    screen renpy_translator_clear_cache_page():
        style_prefix "renpy_translator"

        use renpy_translator_panel_scroll:
            text "Очистить кэш переводов?" style "renpy_translator_label_text"
            text "Все сохранённые переводы будут удалены." style "renpy_translator_text"

            null height _renpy_translator_gui.row_spacing

            textbutton "Да, очистить":
                action [
                    Function(renpy_translator.clear_cache),
                    Function(renpy_translator._gui.set_page, "main")
                ]

            textbutton "Отмена":
                action Function(renpy_translator._gui.set_page, "main")

    screen renpy_translator_gui():
        tag renpy_translator_screen
        zorder 90
        # While open the panel is modal, so no click or key reaches dialogue.
        modal renpy_translator._gui.show

        if renpy_translator._gui.show:
            # This invisible full-screen button absorbs taps outside the panel.
            button:
                style "renpy_translator_backdrop"
                xysize (config.screen_width, config.screen_height)
                action NullAction()

            key "game_menu" action Function(renpy_translator._gui.toggle_show)

            window:
                style "renpy_translator_window"
                xpos _renpy_translator_gui.panel_xoffset
                ypos _renpy_translator_gui.panel_yoffset
                xysize (_renpy_translator_gui.panel_width, _renpy_translator_gui.panel_height)

                if renpy_translator._gui.page == "source":
                    use renpy_translator_language_page("gameLanguage", "Выберите язык оригинала")
                elif renpy_translator._gui.page == "target":
                    use renpy_translator_language_page("directionOfTranslation", "Выберите язык перевода")
                elif renpy_translator._gui.page == "confirm_clear":
                    use renpy_translator_clear_cache_page
                else:
                    use renpy_translator_main_page

    screen renpy_translator_gear_button():
        zorder 100

        $ _gear_size = _renpy_translator_gui.gear_button_size

        button:
            xpos _renpy_translator_gui.gear_button_margin
            ypos _renpy_translator_gui.gear_button_margin
            xysize (_gear_size, _gear_size)
            background Solid("#00000080")
            hover_background Solid("#000000c8")
            action Function(renpy_translator._gui.toggle_show)
            text "⚙":
                align (0.5, 0.5)
                font "RenpyTranslatorOtherFiles/DejaVuSans.ttf"
                size _renpy_translator_gui.gear_button_font_size
                color "#ffffff"
