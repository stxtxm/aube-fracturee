extends Node2D

# Affiche le héros avec animation 8 frames (idle respirant, clignement d'yeux, cycle de marche fluide).

signal footstep(pos: Vector2)

const SPRITE_SHEET := preload("res://assets/hero_overworld.png")

const COLUMNS := 8
const ROWS := 4
const DIRECTIONS := {
	Vector2.DOWN: 0,
	Vector2.UP: 1,
	Vector2.LEFT: 2,
	Vector2.RIGHT: 3,
}
const WALK_FRAMES := [3, 4, 5, 6]

const WALK_FRAME_TIME := 0.082
const IDLE_BREATH_SPEED := 2.4
const WALK_BOB_AMOUNT := 1.25
const WALK_SWAY_AMOUNT := 0.045
const LEAN_AMOUNT := 0.065
const VISUAL_SCALE := Vector2(1.08, 1.08)

var _direction: Vector2 = Vector2.DOWN
var _moving := false
var _speed_scale := 1.0
var _walk_time := 0.0
var _idle_time := 0.0
var _blink_timer := 2.5
var _blink_time := 0.0
var _bump_tween: Tween
var _squash_tween: Tween
var _spawn_tween: Tween
var _rest_tween: Tween
var _rest_ring: Line2D
var _bump_offset := Vector2.ZERO
var _impulse_scale := Vector2.ONE
var _last_footstep_idx := -1
var _in_tall_grass := false

var sprite: Sprite2D
var shadow: Polygon2D


func _ready() -> void:
	z_index = 1
	shadow = Polygon2D.new()
	shadow.polygon = _ellipse_pts(10.0, 3.8)
	shadow.color = Color(0.05, 0.09, 0.04, 0.28)
	shadow.position = Vector2(0, 10.5)
	add_child(shadow)

	sprite = Sprite2D.new()
	sprite.texture = SPRITE_SHEET
	sprite.hframes = COLUMNS
	sprite.vframes = ROWS
	sprite.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	sprite.centered = true
	sprite.offset = Vector2(0, -8)
	add_child(sprite)

	_apply_frame()
	_blink_timer = randf_range(2.0, 4.5)


func set_facing(direction: Vector2) -> void:
	if direction != Vector2.ZERO:
		var next := _cardinal(direction)
		if next != _direction:
			_direction = next
			_apply_frame()


func set_move_speed_scale(scale_val: float) -> void:
	_speed_scale = clampf(scale_val, 0.45, 1.35)


func set_in_tall_grass(inside: bool) -> void:
	_in_tall_grass = inside


func set_walking(walking: bool, direction: Vector2 = Vector2.ZERO) -> void:
	set_moving(walking, direction)


func set_moving(moving: bool, direction: Vector2 = Vector2.ZERO) -> void:
	if direction != Vector2.ZERO:
		_direction = _cardinal(direction)
	var was_moving := _moving
	_moving = moving
	if not _moving:
		_walk_time = 0.0
		_last_footstep_idx = -1
		_apply_frame()
		if was_moving:
			_squash(1.06, 0.94, 0.11)
	else:
		if not was_moving:
			_squash(0.93, 1.07, 0.09)


func bump(direction: Vector2 = Vector2.ZERO) -> void:
	if _bump_tween != null and _bump_tween.is_valid():
		_bump_tween.kill()
	var bump_dir := direction if direction != Vector2.ZERO else -_direction
	var dir := bump_dir * 2.2
	_bump_offset = Vector2.ZERO
	_bump_tween = create_tween()
	_bump_tween.tween_property(self, "_bump_offset", dir, 0.045).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	_bump_tween.tween_property(self, "_bump_offset", Vector2.ZERO, 0.11).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
	_squash(1.1, 0.9, 0.1)


func play_spawn() -> void:
	if _spawn_tween != null and _spawn_tween.is_valid():
		_spawn_tween.kill()
	_impulse_scale = Vector2(0.7, 1.3)
	sprite.modulate.a = 0.0
	_spawn_tween = create_tween()
	_spawn_tween.set_parallel(true)
	_spawn_tween.tween_property(self, "_impulse_scale", Vector2(1.08, 0.92), 0.12).set_ease(Tween.EASE_OUT)
	_spawn_tween.tween_property(sprite, "modulate:a", 1.0, 0.1)
	_spawn_tween.chain().tween_property(self, "_impulse_scale", Vector2.ONE, 0.18).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_ELASTIC)


func play_rest() -> void:
	if sprite == null:
		return
	if _rest_tween != null and _rest_tween.is_valid():
		_rest_tween.kill()
	if _rest_ring != null and is_instance_valid(_rest_ring):
		_rest_ring.queue_free()

	_squash(0.86, 1.16, 0.28)
	_rest_tween = create_tween()
	_rest_tween.tween_property(sprite, "modulate", Color("#b9f4d0"), 0.14)
	_rest_tween.tween_property(sprite, "modulate", Color.WHITE, 0.32)

	_rest_ring = Line2D.new()
	_rest_ring.width = 1.5
	_rest_ring.default_color = Color("#ffe28a")
	_rest_ring.closed = true
	_rest_ring.z_index = 3
	for i in 24:
		var angle := TAU * float(i) / 24.0
		_rest_ring.add_point(Vector2(cos(angle), sin(angle)) * 9.0)
	_rest_ring.scale = Vector2.ONE * 0.65
	add_child(_rest_ring)

	var ring_tween := create_tween()
	ring_tween.set_parallel(true)
	ring_tween.tween_property(_rest_ring, "scale", Vector2.ONE * 2.0, 0.48).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	ring_tween.tween_property(_rest_ring, "modulate:a", 0.0, 0.48)
	ring_tween.chain().tween_callback(_rest_ring.queue_free)


