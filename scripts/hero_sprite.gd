extends Node2D

# Affiche le héros avec animation de marche/idle et petits effets de vie.

signal footstep(pos: Vector2)

const SPRITE_SHEET := preload("res://art/generated/hero_sheet.png")

const COLUMNS := 4
const ROWS := 4
const DIRECTIONS := {
	Vector2i.DOWN: 0,
	Vector2i.LEFT: 1,
	Vector2i.RIGHT: 2,
	Vector2i.UP: 3,
}
const IDLE_FRAME := 0
const WALK_FRAMES := [1, 2, 3, 2]
const WALK_FPS := 9.0
const IDLE_BOB := 1.2
const WALK_BOB := 2.4

var facing := Vector2i.DOWN
var walking := false
var _frame_timer := 0.0
var _frame_index := 0
var _idle_time := 0.0
var _walk_time := 0.0
var _last_footstep_frame := -1
var _bump_offset := Vector2.ZERO

@onready var sprite: Sprite2D = Sprite2D.new()
@onready var shadow: Polygon2D = Polygon2D.new()


func _ready() -> void:
	shadow.polygon = PackedVector2Array([
		Vector2(-8, 0),
		Vector2(8, 0),
		Vector2(11, 3),
		Vector2(8, 6),
		Vector2(-8, 6),
		Vector2(-11, 3),
	])
	shadow.color = Color(0.08, 0.12, 0.08, 0.28)
	shadow.position = Vector2(0, 10)
	add_child(shadow)

	sprite.texture = SPRITE_SHEET
	sprite.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	sprite.centered = true
	sprite.hframes = COLUMNS
	sprite.vframes = ROWS
	sprite.position = Vector2(0, -2)
	add_child(sprite)
	_apply_frame()


func _process(delta: float) -> void:
	if walking:
		_walk_time += delta
		_frame_timer += delta
		var frame_duration := 1.0 / WALK_FPS
		while _frame_timer >= frame_duration:
			_frame_timer -= frame_duration
			_frame_index = (_frame_index + 1) % WALK_FRAMES.size()
			_apply_frame()
			_maybe_emit_footstep()
		# Bob de marche + léger squash
		var bob := sin(_walk_time * WALK_FPS * TAU * 0.5) * WALK_BOB
		sprite.position = Vector2(_bump_offset.x, -2.0 - absf(bob) + _bump_offset.y)
		sprite.scale.x = 1.0 + sin(_walk_time * WALK_FPS * TAU * 0.5) * 0.03
		sprite.scale.y = 1.0 - sin(_walk_time * WALK_FPS * TAU * 0.5) * 0.03
		shadow.scale.x = 1.0 - absf(bob) * 0.015
	else:
		_idle_time += delta
		var idle_bob := sin(_idle_time * 2.4) * IDLE_BOB
		sprite.position = Vector2(_bump_offset.x, -2.0 - idle_bob * 0.5 + _bump_offset.y)
		sprite.scale = sprite.scale.lerp(Vector2.ONE, minf(1.0, delta * 12.0))
		shadow.scale = shadow.scale.lerp(Vector2.ONE, minf(1.0, delta * 10.0))


func set_facing(dir: Vector2i) -> void:
	if dir == Vector2i.ZERO or dir == facing:
		return
	facing = dir
	_apply_frame()


func set_walking(active: bool) -> void:
	if walking == active:
		return
	walking = active
	_frame_timer = 0.0
	_frame_index = 0
	_last_footstep_frame = -1
	_walk_time = 0.0
	if not walking:
		sprite.position = Vector2(0, -2)
		sprite.scale = Vector2.ONE
		shadow.scale = Vector2.ONE
	_apply_frame()


func bump(dir: Vector2i) -> void:
	var bump_dir := Vector2(dir)
	if bump_dir == Vector2.ZERO:
		bump_dir = Vector2.DOWN
	var tween := create_tween()
	tween.tween_property(self, "_bump_offset", bump_dir * 3.0, 0.05)
	tween.tween_property(self, "_bump_offset", Vector2.ZERO, 0.08)


func _apply_frame() -> void:
	var row: int = DIRECTIONS.get(facing, 0)
	var column: int = IDLE_FRAME
	if walking:
		column = WALK_FRAMES[_frame_index]
	sprite.frame = row * COLUMNS + column


func _maybe_emit_footstep() -> void:
	var frame: int = WALK_FRAMES[_frame_index]
	if frame == _last_footstep_frame:
		return
	# Émettre sur les pas "bas" (frame de contact)
	if frame == 1 or frame == 3:
		_last_footstep_frame = frame
		footstep.emit(global_position + Vector2(0, 10))
	else:
		_last_footstep_frame = frame
