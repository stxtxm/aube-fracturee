extends RefCounted
## Style visuel unique du jeu (« néon sous la pluie » : encre indigo, filets cyan, or
## réservé à la lumière que vend HELIA, aux crédits et aux objectifs) et petites fabriques
## de widgets. Toute l'interface passe par ici : changer une couleur ici la change partout.

const FONT: FontFile = preload("res://assets/fonts/ChakraPetch-Medium.ttf")
const FONT_BOLD: FontFile = preload("res://assets/fonts/ChakraPetch-Bold.ttf")
const NIGHT := Color("#0a0a1c")
const PANEL := Color("#12132b")
const PANEL_LIGHT := Color("#1d2349")
const PANEL_PRESSED := Color("#11546f")
const BORDER := Color("#1c8fb5")
const BORDER_SOFT := Color("#3a3f78")
const ACCENT := Color("#2de2ff")
const HOT := Color("#ff3e98")
const GOLD := Color("#f5b04c")
const GOLD_LIGHT := Color("#ffdf9e")
const TEXT := Color("#eef4ff")
const TEXT_DIM := Color("#a3b3d9")
const HP_GREEN := Color("#4df09b")
const HP_YELLOW := Color("#ffcf4d")
const HP_RED := Color("#ff4a55")
const AP := ACCENT
const XP := Color("#a98bff")
const PRISM := Color("#ff9fd0")
const VIRUS := Color("#c77dff")
const BAD := Color("#ff6b7d")
const GOOD := Color("#63f5a8")
## Petit côté de l'écran, en unités d'interface : téléphone, puis bureau et tablette.
const SHORT_SIDE := Vector2(540.0, 720.0)


## Taille logique de la fenêtre : textes et boutons gardent une taille lisible du
## téléphone à l'écran de bureau, en portrait comme en paysage.
static func base_size(window: Vector2, density: float = 1.0) -> Vector2i:
	var short := clampf(minf(window.x, window.y) / maxf(density, 0.1), SHORT_SIDE.x, SHORT_SIDE.y)
	var long := short * 16.0 / 9.0
	return Vector2i(int(short), int(long)) if window.y > window.x else Vector2i(int(long), int(short))


## Pixels physiques par unité d'interface : la densité ne compte que sur mobile.
static func screen_density(mobile: bool) -> float:
	return DisplayServer.screen_get_dpi() / 208.0 if mobile else 1.0


## Écran de téléphone (ou petite fenêtre) : mises en page resserrées.
static func compact(size: Vector2) -> bool:
	return minf(size.x, size.y) < 620.0


static func portrait(size: Vector2) -> bool:
	return size.y > size.x


## Bandes d'écran prises en exploration : en haut (x) les plaques du HUD, en bas (y) les
## boutons tactiles du portrait. Au bord d'une carte, la caméra dépasse d'autant.
static func hud_cover(size: Vector2) -> Vector2:
	var inset := safe_insets(size)
	var tall := portrait(size)
	return Vector2(maxf(12.0, inset.y) + (216.0 if tall else 104.0), inset.w + 150.0 if tall else 0.0)


## Panneau à deux coins coupés, filet néon et halo discret de la couleur du filet.
static func panel_style(bg: Color = PANEL, border: Color = BORDER, cut: int = 12, width: int = 2, alpha: float = 0.94) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = Color(bg.r, bg.g, bg.b, alpha)
	style.border_color = border
	style.set_border_width_all(width)
	style.corner_detail = 1
	style.corner_radius_top_right = cut
	style.corner_radius_bottom_left = cut
	style.content_margin_left = 14
	style.content_margin_right = 14
	style.content_margin_top = 10
	style.content_margin_bottom = 10
	style.shadow_color = Color(border.r, border.g, border.b, 0.14)
	style.shadow_size = 8
	return style


## Bouton : comme un panneau, avec une barre lumineuse à gauche.
static func _button_style(bg: Color, bar_color: Color, alpha: float = 0.94) -> StyleBoxFlat:
	var style := panel_style(bg, bar_color, 10, 1, alpha)
	style.border_width_left = 4
	style.shadow_size = 0
	return style


