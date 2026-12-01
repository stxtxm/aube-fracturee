extends Node2D

# Affiche le héros avec animation de marche/idle et petits effets de vie.

signal footstep(pos: Vector2)

const SPRITE_SHEET := preload("res://assets/hero_overworld.png")

const COLUMNS := 4
const ROWS := 4
const DIRECTIONS := {
	Vector2.DOWN: 0,
	Vector2.UP: 1,
	Vector2.LEFT: 2,
	Vector2.RIGHT: 3,
}
const WALK_FRAMES := [1, 2, 3, 2]

const WALK_FRAME_TIME := 0.055
const IDLE_BOB_SPEED := 1.8
const IDLE_BOB_AMOUNT := 0.35
const WALK_BOB_SPEED := 26.2
const WALK_BOB_AMOUNT := 1.15
const WALK_SWAY_AMOUNT := 0.035
const LEAN_AMOUNT := 0.055

var _direction: Vector2 = Vector2.DOWN
var _moving := false
var _walk_time := 0.0
var _idle_time := 0.0
var _blink_timer := 2.5
var _blink_time := 0.0
var _bump_tween: Tween
var _squash_tween: Tween
var _spawn_tween: Tween
var _bump_offset := Vector2.ZERO
var _last_footstep_frame := -1

var sprite: Sprite2D
var shadow: Polygon2D
var dust: CPUParticles2D


func _ready() -> void:
	# Ombre au sol
	shadow = Polygon2D.new()
	shadow.polygon = PackedVector2Array([
		Vector2(-8, 0),
		Vector2(8, 0),
		Vector2(10, 3),
		Vector2(-10, 3),
	])
	shadow.color = Color(0, 0, 0, 0.22)
	shadow.position = Vector2(0, 13)
	add_child(shadow)

	sprite = Sprite2D.new()
	sprite.texture = SPRITE_SHEET
	sprite.hframes = COLUMNS
	sprite.vframes = ROWS
	sprite.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	sprite.centered = true
	add_child(sprite)

	dust = CPUParticles2D.new()
	dust.emitting = false
	dust.one_shot = true
	dust.explosiveness = 0.9
	dust.amount = 4
	dust.lifetime = 0.35
	dust.direction = Vector2(0, -1)
	dust.spread = 60.0
	dust.gravity = Vector2(0, 30)
	dust.initial_velocity_min = 8.0
	dust.initial_velocity_max = 18.0
	dust.scale_amount_min = 1.5
	dust.scale_amount_max = 3.0
	dust.color = Color(0.75, 0.68, 0.52, 0.55)
	dust.position = Vector2(0, 12)
	add_child(dust)

	_apply_frame()
	_blink_timer = randf_range(2.0, 4.5)


func set_facing(direction: Vector2) -> void:
	if direction != Vector2.ZERO:
		_direction = _cardinal(direction)
		_apply_frame()


func set_walking(walking: bool, direction: Vector2 = Vector2.ZERO) -> void:
	set_moving(walking, direction)


func set_moving(moving: bool, direction: Vector2 = Vector2.ZERO) -> void:
	if direction != Vector2.ZERO:
		_direction = _cardinal(direction)
	var was_moving := _moving
	_moving = moving
	if not _moving:
		_walk_time = 0.0
		_last_footstep_frame = -1
		_apply_frame()
		# petit "posé" quand on s'arrête
		if was_moving:
			_squash(0.94, 1.06, 0.08)
	else:
		if not was_moving:
			_squash(1.08, 0.92, 0.06)


func bump(direction: Vector2 = Vector2.ZERO) -> void:
	# Petit rebond quand on heurte un mur / bord.
	if _bump_tween != null and _bump_tween.is_valid():
		_bump_tween.kill()
	var bump_dir := direction if direction != Vector2.ZERO else -_direction
	var dir := bump_dir * 1.5
	_bump_offset = Vector2.ZERO
	_bump_tween = create_tween()
	_bump_tween.tween_property(self, "_bump_offset", dir, 0.04).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	_bump_tween.tween_property(self, "_bump_offset", Vector2.ZERO, 0.1).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
	_squash(0.9, 1.1, 0.06)


