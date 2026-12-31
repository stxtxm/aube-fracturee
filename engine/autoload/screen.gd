extends CanvasLayer
## Autoload « Screen » : effets plein écran au-dessus de tout le jeu —
## fondus, flashs, bandes cinéma, cartons titre, arrêt sur image et la
## transition « fracture » (l'écran éclate en éclats de verre). Il règle aussi la
## taille logique de l'interface selon la fenêtre (téléphone, rotation, bureau).
## Toutes les méthodes longues sont awaitables : `await Screen.fade(1.0)`.

const UI = preload("res://engine/ui/ui_theme.gd")
const BAR_HEIGHT := 58.0

var _fade: ColorRect
var _flash: ColorRect
var _bar_top: ColorRect
var _bar_bottom: ColorRect
var _banner: VBoxContainer
var _banner_title: Label
var _banner_subtitle: Label
var _effects: Node2D
var _stop_depth := 0
var _base_time_scale := 1.0
var _letterbox_tween: Tween


func _ready() -> void:
	layer = 90
	process_mode = Node.PROCESS_MODE_ALWAYS
	_effects = Node2D.new()
	_effects.name = "Effects"
	add_child(_effects)
	# Bandes cinéma sous la boîte de dialogue (calque 40), au-dessus du HUD et du combat.
	var bars := CanvasLayer.new()
	bars.layer = 35
	add_child(bars)
	_bar_top = _rect(Color.BLACK, bars)
	_bar_bottom = _rect(Color.BLACK, bars)
	_bar_top.set_anchors_and_offsets_preset(Control.PRESET_TOP_WIDE)
	_bar_bottom.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_WIDE)
	_bar_top.offset_bottom = 0.0
	_bar_bottom.offset_top = 0.0
	_flash = _rect(Color(1, 1, 1, 0))
	_flash.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_fade = _rect(Color(0, 0, 0, 0))
	_fade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_build_banner()
	get_tree().root.size_changed.connect(_fit_window)
	_fit_window()


func _fit_window() -> void:
	var window := get_tree().root
	var base := UI.base_size(Vector2(window.size), UI.screen_density(Controls.is_mobile()))
	if window.content_scale_size != base:
		window.content_scale_size = base


# --- Fondus et flashs ------------------------------------------------------

## Fond vers une opacité (1 = écran noir, 0 = image visible).
func fade(to: float, time: float = 0.4, color: Color = Color.BLACK) -> void:
	_fade.color = Color(color.r, color.g, color.b, _fade.color.a)
	if time <= 0.0:
		_fade.color.a = to
		return
	var tween := create_tween()
	tween.tween_property(_fade, "color:a", clampf(to, 0.0, 1.0), time)
	await tween.finished


func fade_alpha() -> float:
	return _fade.color.a


func flash(color: Color = Color.WHITE, time: float = 0.25) -> void:
	_flash.color = color
	var tween := create_tween()
	tween.tween_property(_flash, "color:a", 0.0, maxf(time, 0.01)).from(color.a)


## Bandes noires de cinéma (mise en scène).
func letterbox(on: bool, time: float = 0.45) -> void:
	if _letterbox_tween != null and _letterbox_tween.is_valid():
		_letterbox_tween.kill()
	var height := BAR_HEIGHT if on else 0.0
	_letterbox_tween = create_tween().set_parallel().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	_letterbox_tween.tween_property(_bar_top, "offset_bottom", height, time)
	_letterbox_tween.tween_property(_bar_bottom, "offset_top", -height, time)
	await _letterbox_tween.finished


func letterbox_on() -> bool:
	return _bar_top.offset_bottom > 1.0


## Carton titre centré (chapitre, objet clé, zone…).
func banner(title: String, subtitle: String = "", time: float = 2.4) -> void:
	_banner_title.text = title
	_banner_subtitle.text = subtitle
	_banner_subtitle.visible = not subtitle.is_empty()
	_banner.modulate.a = 0.0
	_banner.scale = Vector2(0.92, 0.92)
	_banner.show()
	var tween := create_tween()
	tween.set_parallel().tween_property(_banner, "modulate:a", 1.0, 0.35)
	tween.tween_property(_banner, "scale", Vector2.ONE, 0.5).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	tween.chain().tween_interval(maxf(time - 0.8, 0.2))
	tween.chain().tween_property(_banner, "modulate:a", 0.0, 0.45)
	await tween.finished
	_banner.hide()


## Arrêt sur image : ralentit tout le jeu un court instant pour « vendre » un impact.
func hit_stop(duration: float = 0.06, slow: float = 0.05) -> void:
	if _stop_depth == 0:
		_base_time_scale = Engine.time_scale
	_stop_depth += 1
	Engine.time_scale = _base_time_scale * slow
	await get_tree().create_timer(duration, true, false, true).timeout
	_stop_depth -= 1
	if _stop_depth == 0:
		Engine.time_scale = _base_time_scale


# --- Transition « fracture » -------------------------------------------

