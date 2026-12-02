extends Node2D
## Personnage animé sur la grille (héros, PNJ). Feuille 8×4 de cadres 32×44 :
## rangées bas/haut/gauche/droite ; colonnes 0 repos, 1 respiration, 2 clignement,
## 3-6 marche, 7 geste. La position du nœud est le centre de sa case (pieds).

signal footstep(pos: Vector2)

const TILE := 32
const COLUMNS := 8
const ROWS := 4
const CHARACTER_SHADER := preload("res://assets/shaders/pixel_character.gdshader")
const WALK_FRAMES := [3, 4, 5, 6]
const ROW_OF := {Vector2i.DOWN: 0, Vector2i.UP: 1, Vector2i.LEFT: 2, Vector2i.RIGHT: 3}
const Icons = preload("res://engine/ui/icons.gd")

var id := ""
var cell := Vector2i.ZERO
var facing := Vector2i.DOWN
var pose := "stand"
var moving := false
## Secondes par case en marchant (la course divise par ~1,6).
var step_time := 0.17
var sprite: Sprite2D
var shadow: Polygon2D

var _walk_time := 0.0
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
	shadow = Polygon2D.new()
	var points := PackedVector2Array()
	for i in 16:
		points.append(Vector2(cos(TAU * i / 16.0) * 10.0, sin(TAU * i / 16.0) * 3.8))
	shadow.polygon = points
	shadow.color = Color(0.04, 0.06, 0.1, 0.3)
	shadow.position = Vector2(0, 10.5)
	add_child(shadow)
	sprite = Sprite2D.new()
	sprite.hframes = COLUMNS
	sprite.vframes = ROWS
	sprite.offset = Vector2(0, -8)
	var material := ShaderMaterial.new()
	material.shader = CHARACTER_SHADER
	material.set_shader_parameter("frame_grid", Vector2(COLUMNS, ROWS))
	sprite.material = material
	add_child(sprite)
	if sheet != null:
		set_sheet(sheet)


func _ready() -> void:
	_blink_timer = randf_range(2.0, 4.5)
	_apply_frame()


func set_sheet(sheet: Texture2D) -> void:
	sprite.texture = sheet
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
	sprite.offset = Vector2(-10, -2) if lying else Vector2(0, -8)
	shadow.scale = Vector2(1.6, 1.0) if lying else Vector2.ONE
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
	tween.tween_property(sprite, "position", Vector2(facing) * 2.0, 0.045)
	tween.tween_property(sprite, "position", Vector2.ZERO, 0.1)


## Bulle d'émotion au-dessus de la tête (« ! », « ? », cœur…).
func emote(icon: String, duration: float = 0.9) -> void:
	var texture := Icons.emote(icon)
	var bubble := Sprite2D.new()
	bubble.texture = texture
	bubble.position = Vector2(0, -44)
	bubble.z_index = 20
	bubble.scale = Vector2(0.2, 0.2)
	add_child(bubble)
	if texture == null:
		var fallback := Label.new()
		fallback.text = {"exclaim": "!", "question": "?", "dots": "…", "heart": "♥"}.get(icon, "!")
		fallback.position = Vector2(-4, -16)
		bubble.add_child(fallback)
	Audio.play_sfx("emote", 1.0 + randf_range(-0.05, 0.05))
	var tween := create_tween()
	tween.tween_property(bubble, "scale", Vector2(1.15, 1.15), 0.12).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	tween.tween_property(bubble, "scale", Vector2.ONE, 0.08)
	tween.tween_property(bubble, "position:y", -47.0, 0.25).set_trans(Tween.TRANS_SINE)
	tween.tween_property(bubble, "position:y", -44.0, 0.25).set_trans(Tween.TRANS_SINE)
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
		_walk_time += delta * (0.17 / maxf(step_time, 0.05))
		var lift := absf(sin(_walk_time / 0.082 * PI * 0.5))
		bob = -lift * 1.25
		anim = Vector2(1.0 / (1.0 + lift * 0.03), 1.0 + lift * 0.03)
		shadow.modulate.a = 0.92 - lift * 0.18
	elif pose == "stand":
		var breath := sin(_idle_time * 2.4)
		bob = -maxf(0.0, breath) * 0.35
		anim = Vector2(1.0 + breath * 0.012, 1.0 / (1.0 + breath * 0.012))
		shadow.modulate.a = 1.0
	var dip := 1.2 if _in_grass else 0.0
	sprite.position.y = bob + dip + _hop
	sprite.scale = anim * _impulse
	shadow.scale = (Vector2(1.6, 1.0) if pose == "lie" else Vector2.ONE) * (1.0 + _hop * 0.02)
	_apply_frame()


func _apply_frame() -> void:
	if sprite == null or sprite.texture == null:
		return
	var column := 0
	if pose == "gesture":
		column = 7
	elif moving:
		var index := int(floor(_walk_time / 0.082)) % WALK_FRAMES.size()
		column = WALK_FRAMES[index]
		if index != _last_step_frame:
			_last_step_frame = index
			if index == 0 or index == 2:
				footstep.emit(global_position + Vector2(0, 9))
	elif pose == "lie" or (_blink > 0.0 and facing != Vector2i.UP):
		column = 2
	elif sin(_idle_time * 2.4) > 0.35:
		column = 1
	sprite.frame = int(ROW_OF.get(facing, 0)) * COLUMNS + column


func _squash(x: float, y: float, duration: float) -> void:
	if _squash_tween != null and _squash_tween.is_valid():
		_squash_tween.kill()
	_squash_tween = create_tween()
	_squash_tween.tween_property(self, "_impulse", Vector2(x, y), duration * 0.45).set_ease(Tween.EASE_OUT)
	_squash_tween.tween_property(self, "_impulse", Vector2.ONE, duration).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_SINE)