func play_spawn() -> void:
	if _spawn_tween != null and _spawn_tween.is_valid():
		_spawn_tween.kill()
	sprite.scale = Vector2(0.7, 1.3)
	sprite.modulate.a = 0.0
	_spawn_tween = create_tween()
	_spawn_tween.set_parallel(true)
	_spawn_tween.tween_property(sprite, "scale", Vector2(1.08, 0.92), 0.12).set_ease(Tween.EASE_OUT)
	_spawn_tween.tween_property(sprite, "modulate:a", 1.0, 0.1)
	_spawn_tween.chain().tween_property(sprite, "scale", Vector2.ONE, 0.18).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_ELASTIC)


func _process(delta: float) -> void:
	_idle_time += delta
	_update_blink(delta)

	if _moving:
		_walk_time += delta
		_apply_frame()
		# Bob léger vers le haut uniquement, pour garder les pieds ancrés.
		var step_wave := absf(sin(_walk_time * WALK_BOB_SPEED))
		var bob := -step_wave * WALK_BOB_AMOUNT
		var sway := sin(_walk_time * WALK_BOB_SPEED * 0.5) * WALK_SWAY_AMOUNT
		var lean := _direction.x * LEAN_AMOUNT
		sprite.position = Vector2(_bump_offset.x, bob + _bump_offset.y)
		sprite.rotation = sway + lean * 0.15
		sprite.skew = lean * 0.05
		# Micro squash/stretch au contact du sol.
		var stretch := 1.0 + (1.0 - step_wave) * 0.025
		sprite.scale = Vector2(1.0 / stretch, stretch)
		# Ombre stable, légèrement plus petite quand le pied se lève.
		var shadow_scale: float = 1.0 - step_wave * 0.03
		shadow.scale = Vector2(shadow_scale, shadow_scale)
		shadow.modulate.a = 0.2 - step_wave * 0.03
	else:
		_apply_frame()
		var bob := -absf(sin(_idle_time * IDLE_BOB_SPEED)) * IDLE_BOB_AMOUNT
		var breathe := 1.0 + sin(_idle_time * 1.4) * 0.008
		sprite.position = Vector2(_bump_offset.x, bob + _bump_offset.y)
		sprite.rotation = move_toward(sprite.rotation, 0.0, delta * 4.0)
		sprite.skew = move_toward(sprite.skew, 0.0, delta * 4.0)
		sprite.scale = Vector2(breathe, 1.0 / breathe)
		shadow.scale = Vector2(1.0, 1.0)
		shadow.modulate.a = 0.2

	_apply_blink_modulate()


func _update_blink(delta: float) -> void:
	if _blink_time > 0.0:
		_blink_time -= delta
		return
	_blink_timer -= delta
	if _blink_timer <= 0.0:
		_blink_time = 0.12
		_blink_timer = randf_range(2.2, 5.0)


func _apply_blink_modulate() -> void:
	# Clignement subtil via un léger aplatissement vertical du haut du sprite
	# (impossible de modifier les yeux du spritesheet, on simule un "blink" global discret).
	if _blink_time > 0.0:
		var t := _blink_time / 0.12
		var blink := sin(t * PI)
		sprite.scale.y *= 1.0 - blink * 0.04
		sprite.scale.x *= 1.0 + blink * 0.02


func _cardinal(v: Vector2) -> Vector2:
	if absf(v.x) > absf(v.y):
		return Vector2.RIGHT if v.x > 0.0 else Vector2.LEFT
	return Vector2.DOWN if v.y > 0.0 else Vector2.UP


func _apply_frame() -> void:
	var row: int = DIRECTIONS.get(_direction, 0)
	var column := 1
	if _moving:
		var idx := int(floor(_walk_time / WALK_FRAME_TIME)) % WALK_FRAMES.size()
		column = WALK_FRAMES[idx]
		_maybe_emit_footstep(column)
	sprite.frame = row * COLUMNS + column


func _squash(x: float, y: float, duration: float) -> void:
	if _squash_tween != null and _squash_tween.is_valid():
		_squash_tween.kill()
	_squash_tween = create_tween()
	_squash_tween.tween_property(sprite, "scale", Vector2(x, y), duration * 0.5).set_ease(Tween.EASE_OUT)
	_squash_tween.tween_property(sprite, "scale", Vector2.ONE, duration).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_SINE)


func _maybe_emit_footstep(frame: int) -> void:
	if frame == _last_footstep_frame:
		return
	# Émettre sur les pas "bas" (frame de contact)
	if frame == 1 or frame == 3:
		_last_footstep_frame = frame
		_spawn_dust()
		footstep.emit(global_position + Vector2(0, 10))
	else:
		_last_footstep_frame = frame


func _spawn_dust() -> void:
	if dust == null:
		return
	dust.restart()
	dust.emitting = true
