extends Button

const UiStyle = preload("res://scripts/ui_style.gd")
const BOLD_FONT = preload("res://fonts/LiberationSerif-Bold.ttf")

var unit
var is_enemy := false
var targetable := false
var active := false

var portrait: TextureRect
var name_label: Label
var role_label: Label
var hp_bar: ProgressBar
var hp_label: Label
var mp_bar: ProgressBar
var mp_label: Label
var marker: Label


func setup(unit_ref, enemy: bool) -> void:
    unit = unit_ref
    is_enemy = enemy
    text = ""
    focus_mode = Control.FOCUS_NONE
    mouse_filter = Control.MOUSE_FILTER_IGNORE
    mouse_default_cursor_shape = Control.CURSOR_ARROW
    action_mode = BaseButton.ACTION_MODE_BUTTON_PRESS
    clip_contents = true
    if is_enemy:
        custom_minimum_size = Vector2(190, 252)
    else:
        custom_minimum_size = Vector2(258, 146)
    _build()
    _set_mouse_ignore(self)
    refresh(false)


func _build() -> void:
    var margin := MarginContainer.new()
    add_child(margin)
    margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    margin.add_theme_constant_override("margin_left", 10)
    margin.add_theme_constant_override("margin_right", 10)
    margin.add_theme_constant_override("margin_top", 9)
    margin.add_theme_constant_override("margin_bottom", 9)
    if is_enemy:
        _build_enemy(margin)
    else:
        _build_hero(margin)


func _build_enemy(parent: Control) -> void:
    var col := VBoxContainer.new()
    col.add_theme_constant_override("separation", 4)
    parent.add_child(col)

    portrait = TextureRect.new()
    portrait.texture = load(unit.portrait)
    portrait.custom_minimum_size = Vector2(0, 146)
    portrait.size_flags_vertical = Control.SIZE_EXPAND_FILL
    portrait.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
    portrait.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
    portrait.clip_contents = true
    col.add_child(portrait)

    var name_row := HBoxContainer.new()
    name_row.add_theme_constant_override("separation", 4)
    col.add_child(name_row)
    name_label = _label(unit.display_name, 17, UiStyle.INK)
    name_label.add_theme_font_override("font", BOLD_FONT)
    name_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    name_label.clip_text = true
    name_row.add_child(name_label)
    marker = _label("•", 11, UiStyle.GOLD_BRIGHT)
    marker.visible = false
    name_row.add_child(marker)

    hp_label = _label("PV", 9, UiStyle.MUTED)
    col.add_child(hp_label)
    hp_bar = _make_bar(UiStyle.RED, 11)
    col.add_child(hp_bar)


func _build_hero(parent: Control) -> void:
    var row := HBoxContainer.new()
    row.add_theme_constant_override("separation", 10)
    parent.add_child(row)

    portrait = TextureRect.new()
    portrait.texture = load(unit.portrait)
    portrait.custom_minimum_size = Vector2(72, 100)
    portrait.size_flags_vertical = Control.SIZE_EXPAND_FILL
    portrait.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
    portrait.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
    portrait.clip_contents = true
    row.add_child(portrait)

    var col := VBoxContainer.new()
    col.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    col.add_theme_constant_override("separation", 2)
    row.add_child(col)

    var name_row := HBoxContainer.new()
    name_row.add_theme_constant_override("separation", 3)
    col.add_child(name_row)
    name_label = _label(unit.display_name, 19, UiStyle.INK)
    name_label.add_theme_font_override("font", BOLD_FONT)
    name_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    name_row.add_child(name_label)
    marker = _label("•", 10, UiStyle.GOLD_BRIGHT)
    marker.visible = false
    name_row.add_child(marker)

    role_label = _label(unit.role.to_upper(), 9, UiStyle.MUTED)
    col.add_child(role_label)

    var spacer := Control.new()
    spacer.size_flags_vertical = Control.SIZE_EXPAND_FILL
    col.add_child(spacer)

    hp_label = _label("PV", 9, UiStyle.MUTED)
    col.add_child(hp_label)
    hp_bar = _make_bar(UiStyle.GREEN, 10)
    col.add_child(hp_bar)

    mp_label = _label("MP", 9, UiStyle.MUTED)
    col.add_child(mp_label)
    mp_bar = _make_bar(UiStyle.BLUE, 7)
    col.add_child(mp_bar)


