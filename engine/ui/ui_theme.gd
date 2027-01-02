extends RefCounted
## Style visuel unique du jeu : panneaux bleu nuit translucides aux grands arrondis, texte
## blanc et un seul accent, l'ambre de l'aube. Toute l'interface passe par ici : changer une
## couleur ici la change partout.

const MANROPE: FontFile = preload("res://assets/fonts/Manrope.ttf")
const NIGHT := Color("#080c1a")
const PANEL := Color("#111831")
const RAISED := Color("#232d52")
const BORDER := Color(0.75, 0.83, 1.0, 0.16)
const ACCENT := Color("#ffb84a")
const ACCENT_LIGHT := Color("#ffd896")
const TEXT := Color("#f5f7fd")
const TEXT_DIM := Color("#a9b4d4")
const HP_GREEN := Color("#3fdc97")
const HP_YELLOW := Color("#ffc94f")
const HP_RED := Color("#ff5468")
const AP := Color("#56ccff")
const XP := Color("#a996ff")
const VIRUS := Color("#cf8bff")
const BAD := Color("#ff7686")
const GOOD := Color("#5fe6a6")
static var FONT := _font(560)
static var FONT_BOLD := _font(800)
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


static func _font(weight: int) -> FontVariation:
	var font := FontVariation.new()
	font.base_font = MANROPE
	font.fallbacks = [ThemeDB.fallback_font]  # Manrope n'a pas tous les symboles (☰)
	font.variation_opentype = {TextServerManager.get_primary_interface().name_to_tag("wght"): weight}
	return font


## Panneau translucide : grands arrondis, filet clair d'un pixel, ombre douce.
static func panel_style(alpha: float = 0.9, radius: int = 20, border: Color = BORDER) -> StyleBoxFlat:
	var style := _box(Color(PANEL, alpha), radius, Vector2(18, 14))
	style.border_color = border
	style.set_border_width_all(1)
	style.shadow_color = Color(0, 0, 0, 0.3)
	style.shadow_size = 16
	style.shadow_offset = Vector2(0, 6)
	return style


static func _box(color: Color, radius: int, margin: Vector2 = Vector2.ZERO) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = color
	style.set_corner_radius_all(radius)
	style.corner_detail = 8
	style.content_margin_left = margin.x
	style.content_margin_right = margin.x
	style.content_margin_top = margin.y
	style.content_margin_bottom = margin.y
	return style


## Encart clair dans un panneau.
static func section() -> StyleBoxFlat:
	return _box(Color(1, 1, 1, 0.05), 18, Vector2(16, 12))


## Onglet choisi : fond ambre, texte et icône nuit.
static func highlight(node: Button, on: bool) -> void:
	for property in ["font_color", "font_focus_color", "font_hover_color", "icon_normal_color", "icon_focus_color", "icon_hover_color"]:
		if on:
			node.add_theme_color_override(property, NIGHT)
		else:
			node.remove_theme_color_override(property)
	if on:
		node.add_theme_stylebox_override("normal", _box(ACCENT, 16, Vector2(18, 10)))
		node.add_theme_stylebox_override("hover", _box(ACCENT_LIGHT, 16, Vector2(18, 10)))
	else:
		node.remove_theme_stylebox_override("normal")
		node.remove_theme_stylebox_override("hover")


## Pastille pleine : touche à presser, étiquette.
static func pill(color: Color) -> StyleBoxFlat:
	return _box(color, 14, Vector2(10, 2))


static func build() -> Theme:
	var theme := Theme.new()
	theme.default_font = FONT
	theme.default_font_size = 19
	theme.set_font("bold_font", "RichTextLabel", FONT_BOLD)
	theme.set_color("font_color", "Label", TEXT)
	theme.set_color("default_color", "RichTextLabel", TEXT)
	theme.set_stylebox("panel", "PanelContainer", panel_style())
	theme.set_stylebox("panel", "Panel", panel_style())
	var margin := Vector2(18, 10)
	theme.set_stylebox("normal", "Button", _box(Color(RAISED, 0.72), 16, margin))
	theme.set_stylebox("hover", "Button", _box(Color(RAISED.lightened(0.12), 0.9), 16, margin))
	theme.set_stylebox("pressed", "Button", _box(Color(ACCENT, 0.4), 16, margin))
	theme.set_stylebox("disabled", "Button", _box(Color(RAISED, 0.3), 16, margin))
	var focus := _box(Color(ACCENT, 0.12), 16)
	focus.border_color = ACCENT
	focus.set_border_width_all(2)
	theme.set_stylebox("focus", "Button", focus)
	theme.set_color("font_color", "Button", TEXT)
	for state in ["hover", "focus", "pressed", "hover_pressed"]:
		theme.set_color("font_%s_color" % state, "Button", Color.WHITE)
	theme.set_color("font_disabled_color", "Button", Color(TEXT_DIM, 0.6))
	theme.set_font("font", "Button", _font(680))
	theme.set_constant("h_separation", "Button", 12)
	theme.set_font_size("font_size", "Button", 19)
	theme.set_stylebox("slider", "HSlider", _box(Color(RAISED), 4, Vector2(0, 4)))
	theme.set_stylebox("grabber_area", "HSlider", _box(ACCENT, 4, Vector2(0, 4)))
	theme.set_stylebox("grabber_area_highlight", "HSlider", _box(ACCENT_LIGHT, 4, Vector2(0, 4)))
	return theme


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


