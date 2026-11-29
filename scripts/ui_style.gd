extends RefCounted

const INK = Color("#f1e7d3")
const MUTED = Color("#a79c89")
const DIM = Color("#6f6658")
const GOLD = Color("#d9b56b")
const GOLD_BRIGHT = Color("#f0cf8a")
const TEAL = Color("#69c8c1")
const RED = Color("#d76b6b")
const GREEN = Color("#86c47e")
const BLUE = Color("#7fa8d9")
const VOID = Color("#070a10")
const PANEL = Color(0.035, 0.045, 0.072, 0.9)
const PANEL_SOFT = Color(0.045, 0.06, 0.09, 0.76)
const BORDER = Color(0.52, 0.44, 0.29, 0.6)
const BORDER_SOFT = Color(0.35, 0.33, 0.28, 0.45)


static func panel(bg: Color, border: Color, radius: int, width: int) -> StyleBoxFlat:
    var style := StyleBoxFlat.new()
    style.bg_color = bg
    style.border_color = border
    style.set_border_width_all(width)
    style.set_corner_radius_all(radius)
    style.content_margin_left = 12
    style.content_margin_right = 12
    style.content_margin_top = 8
    style.content_margin_bottom = 8
    return style


static func focus_ring() -> StyleBoxFlat:
    var style := StyleBoxFlat.new()
    style.bg_color = Color(0, 0, 0, 0)
    style.border_color = GOLD_BRIGHT
    style.set_border_width_all(2)
    style.set_corner_radius_all(10)
    style.set_expand_margin_all(1)
    return style


static func bar_background() -> StyleBoxFlat:
    var style := StyleBoxFlat.new()
    style.bg_color = Color(0.02, 0.025, 0.04, 0.95)
    style.border_color = Color(0.22, 0.22, 0.2, 0.8)
    style.set_border_width_all(1)
    style.set_corner_radius_all(4)
    return style


static func bar_fill(color: Color) -> StyleBoxFlat:
    var style := StyleBoxFlat.new()
    style.bg_color = color
    style.set_corner_radius_all(4)
    return style