func _label(text: String, size: int, color: Color) -> Label:
    var label := Label.new()
    label.text = text
    label.add_theme_font_size_override("font_size", size)
    label.add_theme_color_override("font_color", color)
    label.mouse_filter = Control.MOUSE_FILTER_IGNORE
    return label


func _make_bar(color: Color, height: int) -> ProgressBar:
    var bar := ProgressBar.new()
    bar.show_percentage = false
    bar.custom_minimum_size = Vector2(0, height)
    bar.add_theme_stylebox_override("background", UiStyle.bar_background())
    bar.add_theme_stylebox_override("fill", UiStyle.bar_fill(color))
    bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
    bar.max_value = 1
    bar.value = 1
    return bar


func _set_mouse_ignore(node: Node) -> void:
    if node is Control:
        node.mouse_filter = Control.MOUSE_FILTER_IGNORE
    for child in node.get_children():
        _set_mouse_ignore(child)


func refresh(is_active: bool) -> void:
    active = is_active
    marker.visible = is_active and unit.is_alive()

    hp_bar.max_value = unit.max_hp
    hp_bar.value = unit.hp
    hp_label.text = "PV %d / %d" % [unit.hp, unit.max_hp]

    if not is_enemy:
        mp_bar.max_value = max(1, unit.max_mp)
        mp_bar.value = unit.mp
        mp_label.text = "MP %d / %d" % [unit.mp, unit.max_mp]
        var role_text: String = unit.role.to_upper()
        if not unit.is_alive():
            role_text = "K.O."
            role_label.add_theme_color_override("font_color", UiStyle.RED)
        elif unit.guarding:
            role_text += " · GARDE"
            role_label.add_theme_color_override("font_color", UiStyle.TEAL)
        else:
            role_label.add_theme_color_override("font_color", UiStyle.MUTED)
        role_label.text = role_text
        var color := UiStyle.GREEN
        if unit.hp_ratio() <= 0.28:
            color = UiStyle.RED
        elif unit.hp_ratio() <= 0.55:
            color = UiStyle.GOLD
        hp_bar.add_theme_stylebox_override("fill", UiStyle.bar_fill(color))

    if unit.is_alive():
        self_modulate = Color.WHITE
        name_label.add_theme_color_override(
            "font_color", UiStyle.GOLD_BRIGHT if is_active else UiStyle.INK
        )
    else:
        self_modulate = Color(0.58, 0.58, 0.64, 0.85)
        name_label.add_theme_color_override("font_color", UiStyle.DIM)
        focus_mode = Control.FOCUS_NONE
        mouse_filter = Control.MOUSE_FILTER_IGNORE

    _apply_styles()


func _apply_styles() -> void:
    var border: Color = UiStyle.BORDER
    var width := 1
    if active:
        border = UiStyle.GOLD
        width = 2
    if targetable:
        border = UiStyle.TEAL
        width = 2
    var bg := 0.88 if is_enemy else 0.8
    var normal := UiStyle.panel(Color(0.03, 0.042, 0.068, bg), border, 10, width)
    normal.content_margin_left = 8
    normal.content_margin_right = 8
    normal.content_margin_top = 6
    normal.content_margin_bottom = 6
    var hover := UiStyle.panel(
        Color(0.055, 0.075, 0.11, min(1.0, bg + 0.06)),
        UiStyle.TEAL if targetable else UiStyle.GOLD,
        10,
        2
    )
    var pressed := UiStyle.panel(Color(0.08, 0.09, 0.13, 0.96), UiStyle.GOLD_BRIGHT, 10, 2)
    var disabled := UiStyle.panel(Color(0.03, 0.042, 0.068, bg), UiStyle.BORDER_SOFT, 10, 1)
    add_theme_stylebox_override("normal", normal)
    add_theme_stylebox_override("hover", hover)
    add_theme_stylebox_override("pressed", pressed)
    add_theme_stylebox_override("focus", UiStyle.focus_ring())
    add_theme_stylebox_override("disabled", disabled)


func set_targetable(value: bool) -> void:
    targetable = value and unit.is_alive()
    if targetable:
        focus_mode = Control.FOCUS_ALL
        mouse_filter = Control.MOUSE_FILTER_STOP
        mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
    else:
        focus_mode = Control.FOCUS_NONE
        mouse_filter = Control.MOUSE_FILTER_IGNORE
        mouse_default_cursor_shape = Control.CURSOR_ARROW
        if has_focus():
            release_focus()
    _apply_styles()