static func build() -> Theme:
	# Chakra Petch n'a pas tous les symboles (◇ ♥ ☰) : la police intégrée complète.
	for font: FontFile in [FONT, FONT_BOLD]:
		font.fallbacks = [ThemeDB.fallback_font]
	var theme := Theme.new()
	theme.default_font = FONT
	theme.default_font_size = 19
	theme.set_font("bold_font", "RichTextLabel", FONT_BOLD)
	for type in ["Label", "RichTextLabel"]:
		theme.set_color("font_color" if type == "Label" else "default_color", type, TEXT)
		theme.set_color("font_shadow_color", type, Color(0, 0, 0, 0.6))
		theme.set_constant("shadow_offset_x", type, 1)
		theme.set_constant("shadow_offset_y", type, 2)
	theme.set_stylebox("panel", "PanelContainer", panel_style())
	theme.set_stylebox("panel", "Panel", panel_style())
	theme.set_stylebox("normal", "Button", _button_style(NIGHT, BORDER))
	theme.set_stylebox("hover", "Button", _button_style(PANEL_LIGHT, ACCENT))
	theme.set_stylebox("pressed", "Button", _button_style(PANEL_PRESSED, ACCENT))
	theme.set_stylebox("disabled", "Button", _button_style(NIGHT, BORDER_SOFT, 0.7))
	theme.set_stylebox("focus", "Button", _focus_style())
	theme.set_color("font_color", "Button", TEXT)
	theme.set_color("font_hover_color", "Button", Color.WHITE)
	theme.set_color("font_focus_color", "Button", Color.WHITE)
	theme.set_color("font_pressed_color", "Button", Color.WHITE)
	theme.set_color("font_disabled_color", "Button", Color(0.62, 0.67, 0.82, 0.7))
	theme.set_constant("h_separation", "Button", 10)
	theme.set_font_size("font_size", "Button", 19)
	theme.set_stylebox("slider", "HSlider", _bar_style(BORDER_SOFT))
	theme.set_stylebox("grabber_area", "HSlider", _bar_style(BORDER))
	theme.set_stylebox("grabber_area_highlight", "HSlider", _bar_style(ACCENT))
	return theme


static func _focus_style() -> StyleBoxFlat:
	var style := panel_style(ACCENT, ACCENT, 10, 2, 0.08)
	style.border_width_left = 4
	style.shadow_size = 10
	style.shadow_color = Color(ACCENT, 0.2)
	return style


static func _bar_style(color: Color) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = color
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


## Titre : graisse forte.
static func title(text: String, size: int, color: Color = TEXT) -> Label:
	var node := label(text, size, color)
	node.add_theme_font_override("font", FONT_BOLD)
	return node


static func outlined(node: Label, outline: int = 6, color: Color = NIGHT) -> Label:
	node.add_theme_constant_override("outline_size", outline)
	node.add_theme_color_override("font_outline_color", color)
	return node


## Bouton « Quitter » affiché ou non : un mobile se ferme par le système
## (bouton Retour, gestionnaire de tâches), le bouton y serait de trop.
static func shows_quit_button(mobile: bool) -> bool:
	return not mobile


static func button(text: String, min_size: Vector2 = Vector2(0, 52), font_size: int = 19) -> Button:
	var node := Button.new()
	node.text = text
	node.custom_minimum_size = Vector2(min_size.x, maxf(min_size.y, 54.0))
	node.add_theme_font_size_override("font_size", font_size)
	node.focus_mode = Control.FOCUS_ALL
	# Laisse remonter le toucher : une liste défile même si le doigt part d'un bouton.
	node.mouse_filter = Control.MOUSE_FILTER_PASS
	return node