func _process(delta: float) -> void:
	_idle_time += delta
	_update_blink(delta)

	var anim_scale := Vector2.ONE
	if _moving:
		_walk_time += delta * _speed_scale
		_apply_frame()
		var cycle_pos := _walk_time / WALK_FRAME_TIME
		# Onde synchronisée sur les 2 contacts de pied (frames 0 et 2 de WALK_FRAMES)
		var step_phase := cycle_pos * PI * 0.5
		var lift := absf(sin(step_phase))
		var bob := -lift * WALK_BOB_AMOUNT
		var sway := sin(step_phase) * WALK_SWAY_AMOUNT
		var lean := _direction.x * LEAN_AMOUNT
		var grass_dip := 1.2 if _in_tall_grass else 0.0

		sprite.position = Vector2(_bump_offset.x, bob + grass_dip + _bump_offset.y)
		sprite.rotation = lerpf(sprite.rotation, sway + lean * 0.25, clampf(delta * 18.0, 0.0, 1.0))
		sprite.skew = lerpf(sprite.skew, lean * 0.08, clampf(delta * 18.0, 0.0, 1.0))

		var stretch := 1.0 + lift * 0.032
		anim_scale = Vector2(1.0 / stretch, stretch)

		var shadow_s := 1.0 - lift * 0.1
		shadow.scale = Vector2(shadow_s, shadow_s)
		shadow.modulate.a = 0.92 - lift * 0.18
	else:
		_apply_frame()
		var breath := sin(_idle_time * IDLE_BREATH_SPEED)
		var bob := -maxf(0.0, breath) * 0.35
		var grass_dip := 1.0 if _in_tall_grass else 0.0
		sprite.position = Vector2(_bump_offset.x, bob + grass_dip + _bump_offset.y)
		sprite.rotation = lerpf(sprite.rotation, 0.0, clampf(delta * 14.0, 0.0, 1.0))
		sprite.skew = lerpf(sprite.skew, 0.0, clampf(delta * 14.0, 0.0, 1.0))
		var scale_b := 1.0 + breath * 0.012
		anim_scale = Vector2(scale_b, 1.0 / scale_b)
		shadow.scale = Vector2.ONE
		shadow.modulate.a = 1.0

	sprite.scale = anim_scale * _impulse_scale * VISUAL_SCALE


func _update_blink(delta: float) -> void:
	if _blink_time > 0.0:
		_blink_time -= delta
		return
	_blink_timer -= delta
	if _blink_timer <= 0.0:
		_blink_time = 0.13
		_blink_timer = randf_range(2.4, 5.2)


func _cardinal(v: Vector2) -> Vector2:
	if absf(v.x) > absf(v.y):
		return Vector2.RIGHT if v.x > 0.0 else Vector2.LEFT
	return Vector2.DOWN if v.y > 0.0 else Vector2.UP


func _apply_frame() -> void:
	if sprite == null:
		return
	var row: int = DIRECTIONS.get(_direction, 0)
	var column := 0
	if _moving:
		var idx := int(floor(_walk_time / WALK_FRAME_TIME)) % WALK_FRAMES.size()
		column = WALK_FRAMES[idx]
		_maybe_emit_footstep(idx)
	else:
		if _blink_time > 0.0 and _direction != Vector2.UP:
			column = 2
		elif sin(_idle_time * IDLE_BREATH_SPEED) > 0.35:
			column = 1
		else:
			column = 0
	sprite.frame = row * COLUMNS + column


func _squash(x: float, y: float, duration: float) -> void:
	if _squash_tween != null and _squash_tween.is_valid():
		_squash_tween.kill()
	_squash_tween = create_tween()
	_squash_tween.tween_property(self, "_impulse_scale", Vector2(x, y), duration * 0.45).set_ease(Tween.EASE_OUT)
	_squash_tween.tween_property(self, "_impulse_scale", Vector2.ONE, duration).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_SINE)


func _maybe_emit_footstep(walk_idx: int) -> void:
	if walk_idx == _last_footstep_idx:
		return
	_last_footstep_idx = walk_idx
	# Émission sur les deux poses de contact au sol (index 0 = pied G, index 2 = pied D)
	if walk_idx == 0 or walk_idx == 2:
		footstep.emit(global_position + Vector2(0, 9))


func _ellipse_pts(rx: float, ry: float) -> PackedVector2Array:
	var pts := PackedVector2Array()
	for i in 16:
		var a := TAU * float(i) / 16.0
		pts.append(Vector2(cos(a) * rx, sin(a) * ry))
	return pts
