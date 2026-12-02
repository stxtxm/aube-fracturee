extends RefCounted
## Style visuel unique du jeu (« nuit d'aube » : indigo profond, liserés dorés,
## texte crème) et petites fabriques de widgets. Toute l'interface passe par ici
## pour rester cohérente : changer une couleur ici la change partout.

const NIGHT := Color("#0b0f24")
const PANEL := Color("#141b3d")
const PANEL_LIGHT := Color("#22306a")
const PANEL_PRESSED := Color("#33458f")
const BORDER := Color("#d9b45a")
const BORDER_SOFT := Color("#6c6a8e")
const GOLD := Color("#efc75e")
const GOLD_LIGHT := Color("#ffe6a3")
const TEXT := Color("#f8f1e0")
const TEXT_DIM := Color("#aab3d4")
const HP_GREEN := Color("#6fd37a")
const HP_YELLOW := Color("#f2c14e")
const HP_RED := Color("#e5534b")
const AP := Color("#ffb347")
const XP := Color("#6db7ff")
const DAWN_PINK := Color("#ff9fb0")
const BAD := Color("#ff6b6b")
const GOOD := Color("#7ef59b")


static func panel_style(bg: Color = PANEL, border: Color = BORDER, radius: int = 10, width: int = 2, alpha: float = 0.94) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = Color(bg.r, bg.g, bg.b, alpha)
	style.border_color = border
	style.set_border_width_all(width)
	style.set_corner_radius_all(radius)
	style.content_margin_left = 14
	style.content_margin_right = 14
	style.content_margin_top = 10
	style.content_margin_bottom = 10
	style.shadow_color = Color(0, 0, 0, 0.45)
	style.shadow_size = 6
	style.shadow_offset = Vector2(0, 3)
	style.anti_aliasing = true
	return style


static func build() -> Theme:
	var theme := Theme.new()
	theme.default_font_size = 19
	theme.set_color("font_color", "Label", TEXT)
	theme.set_color("font_shadow_color", "Label", Color(0, 0, 0, 0.6))
	theme.set_constant("shadow_offset_x", "Label", 1)
	theme.set_constant("shadow_offset_y", "Label", 2)
	theme.set_color("default_color", "RichTextLabel", TEXT)
	theme.set_color("font_shadow_color", "RichTextLabel", Color(0, 0, 0, 0.6))
	theme.set_constant("shadow_offset_x", "RichTextLabel", 1)
	theme.set_constant("shadow_offset_y", "RichTextLabel", 2)
	theme.set_stylebox("panel", "PanelContainer", panel_style())
	theme.set_stylebox("panel", "Panel", panel_style())
	theme.set_stylebox("normal", "Button", panel_style(NIGHT, BORDER, 9, 2))
	theme.set_stylebox("hover", "Button", panel_style(PANEL_LIGHT, GOLD_LIGHT, 9, 2))
	theme.set_stylebox("pressed", "Button", panel_style(PANEL_PRESSED, GOLD_LIGHT, 9, 3))
	theme.set_stylebox("focus", "Button", _focus_style())
	theme.set_stylebox("disabled", "Button", panel_style(Color(0.06, 0.08, 0.16), BORDER_SOFT, 9, 2, 0.72))
	theme.set_color("font_color", "Button", TEXT)
	theme.set_color("font_hover_color", "Button", GOLD_LIGHT)
	theme.set_color("font_focus_color", "Button", GOLD_LIGHT)
	theme.set_color("font_pressed_color", "Button", Color.WHITE)
	theme.set_color("font_disabled_color", "Button", Color(0.56, 0.6, 0.7, 0.75))
	theme.set_font_size("font_size", "Button", 19)
	theme.set_stylebox("grabber_area", "HSlider", _bar_style(GOLD, 4))
	theme.set_stylebox("grabber_area_highlight", "HSlider", _bar_style(GOLD_LIGHT, 4))
	theme.set_stylebox("slider", "HSlider", _bar_style(Color("#2a3157"), 4))
	return theme


static func _focus_style() -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.draw_center = false
	style.border_color = GOLD_LIGHT
	style.set_border_width_all(3)
	style.set_corner_radius_all(11)
	style.expand_margin_left = 3
	style.expand_margin_right = 3
	style.expand_margin_top = 3
	style.expand_margin_bottom = 3
	return style


static func _bar_style(color: Color, radius: int) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = color
	style.set_corner_radius_all(radius)
	style.content_margin_top = 3
	style.content_margin_bottom = 3
	return style


static func label(text: String, size: int = 19, color: Color = TEXT) -> Label:
	var node := Label.new()
	node.text = text
	node.add_theme_font_size_override("font_size", size)
	node.add_theme_color_override("font_color", color)
	node.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return node


static func outlined(node: Label, outline: int = 6, color: Color = NIGHT) -> Label:
	node.add_theme_constant_override("outline_size", outline)
	node.add_theme_color_override("font_outline_color", color)
	return node


static func button(text: String, min_size: Vector2 = Vector2(0, 52), font_size: int = 19) -> Button:
	var node := Button.new()
	node.text = text
	node.custom_minimum_size = min_size
	node.add_theme_font_size_override("font_size", font_size)
	node.focus_mode = Control.FOCUS_ALL
	return node


## Barre de jauge stylée (PV, XP…).
static func bar(fill: Color, height: int = 14) -> ProgressBar:
	var node := ProgressBar.new()
	node.show_percentage = false
	node.custom_minimum_size = Vector2(0, height)
	node.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var background := StyleBoxFlat.new()
	background.bg_color = Color("#0a0d1e")
	background.border_color = Color("#3c4675")
	background.set_border_width_all(1)
	background.set_corner_radius_all(height / 2)
	node.add_theme_stylebox_override("background", background)
	node.add_theme_stylebox_override("fill", _fill(fill, height))
	return node


static func _fill(color: Color, height: int) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = color
	style.set_corner_radius_all(height / 2)
	style.border_color = color.lightened(0.35)
	style.border_width_top = 2 if height >= 10 else 1
	return style


static func hp_color(ratio: float) -> Color:
	if ratio <= 0.25:
		return HP_RED
	if ratio <= 0.55:
		return HP_YELLOW
	return HP_GREEN


static func tint_bar(node: ProgressBar, color: Color) -> void:
	var height := int(node.custom_minimum_size.y)
	node.add_theme_stylebox_override("fill", _fill(color, maxi(height, 2)))


static func place(control: Control, anchors: Rect2, offsets: Rect2) -> void:
	control.anchor_left = anchors.position.x
	control.anchor_top = anchors.position.y
	control.anchor_right = anchors.size.x
	control.anchor_bottom = anchors.size.y
	control.offset_left = offsets.position.x
	control.offset_top = offsets.position.y
	control.offset_right = offsets.size.x
	control.offset_bottom = offsets.size.y