## Bouton-fiche : icône, titre, valeur à droite et description toujours lisible.
static func card_button(text: String, desc: String, icon: Texture2D = null, right: String = "", lines: int = 1, disabled: bool = false) -> Button:
	var node := button("", Vector2(0, 40 + 20 * lines if not desc.is_empty() else 58))
	node.disabled = disabled
	var row := HBoxContainer.new()
	row.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	row.offset_left = 14
	row.offset_right = -12
	row.add_theme_constant_override("separation", 12)
	row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	row.modulate.a = 0.45 if disabled else 1.0
	node.add_child(row)
	if icon != null:
		row.add_child(pixel_icon(icon, 32))
	var column := VBoxContainer.new()
	column.alignment = BoxContainer.ALIGNMENT_CENTER
	column.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	column.add_theme_constant_override("separation", 0)
	column.mouse_filter = Control.MOUSE_FILTER_IGNORE
	row.add_child(column)
	var top := HBoxContainer.new()
	top.mouse_filter = Control.MOUSE_FILTER_IGNORE
	column.add_child(top)
	var heading := label(text, 18)
	heading.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	heading.clip_text = true
	top.add_child(heading)
	if not right.is_empty():
		top.add_child(label(right, 17, GOLD_LIGHT))
	if not desc.is_empty():
		var details := label(desc, 15, TEXT_DIM)
		details.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		details.max_lines_visible = lines
		details.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
		column.add_child(details)
	return node


static func pixel_icon(texture: Texture2D, size: int) -> TextureRect:
	var node := TextureRect.new()
	node.texture = texture
	node.custom_minimum_size = Vector2(size, size)
	node.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	node.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	node.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	node.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return node


## Barre de jauge (PV, XP…).
static func bar(fill: Color, height: int = 14) -> ProgressBar:
	var node := ProgressBar.new()
	node.show_percentage = false
	node.custom_minimum_size = Vector2(0, height)
	node.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var background := StyleBoxFlat.new()
	background.bg_color = Color(0.02, 0.02, 0.07, 0.9)
	background.border_color = BORDER_SOFT
	background.set_border_width_all(1)
	node.add_theme_stylebox_override("background", background)
	node.add_theme_stylebox_override("fill", _fill(fill, height))
	return node


static func _fill(color: Color, height: int) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = color
	style.border_color = color.lightened(0.45)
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


static func safe_insets(viewport_size: Vector2) -> Vector4:
	if OS.get_name() not in ["Android", "iOS"]:
		return Vector4.ZERO
	var window_size := Vector2(DisplayServer.window_get_size())
	var safe := DisplayServer.get_display_safe_area()
	if window_size.x <= 0.0 or window_size.y <= 0.0 or safe.size.x <= 0 or safe.size.y <= 0:
		return Vector4.ZERO
	var ratio := viewport_size / window_size
	return Vector4(
		maxf(float(safe.position.x), 0.0) * ratio.x,
		maxf(float(safe.position.y), 0.0) * ratio.y,
		maxf(window_size.x - safe.end.x, 0.0) * ratio.x,
		maxf(window_size.y - safe.end.y, 0.0) * ratio.y
	)


static func centered_rect(viewport_size: Vector2, desired_size: Vector2, margin: float = 16.0, insets: Vector4 = Vector4.ZERO) -> Rect2:
	var left := maxf(margin, insets.x)
	var top := maxf(margin, insets.y)
	var right := maxf(margin, insets.z)
	var bottom := maxf(margin, insets.w)
	var area := Rect2(Vector2(left, top), Vector2(maxf(viewport_size.x - left - right, 0.0), maxf(viewport_size.y - top - bottom, 0.0)))
	var size := Vector2(minf(desired_size.x, area.size.x), minf(desired_size.y, area.size.y))
	return Rect2(area.position + (area.size - size) * 0.5, size)


static func fit_center(control: Control, desired_size: Vector2, margin: float = 16.0) -> void:
	var viewport_size := control.get_viewport_rect().size
	var rect := centered_rect(viewport_size, desired_size, margin, safe_insets(viewport_size))
	control.set_anchors_and_offsets_preset(Control.PRESET_TOP_LEFT)
	control.position = rect.position
	control.size = rect.size
