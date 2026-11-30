extends RefCounted

# Palette et thème partagés par la carte et le combat.

const INK := Color("#33261a")
const INK_SOFT := Color("#71604a")
const CREAM := Color("#fff8e7")
const CREAM_DARK := Color("#f0dfba")
const BORDER := Color("#4a3826")
const GOLD := Color("#efc75e")
const GREEN := Color("#5fb45c")
const RED := Color("#d9574f")
const BLUE := Color("#5aa9d6")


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
    s.shadow_color = Color(0, 0, 0, 0.18)
    s.shadow_size = 4
    s.shadow_offset = Vector2(0, 2)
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


static func hp_bar(fill: Color, height: int = 16) -> ProgressBar:
    var bar := ProgressBar.new()
    bar.show_percentage = false
    bar.custom_minimum_size = Vector2(0, height)
    var bg := StyleBoxFlat.new()
    bg.bg_color = Color("#3b2c1e")
    bg.set_corner_radius_all(8)
    var fg := StyleBoxFlat.new()
    fg.bg_color = fill
    fg.set_corner_radius_all(8)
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
    fg.set_corner_radius_all(8)
    bar.add_theme_stylebox_override("fill", fg)


static func touch_button_style(alpha: float) -> StyleBoxFlat:
    var s := StyleBoxFlat.new()
    s.bg_color = Color(0.12, 0.1, 0.08, alpha)
    s.border_color = Color(1, 0.97, 0.88, 0.6)
    s.set_border_width_all(2)
    s.set_corner_radius_all(16)
    return s