## L'image actuelle se fissure puis vole en éclats ; l'écran reste noir ensuite
## (appeler fade(0) pour révéler la scène suivante).
func shatter(duration: float = 0.85) -> void:
	var image: Image = get_viewport().get_texture().get_image()
	var size := get_viewport().get_visible_rect().size
	if image == null or image.is_empty() or size.x < 2.0:
		await fade(1.0, 0.2, Color.WHITE)
		_fade.color = Color.BLACK
		return
	var texture := ImageTexture.create_from_image(image)
	var uv_scale := Vector2(image.get_width(), image.get_height()) / size
	var triangles := _shard_triangles(size)
	var backdrop := ColorRect.new()
	backdrop.color = Color("#07060d")
	backdrop.size = size
	var root := Node2D.new()
	_effects.add_child(root)
	root.add_child(backdrop)
	var center := size * 0.5
	var shards: Array[Polygon2D] = []
	for tri in triangles:
		var centroid: Vector2 = (tri[0] + tri[1] + tri[2]) / 3.0
		var shard := Polygon2D.new()
		shard.texture = texture
		shard.polygon = PackedVector2Array([tri[0] - centroid, tri[1] - centroid, tri[2] - centroid])
		shard.uv = PackedVector2Array([tri[0] * uv_scale, tri[1] * uv_scale, tri[2] * uv_scale])
		shard.position = centroid
		root.add_child(shard)
		shards.append(shard)
	# Fissures de lumière qui apparaissent avant l'éclatement.
	var cracks := Node2D.new()
	root.add_child(cracks)
	cracks.draw.connect(func() -> void:
		for tri in triangles:
			cracks.draw_polyline(PackedVector2Array([tri[0], tri[1], tri[2], tri[0]]), Color(0.75, 0.96, 1.0, 0.9), 2.0)
	)
	cracks.queue_redraw()
	await get_tree().create_timer(0.14).timeout
	cracks.queue_free()
	var tween := create_tween().set_parallel()
	var rng := RandomNumberGenerator.new()
	rng.seed = 7
	for shard in shards:
		var away := (shard.position - center)
		var dir := away.normalized() if away.length() > 1.0 else Vector2.RIGHT.rotated(rng.randf() * TAU)
		var delay := away.length() / size.length() * 0.25
		var target := shard.position + dir * rng.randf_range(260.0, 520.0) + Vector2(0, rng.randf_range(60.0, 220.0))
		tween.tween_property(shard, "position", target, duration).set_delay(delay).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
		tween.tween_property(shard, "rotation", rng.randf_range(-2.2, 2.2), duration).set_delay(delay)
		tween.tween_property(shard, "scale", Vector2.ONE * 0.4, duration).set_delay(delay)
		tween.tween_property(shard, "modulate:a", 0.0, duration * 0.8).set_delay(delay + duration * 0.2)
	await tween.finished
	_fade.color = Color(0.03, 0.02, 0.05, 1.0)
	root.queue_free()


func _shard_triangles(size: Vector2) -> Array:
	var rng := RandomNumberGenerator.new()
	rng.seed = 1234
	var points := PackedVector2Array([Vector2.ZERO, Vector2(size.x, 0), size, Vector2(0, size.y)])
	for i in 5:
		points.append(Vector2(size.x * (i + 1) / 6.0, 0))
		points.append(Vector2(size.x * (i + 1) / 6.0, size.y))
	for i in 3:
		points.append(Vector2(0, size.y * (i + 1) / 4.0))
		points.append(Vector2(size.x, size.y * (i + 1) / 4.0))
	for i in 16:
		points.append(Vector2(rng.randf_range(0.05, 0.95) * size.x, rng.randf_range(0.05, 0.95) * size.y))
	var indices := Geometry2D.triangulate_delaunay(points)
	var triangles: Array = []
	for i in range(0, indices.size(), 3):
		triangles.append([points[indices[i]], points[indices[i + 1]], points[indices[i + 2]]])
	return triangles


func _rect(color: Color, parent: Node = self) -> ColorRect:
	var rect := ColorRect.new()
	rect.color = color
	rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(rect)
	return rect


func _build_banner() -> void:
	_banner = VBoxContainer.new()
	_banner.theme = UI.build()
	_banner.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_banner.alignment = BoxContainer.ALIGNMENT_CENTER
	_banner.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_banner.offset_bottom = -120.0
	_banner.hide()
	add_child(_banner)
	_banner.resized.connect(func() -> void: _banner.pivot_offset = _banner.size * 0.5)
	_banner_title = UI.title("", 44, UI.TEXT)
	_banner_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_banner_title.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_banner_title.add_theme_constant_override("outline_size", 12)
	_banner_title.add_theme_color_override("font_outline_color", UI.NIGHT)
	_banner.add_child(_banner_title)
	_banner_subtitle = UI.label("", 22, UI.ACCENT)
	_banner_subtitle.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_banner_subtitle.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_banner_subtitle.add_theme_constant_override("outline_size", 8)
	_banner_subtitle.add_theme_color_override("font_outline_color", UI.NIGHT)
	_banner.add_child(_banner_subtitle)
