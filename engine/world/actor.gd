extends Node2D
## Personnage animé sur la grille (héros, PNJ). Planche d'images de 160×216 pixels :
## rangées bas/haut/gauche/droite ; colonnes 0 repos, 1 respiration, 2 clignement,
## 3 geste, puis la marche (4 ou 8 images). La position du nœud est le centre de sa case.

signal footstep(pos: Vector2)

const TILE := 32
## Contrat avec tools/art/people.py : taille d'une image, hauteur des pieds dans l'image
## (depuis son milieu) et échelle dans le monde.
const FRAME := Vector2i(160, 216)
const FOOT := 82.0
const SCALE := 0.25
const FIRST_STEP := 4
## Durée d'un cycle de marche (deux pas) à l'allure normale.
const WALK_CYCLE := 0.36
## Les pieds, sous le centre de la case.
const GROUND := 10.0
## Largeur d'une émote, en pixels de décor.
const BUBBLE := 20.0
const ROW_OF := {Vector2i.DOWN: 0, Vector2i.UP: 1, Vector2i.LEFT: 2, Vector2i.RIGHT: 3}
const Icons = preload("res://engine/ui/icons.gd")
const Prop = preload("res://engine/world/prop.gd")

var id := ""
var cell := Vector2i.ZERO
var facing := Vector2i.DOWN
var pose := "stand"
var moving := false
## Secondes par case en marchant (la course divise par ~1,6).
var step_time := 0.17
var sprite: Sprite2D
var shadow: Sprite2D

var _walk_time := 0.0
var _pace := 0.17
var _nudge := Vector2.ZERO
var _idle_time := 0.0
var _blink := 0.0
var _blink_timer := 3.0
var _last_step_frame := -1
var _impulse := Vector2.ONE
var _hop := 0.0
var _squash_tween: Tween
var _move_tween: Tween
var _in_grass := false


func _init(sheet: Texture2D = null) -> void:
	shadow = Sprite2D.new()
	shadow.texture = Prop.disc()
	shadow.modulate = Color(0.01, 0.01, 0.05)
	shadow.position = Vector2(0, GROUND)
	add_child(shadow)
	sprite = Sprite2D.new()
	sprite.vframes = ROW_OF.size()
	sprite.offset = Vector2(0, -FOOT)
	add_child(sprite)
	if sheet != null:
		sprite.texture = sheet
		sprite.hframes = int(sheet.get_width() / FRAME.x)


func _ready() -> void:
	_blink_timer = randf_range(2.0, 4.5)
	_apply_frame()


func place(at: Vector2i) -> void:
	if _move_tween != null and _move_tween.is_valid():
		_move_tween.kill()
	cell = at
	position = cell_center(at)
	moving = false


func face(dir: Vector2i) -> void:
	if dir != Vector2i.ZERO and ROW_OF.has(dir):
		facing = dir
		_apply_frame()


func face_toward(target: Vector2i) -> void:
	var delta := target - cell
	if delta == Vector2i.ZERO:
		return
	if absi(delta.x) > absi(delta.y):
		face(Vector2i(signi(delta.x), 0))
	else:
		face(Vector2i(0, signi(delta.y)))


## Avance d'une case (sans contrôle de collision : c'est le rôle du monde).
func step(dir: Vector2i, duration: float = -1.0) -> void:
	face(dir)
	cell += dir
	var time := step_time if duration <= 0.0 else duration
	_pace = maxf(time, 0.05)
	if not moving:
		moving = true
		_squash(0.94, 1.06, 0.08)
	if _move_tween != null and _move_tween.is_valid():
		_move_tween.kill()
	_move_tween = create_tween()
	_move_tween.tween_property(self, "position", cell_center(cell), time)
	await _move_tween.finished


func stop() -> void:
	if moving:
		moving = false
		_walk_time = 0.0
		_last_step_frame = -1
		_squash(1.05, 0.95, 0.1)
		_apply_frame()


## Suit une liste de cases adjacentes puis s'arrête.
func walk_path(cells: Array, duration: float = -1.0) -> void:
	for next in cells:
		var target: Vector2i = next
		while target != cell:
			var delta := target - cell
			var dir := Vector2i(signi(delta.x), 0) if delta.x != 0 else Vector2i(0, signi(delta.y))
			await step(dir, duration)
	stop()


func set_pose(value: String) -> void:
	pose = value
	var lying := value == "lie"
	sprite.rotation = -PI * 0.5 if lying else 0.0
	sprite.offset = Vector2.ZERO if lying else Vector2(0, -FOOT)
	_apply_frame()


func set_in_grass(inside: bool) -> void:
	_in_grass = inside