## Texte posé sur une image : halo sombre et doux.
static func outlined(node: Label, outline: int = 6) -> Label:
	node.add_theme_constant_override("outline_size", outline)
	node.add_theme_color_override("font_outline_color", Color(NIGHT, 0.7))
	return node


## Voile nuit en dégradé, de `from` vers `to` (en parts du rectangle) : ce qu'on pose dessus se lit bien.
static func shade(from: Vector2, to: Vector2) -> TextureRect:
	var gradient := Gradient.new()
	gradient.set_color(0, Color(NIGHT, 0.88))
	gradient.set_color(1, Color(NIGHT, 0.0))
	var texture := GradientTexture2D.new()
	texture.gradient = gradient
	texture.fill_from = from
	texture.fill_to = to
	var rect := TextureRect.new()
	rect.texture = texture
	rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return rect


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


## Met un bouton en avant : fond ambre, texte nuit.
static func feature(node: Button) -> Button:
	for state: String in ["normal", "hover", "pressed"]:
		node.add_theme_stylebox_override(state, _box({"normal": ACCENT, "hover": ACCENT_LIGHT, "pressed": Color.WHITE}[state], 16, Vector2(18, 10)))
	var focus := _box(ACCENT_LIGHT, 16)
	focus.border_color = Color.WHITE
	focus.set_border_width_all(2)
	focus.draw_center = false
	node.add_theme_stylebox_override("focus", focus)
	for state: String in ["font_color", "font_hover_color", "font_focus_color", "font_pressed_color", "font_hover_pressed_color"]:
		node.add_theme_color_override(state, NIGHT)
	for text: Label in node.find_children("*", "Label", true, false):
		text.add_theme_color_override("font_color", NIGHT)
	return node


## Bouton-fiche : icône, titre, valeur à droite et description toujours lisible.
static func card_button(text: String, desc: String, icon: Texture2D = null, right: String = "", lines: int = 1, disabled: bool = false) -> Button:
	var node := button("", Vector2(0, 44 + 21 * lines if not desc.is_empty() else 58))
	node.disabled = disabled
	var row := HBoxContainer.new()
	row.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	row.offset_left = 14
	row.offset_right = -16
	row.add_theme_constant_override("separation", 14)
	row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	row.modulate.a = 0.45 if disabled else 1.0
	node.add_child(row)
	if icon != null:
		row.add_child(picture(icon, 50))
	var column := VBoxContainer.new()
	column.alignment = BoxContainer.ALIGNMENT_CENTER
	column.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	column.add_theme_constant_override("separation", 0)
	column.mouse_filter = Control.MOUSE_FILTER_IGNORE
	row.add_child(column)
	var top := HBoxContainer.new()
	top.mouse_filter = Control.MOUSE_FILTER_IGNORE
	column.add_child(top)
	var heading := title(text, 18)
	heading.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	heading.clip_text = true
	top.add_child(heading)
	if not right.is_empty():
		top.add_child(title(right, 16, ACCENT))
	if not desc.is_empty():
		var details := label(desc, 15, TEXT_DIM)
		details.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		details.max_lines_visible = lines
		details.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
		column.add_child(details)
	return node


static func picture(texture: Texture2D, size: int) -> TextureRect:
	var node := TextureRect.new()
	node.texture = texture
	node.custom_minimum_size = Vector2(size, size)
	node.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	node.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	node.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return node


## Barre de jauge (PV, XP…), arrondie.
static func bar(fill: Color, height: int = 14) -> ProgressBar:
	var node := ProgressBar.new()
	node.show_percentage = false
	node.custom_minimum_size = Vector2(0, height)
	node.mouse_filter = Control.MOUSE_FILTER_IGNORE
	node.add_theme_stylebox_override("background", _box(Color(1, 1, 1, 0.12), height / 2))
	node.add_theme_stylebox_override("fill", _box(fill, height / 2))
	return node


static func hp_color(ratio: float) -> Color:
	if ratio <= 0.25:
		return HP_RED
	if ratio <= 0.55:
		return HP_YELLOW
	return HP_GREEN


static func tint_bar(node: ProgressBar, color: Color) -> void:
	(node.get_theme_stylebox("fill") as StyleBoxFlat).bg_color = color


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
