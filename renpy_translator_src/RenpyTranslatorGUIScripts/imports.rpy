
init -40 python in _renpy_translator_gui:

    import store
    from store import persistent

    _ui_width = int(store.config.screen_width)
    _ui_height = int(store.config.screen_height)

    # A compact gear button sits in the top-left corner. The panel starts to
    # its right, so the button stays visible and tappable at all times.
    gear_button_size = max(56, int(round(_ui_height * 0.065)))
    gear_button_font_size = int(round(gear_button_size * 0.58))
    gear_button_margin = 10

    panel_xoffset = gear_button_size + gear_button_margin + 10
    panel_yoffset = gear_button_margin
    panel_width = min(
        _ui_width - panel_xoffset - gear_button_margin,
        max(360, int(round(_ui_width * 0.72)))
    )
    panel_width = max(200, panel_width)
    panel_height = min(
        _ui_height - panel_yoffset - gear_button_margin,
        max(260, int(round(_ui_height * 0.80)))
    )
    panel_height = max(180, panel_height)

    # Touch-friendly metrics derived from the current screen size.
    base_font_size = max(20, int(round(_ui_height * 0.0375)))
    label_font_size = int(round(base_font_size * 1.12))
    hint_font_size = max(16, int(round(base_font_size * 0.78)))
    button_xpadding = max(12, int(round(_ui_width * 0.012)))
    button_ypadding = max(8, int(round(_ui_height * 0.014)))
    panel_padding = max(14, int(round(_ui_width * 0.016)))
    row_spacing = max(5, int(round(_ui_height * 0.009)))
    scrollbar_width = max(30, int(round(_ui_width * 0.028)))
    # Keep the wide touch scrollbar inside the panel width.
    scroll_content_width = max(
        100,
        panel_width - 2 * panel_padding - scrollbar_width - row_spacing
    )

    # Translated game text size is a percentage of the base size. These values
    # only scale translated dialogue and menus, never the panel itself.
    TRANSLATED_FONT_SIZE_DEFAULT = 100
    TRANSLATED_FONT_SIZE_MIN = 50
    TRANSLATED_FONT_SIZE_MAX = 150
    TRANSLATED_FONT_SIZE_STEP = 5

    SingleTone = store.renpy_translator_preinit.SingleTone
