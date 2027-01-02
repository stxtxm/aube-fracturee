extends Node2D
## Décor posé sur la carte (caisse, borne, scooter, gardien…) : images côte à côte,
## ancrées au milieu du bord avant, halo lumineux qui respire.

const TILE := 32.0
## Images des décors : pixels par case et marge sous le pied, en cases (contrat avec tools/art/props.py).
const PIXELS := 96.0
const FOOT := 0.25
## Gardiens posés sur la carte : leur planche de combat a les pieds à 9 % de sa hauteur.
const FOE_FOOT := 0.09

var sprite: Sprite2D
var frames := 1
## Image montrée (état « ouvert », « allumé »…) ; un gardien alterne ses deux premières.
var fixed_frame := 0
var _guardian := false
var _time := 0.0
var _glow: Sprite2D
var _glow_strength := 0.0

static var _disc: GradientTexture2D


## Tache ronde aux bords fondus : halos, ombres et poussières.
static func disc() -> GradientTexture2D:
	if _disc == null:
		var gradient := Gradient.new()
		gradient.offsets = PackedFloat32Array([0.0, 0.35, 0.7, 1.0])
		gradient.colors = PackedColorArray([Color.WHITE, Color(1, 1, 1, 0.55), Color(1, 1, 1, 0.14), Color(1, 1, 1, 0.0)])
		_disc = GradientTexture2D.new()
		_disc.gradient = gradient
		_disc.fill = GradientTexture2D.FILL_RADIAL
		_disc.fill_from = Vector2(0.5, 0.5)
		_disc.fill_to = Vector2(0.5, 0.0)
		_disc.width = 64
		_disc.height = 64
	return _disc


## `wide` : largeur d'une image, en cases. `span` > 0 : gardien, large d'autant de cases.
func setup(texture: Texture2D, wide: float, span: float = 0.0) -> void:
	_guardian = span > 0.0
	frames = 4 if _guardian else maxi(roundi(texture.get_width() / (wide * PIXELS)), 1)
	sprite = Sprite2D.new()
	sprite.texture = texture
	sprite.hframes = frames
	var size := Vector2(texture.get_size()) / Vector2(frames, 1)
	sprite.scale = Vector2.ONE * (span * TILE / size.x if _guardian else TILE / PIXELS)
	sprite.offset.y = (FOE_FOOT * size.y if _guardian else FOOT * PIXELS) - size.y * 0.5
	add_child(sprite)
	_time = randf() * 4.0


## Halo additif qui pulse doucement (feu, borne, enseigne).
func set_glow(color: Color, radius: float) -> void:
	if _glow == null:
		_glow = Sprite2D.new()
		_glow.texture = disc()
		_glow.material = CanvasItemMaterial.new()
		_glow.material.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
		_glow.show_behind_parent = true
		add_child(_glow)
	_glow.modulate = color
	_glow.scale = Vector2.ONE * radius / 32.0
	_glow.position = Vector2(0, -minf(sprite.get_rect().size.y * sprite.scale.y * 0.4, 40.0))
	_glow_strength = color.a * 0.8


func clear_glow() -> void:
	if _glow != null:
		_glow.queue_free()
		_glow = null


## Fait disparaître le décor dans un éclat (gardien vaincu, grille ouverte…).
func dissolve() -> void:
	var tween := create_tween().set_parallel()
	tween.tween_property(self, "scale", Vector2(1.4, 0.2), 0.45).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_IN)
	tween.tween_property(self, "modulate", Color(2.0, 1.8, 1.2, 0.0), 0.45)
	await tween.finished
	queue_free()


func _process(delta: float) -> void:
	_time += delta
	sprite.frame = int(_time * 2.0) % 2 if _guardian else clampi(fixed_frame, 0, frames - 1)
	if _glow != null:
		_glow.modulate.a = _glow_strength * (0.82 + 0.18 * sin(_time * 2.6))