func jump(height: float = 10.0) -> void:
	var tween := create_tween()
	tween.tween_property(self, "_hop", -height, 0.13).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	tween.tween_property(self, "_hop", 0.0, 0.15).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	tween.tween_callback(_squash.bind(1.15, 0.85, 0.12))
	await tween.finished


## Petit choc contre un obstacle.
func bump() -> void:
	_squash(1.1, 0.9, 0.1)
	var tween := create_tween()
	tween.tween_property(self, "_nudge", Vector2(facing) * 2.0, 0.045)
	tween.tween_property(self, "_nudge", Vector2.ZERO, 0.1)


## Bulle d'émotion au-dessus de la tête (« ! », « ? », cœur…).
func emote(icon: String, duration: float = 0.9) -> void:
	var bubble := Sprite2D.new()
	bubble.texture = Icons.emote(icon)
	var size := Vector2.ONE * BUBBLE / bubble.texture.get_width()
	bubble.position = Vector2(0, -42)
	bubble.z_index = 20
	bubble.scale = size * 0.2
	add_child(bubble)
	Audio.play_sfx("emote", 1.0 + randf_range(-0.05, 0.05))
	var tween := create_tween()
	tween.tween_property(bubble, "scale", size * 1.15, 0.12).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	tween.tween_property(bubble, "scale", size, 0.08)
	tween.tween_property(bubble, "position:y", -45.0, 0.25).set_trans(Tween.TRANS_SINE)
	tween.tween_property(bubble, "position:y", -42.0, 0.25).set_trans(Tween.TRANS_SINE)
	tween.tween_interval(maxf(duration - 0.7, 0.05))
	tween.tween_property(bubble, "modulate:a", 0.0, 0.12)
	tween.tween_callback(bubble.queue_free)
	await tween.finished


## Apparition (fondu + rebond), utilisée au chargement ou à la téléportation.
func pop_in() -> void:
	sprite.modulate.a = 0.0
	_impulse = Vector2(0.7, 1.3)
	var tween := create_tween().set_parallel()
	tween.tween_property(sprite, "modulate:a", 1.0, 0.12)
	tween.tween_property(self, "_impulse", Vector2.ONE, 0.35).set_trans(Tween.TRANS_ELASTIC).set_ease(Tween.EASE_OUT)


func flash(color: Color, time: float = 0.35) -> void:
	sprite.modulate = color
	create_tween().tween_property(sprite, "modulate", Color.WHITE, time)


static func cell_center(at: Vector2i) -> Vector2:
	return Vector2((at.x + 0.5) * TILE, (at.y + 0.5) * TILE)


func _process(delta: float) -> void:
	_idle_time += delta
	if _blink > 0.0:
		_blink -= delta
	else:
		_blink_timer -= delta
		if _blink_timer <= 0.0:
			_blink = 0.13
			_blink_timer = randf_range(2.4, 5.2)
	var anim := Vector2.ONE
	var bob := 0.0
	if moving:
		_walk_time += delta * (0.17 / _pace)
		bob = -absf(sin(_walk_time / WALK_CYCLE * TAU)) * 1.1
	elif pose == "stand":
		var breath := sin(_idle_time * 2.4)
		bob = -maxf(0.0, breath) * 0.35
		anim = Vector2(1.0 + breath * 0.012, 1.0 / (1.0 + breath * 0.012))
	var dip := 1.2 if _in_grass else 0.0
	sprite.position = _nudge + Vector2(0, GROUND + bob + dip + _hop)
	sprite.scale = anim * _impulse * SCALE
	shadow.scale = (Vector2(0.95, 0.4) if pose == "lie" else Vector2(0.56, 0.27)) * (1.0 + _hop * 0.02)
	_apply_frame()


func _apply_frame() -> void:
	if sprite == null or sprite.texture == null:
		return
	var column := 0
	if pose == "gesture":
		column = 3
	elif moving:
		var steps := sprite.hframes - FIRST_STEP
		var index := int(_walk_time / WALK_CYCLE * steps) % steps
		column = FIRST_STEP + index
		if index != _last_step_frame:
			_last_step_frame = index
			if index % (steps / 2) == 0:
				footstep.emit(global_position + Vector2(0, 9))
	elif pose == "lie" or (_blink > 0.0 and facing != Vector2i.UP):
		column = 2
	elif sin(_idle_time * 2.4) > 0.35:
		column = 1
	sprite.frame = int(ROW_OF.get(facing, 0)) * sprite.hframes + column


func _squash(x: float, y: float, duration: float) -> void:
	if _squash_tween != null and _squash_tween.is_valid():
		_squash_tween.kill()
	_squash_tween = create_tween()
	_squash_tween.tween_property(self, "_impulse", Vector2(x, y), duration * 0.45).set_ease(Tween.EASE_OUT)
	_squash_tween.tween_property(self, "_impulse", Vector2.ONE, duration).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_SINE)
