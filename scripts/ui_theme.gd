extends RefCounted

# Palette et thèmes partagés par la carte (parchemin) et le combat (fenêtre Final Fantasy).

const INK := Color("#33261a")
const INK_SOFT := Color("#71604a")
const CREAM := Color("#fff8e7")
const CREAM_DARK := Color("#f0dfba")
const BORDER := Color("#4a3826")
const GOLD := Color("#efc75e")
const GREEN := Color("#5fb45c")
const RED := Color("#d9574f")
const BLUE := Color("#5aa9d6")

const FF_BG := Color("#121b38")
const FF_BG_DARK := Color("#0a0f24")
const FF_BG_HOVER := Color("#1d2c59")
const FF_BORDER := Color("#e8dcc2")
const FF_BORDER_GOLD := Color("#cfa44c")
const FF_TEXT := Color("#f8f4e8")
const FF_TEXT_DIM := Color("#a9b6d4")
const FF_MP := Color("#4ec0e8")


static func panel_style(bg: Color, border: Color = BORDER, radius: int = 12, width: int = 3) -> StyleBoxFlat:
    var s := StyleBoxFlat.new()
    s.bg_color = bg
    s.border_color = border
    s.set_border_width_all(width)
    s.set_corner_radius_all(radius)
    s.content_margin_left = 14
    s.content_margin_right = 14
    s.content_margin_top = 10
    s.content_margin_bottom = 10
    s.shadow_color = Color(0, 0, 0, 0.22)
    s.shadow_size = 4
    s.shadow_offset = Vector2(0, 2)
    return s


static func ff_panel_style(bg: Color = FF_BG, border: Color = FF_BORDER, radius: int = 10, width: int = 3) -> StyleBoxFlat:
    var s := StyleBoxFlat.new()
    s.bg_color = bg
    s.bg_color.a = 0.94
    s.border_color = border
    s.set_border_width_all(width)
    s.set_corner_radius_all(radius)
    s.content_margin_left = 14
    s.content_margin_right = 14
    s.content_margin_top = 10
    s.content_margin_bottom = 10
    s.shadow_color = Color(0, 0, 0, 0.45)
    s.shadow_size = 6
    s.shadow_offset = Vector2(0, 3)
    return s


static func build() -> Theme:
    var t := Theme.new()
    t.default_font_size = 20

    t.set_color("font_color", "Label", INK)
    t.set_color("font_shadow_color", "Label", Color(1, 1, 1, 0.25))
    t.set_constant("shadow_offset_x", "Label", 0)
    t.set_constant("shadow_offset_y", "Label", 1)

    t.set_stylebox("panel", "PanelContainer", panel_style(CREAM))
    t.set_stylebox("panel", "Panel", panel_style(CREAM))

    t.set_stylebox("normal", "Button", panel_style(CREAM_DARK, BORDER, 12, 3))
    t.set_stylebox("hover", "Button", panel_style(Color("#fff2cf"), BORDER, 12, 3))
    t.set_stylebox("pressed", "Button", panel_style(GOLD, BORDER, 12, 3))
    t.set_stylebox("disabled", "Button", panel_style(Color("#e6d9c2"), Color("#a89070"), 12, 3))
    t.set_stylebox("focus", "Button", StyleBoxEmpty.new())
    t.set_color("font_color", "Button", INK)
    t.set_color("font_hover_color", "Button", INK)
    t.set_color("font_pressed_color", "Button", INK)
    t.set_color("font_disabled_color", "Button", INK_SOFT)
    t.set_font_size("font_size", "Button", 22)
    return t


static func build_battle_theme() -> Theme:
    var t := Theme.new()
    t.default_font_size = 19

    t.set_color("font_color", "Label", FF_TEXT)
    t.set_color("font_shadow_color", "Label", Color(0, 0, 0, 0.65))
    t.set_constant("shadow_offset_x", "Label", 1)
    t.set_constant("shadow_offset_y", "Label", 2)

    t.set_stylebox("panel", "PanelContainer", ff_panel_style(FF_BG, FF_BORDER, 10, 3))
    t.set_stylebox("panel", "Panel", ff_panel_style(FF_BG, FF_BORDER, 10, 3))

    t.set_stylebox("normal", "Button", ff_panel_style(FF_BG_DARK, FF_BORDER_GOLD, 9, 2))
    t.set_stylebox("hover", "Button", ff_panel_style(FF_BG_HOVER, GOLD, 9, 2))
    t.set_stylebox("pressed", "Button", ff_panel_style(Color("#2d4382"), Color("#fff3bd"), 9, 3))
    t.set_stylebox("disabled", "Button", ff_panel_style(Color(0.06, 0.08, 0.16, 0.72), Color(0.45, 0.48, 0.58, 0.5), 9, 2))
    t.set_stylebox("focus", "Button", StyleBoxEmpty.new())
    t.set_color("font_color", "Button", FF_TEXT)
    t.set_color("font_hover_color", "Button", Color("#ffe99e"))
    t.set_color("font_pressed_color", "Button", Color("#ffffff"))
    t.set_color("font_disabled_color", "Button", Color(0.56, 0.6, 0.7, 0.75))
    t.set_font_size("font_size", "Button", 20)
    return t


static func hp_bar(fill: Color, height: int = 16, dark_bg: bool = false) -> ProgressBar:
    var bar := ProgressBar.new()
    bar.show_percentage = false
    bar.custom_minimum_size = Vector2(0, height)
    var bg := StyleBoxFlat.new()
    bg.bg_color = Color("#1b2138") if dark_bg else Color("#3b2c1e")
    bg.border_color = Color("#4f5d85") if dark_bg else Color("#5e4732")
    bg.set_border_width_all(1)
    bg.set_corner_radius_all(6)
    var fg := StyleBoxFlat.new()
    fg.bg_color = fill
    fg.set_corner_radius_all(6)
    bar.add_theme_stylebox_override("background", bg)
    bar.add_theme_stylebox_override("fill", fg)
    return bar


static func tint_hp(bar: ProgressBar, ratio: float) -> void:
    var color := GREEN
    if ratio <= 0.25:
        color = RED
    elif ratio <= 0.55:
        color = GOLD
    var fg := StyleBoxFlat.new()
    fg.bg_color = color
    fg.set_corner_radius_all(6)
    bar.add_theme_stylebox_override("fill", fg)


static func touch_button_style(alpha: float, active: bool = false) -> StyleBoxFlat:
    var s := StyleBoxFlat.new()
    s.bg_color = Color(0.14, 0.16, 0.24, alpha)
    s.border_color = GOLD if active else Color(1, 0.97, 0.88, 0.65)
    s.set_border_width_all(3 if active else 2)
    s.set_corner_radius_all(16)
    return s
