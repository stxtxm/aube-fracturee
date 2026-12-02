extends Node2D
## Décor posé sur la carte (coffre, stèle, fissure, phare, épave…) : bande de
## cadres horizontale ancrée en bas au centre, animation en boucle, halo lumineux.

var sprite: Sprite2D
var frames := 1
var fps := 0.0
## Cadre imposé (état « ouvert », « allumé »…) ; -1 = animation libre.
var fixed_frame := -1
var _time := 0.0
var _glow: Sprite2D
var _glow_strength := 0.0

static var _glow_texture: GradientTexture2D


func setup(texture: Texture2D, frame_count: int = 1, anim_fps: float = 0.0, region: Rect2 = Rect2()) -> void:
	frames = maxi(frame_count, 1)
	fps = anim_fps
	sprite = Sprite2D.new()
	sprite.texture = texture
	sprite.centered = false
	if region.has_area():
		sprite.region_enabled = true
		sprite.region_rect = region
		frames = 1
	else:
		sprite.hframes = frames
	var size := sprite.get_rect().size
	sprite.position = Vector2(-size.x * 0.5, -size.y)
	add_child(sprite)
	_time = randf() * 4.0


## Halo additif qui pulse doucement (feu, stèle, fissure, phare allumé).
func set_glow(color: Color, radius: float) -> void:
	if _glow == null:
		if _glow_texture == null:
			var gradient := Gradient.new()
			gradient.colors = PackedColorArray([Color(1, 1, 1, 0.8), Color(1, 1, 1, 0.0)])
			_glow_texture = GradientTexture2D.new()
			_glow_texture.gradient = gradient
			_glow_texture.fill = GradientTexture2D.FILL_RADIAL
			_glow_texture.fill_from = Vector2(0.5, 0.5)
			_glow_texture.fill_to = Vector2(0.5, 0.0)
			_glow_texture.width = 64
			_glow_texture.height = 64
		_glow = Sprite2D.new()
		_glow.texture = _glow_texture
		var material := CanvasItemMaterial.new()
		material.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
		_glow.material = material
		_glow.z_index = 2
		add_child(_glow)
	_glow.modulate = color
	_glow.scale = Vector2.ONE * radius / 32.0
	_glow.position = Vector2(0, -minf(sprite.get_rect().size.y * 0.45, 40.0))
	_glow_strength = color.a


func clear_glow() -> void:
	if _glow != null:
		_glow.queue_free()
		_glow = null


## Fait disparaître le décor dans un éclat (fissure refermée, coffre retiré…).
func dissolve() -> void:
	var tween := create_tween().set_parallel()
	tween.tween_property(self, "scale", Vector2(1.4, 0.2), 0.45).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_IN)
	tween.tween_property(self, "modulate", Color(2.0, 1.8, 1.2, 0.0), 0.45)
	await tween.finished
	queue_free()


func _process(delta: float) -> void:
	_time += delta
	if fixed_frame >= 0:
		sprite.frame = clampi(fixed_frame, 0, frames - 1) if not sprite.region_enabled else 0
	elif fps > 0.0 and frames > 1:
		sprite.frame = int(_time * fps) % frames
	if _glow != null:
		_glow.modulate.a = _glow_strength * (0.82 + 0.18 * sin(_time * 2.6))
