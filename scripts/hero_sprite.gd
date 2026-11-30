extends Node2D

# Héros Kael en vue du dessus façon Pokémon : sprite sheet 4x4 animé, ombre et bulle d'alerte.

const SHEET_PATH := "res://assets/hero_overworld.png"
const FRAME_W := 32
const FRAME_H := 44
const WALK_ORDER := [1, 2, 3, 0]

var facing := Vector2i.DOWN
var walking := false
var _walk_time := 0.0
var _idle_time := 0.0
var _sprite: Sprite2D
var _shadow_scale := 1.0
var _alert_visible := false
var _alert_pop := 0.0
var _bump_tween: Tween


func _ready() -> void:
    texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
    _sprite = Sprite2D.new()
    _sprite.name = "Sprite"
    _sprite.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
    var tex := load(SHEET_PATH) as Texture2D
    if tex != null:
        _sprite.texture = tex
    _sprite.hframes = 4
    _sprite.vframes = 4
    _sprite.offset = Vector2(0, -13)
    add_child(_sprite)
    _apply_frame()


func set_facing(dir: Vector2i) -> void:
    if dir == Vector2i.ZERO:
        return
    facing = dir
    _apply_frame()


func set_walking(value: bool) -> void:
    if walking == value:
        return
    walking = value
    if not walking:
        _walk_time = 0.0
        _shadow_scale = 1.0
    _apply_frame()
    queue_redraw()


func show_alert(active: bool) -> void:
    _alert_visible = active
    _alert_pop = 1.0 if active else 0.0
    if active:
        var tw := create_tween()
        tw.tween_property(self, "_alert_pop", 1.22, 0.08).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
        tw.tween_property(self, "_alert_pop", 1.0, 0.09)
    queue_redraw()


func bump(dir: Vector2i) -> void:
    if _bump_tween != null and _bump_tween.is_valid():
        _bump_tween.kill()
    var base := position
    _bump_tween = create_tween()
    _bump_tween.tween_property(self, "position", base + Vector2(dir) * 5.0, 0.05)
    _bump_tween.tween_property(self, "position", base, 0.08)


func _process(delta: float) -> void:
    if walking:
        _walk_time += delta
        _shadow_scale = 0.88 + 0.12 * absf(cos(_walk_time * 12.0))
        _apply_frame()
        queue_redraw()
    else:
        _idle_time += delta
        if _sprite != null:
            var breathe := sin(_idle_time * 3.2) * 0.6
            _sprite.offset = Vector2(0, -13.0 + breathe)
        if _alert_visible:
            queue_redraw()


func _row_for_facing() -> int:
    if facing == Vector2i.UP:
        return 1
    if facing == Vector2i.LEFT:
        return 2
    if facing == Vector2i.RIGHT:
        return 3
    return 0


func _apply_frame() -> void:
    if _sprite == null:
        return
    var row := _row_for_facing()
    var col := 0
    if walking:
        var idx := int(floor(_walk_time * 11.5)) % WALK_ORDER.size()
        col = WALK_ORDER[idx]
        var step_bounce := -1.4 if (col == 1 or col == 3) else 0.0
        _sprite.offset = Vector2(0, -13.0 + step_bounce)
    _sprite.frame = row * 4 + col


func _draw() -> void:
    draw_colored_polygon(_ellipse(Vector2(0, 9.5), 10.5 * _shadow_scale, 4.0 * _shadow_scale), Color(0.05, 0.1, 0.06, 0.34))
    if _alert_visible:
        _draw_alert_bubble(Vector2(0, -43.0), _alert_pop)


func _draw_alert_bubble(center: Vector2, s: float) -> void:
    var pts := _ellipse(center, 10.0 * s, 9.5 * s)
    draw_colored_polygon(pts, Color("#241914"))
    draw_colored_polygon(_ellipse(center, 8.5 * s, 8.0 * s), Color("#fff8e7"))
    # Pointe vers le bas
    draw_colored_polygon(PackedVector2Array([
        center + Vector2(-3.0 * s, 7.0 * s),
        center + Vector2(3.0 * s, 7.0 * s),
        center + Vector2(0.0, 12.5 * s),
    ]), Color("#fff8e7"))
    # Point d'exclamation rouge vif
    draw_rect(Rect2(center + Vector2(-1.6 * s, -5.5 * s), Vector2(3.2 * s, 6.8 * s)), Color("#d9423a"))
    draw_rect(Rect2(center + Vector2(-1.6 * s, 2.5 * s), Vector2(3.2 * s, 2.5 * s)), Color("#d9423a"))


func _ellipse(center: Vector2, rx: float, ry: float) -> PackedVector2Array:
    var pts := PackedVector2Array()
    for i in 18:
        var a := TAU * float(i) / 18.0
        pts.append(center + Vector2(cos(a) * rx, sin(a) * ry))
    return pts
