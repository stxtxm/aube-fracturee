extends Node2D

# Petit héros dessiné en formes simples (aucune texture à importer).

const SKIN := Color("#f2c49b")
const SKIN_DARK := Color("#d9a97f")
const HAIR := Color("#5b3a24")
const CAP := Color("#d9574f")
const CAP_DARK := Color("#ac3f3a")
const TUNIC := Color("#4f7fc0")
const TUNIC_DARK := Color("#3a5f95")
const PANTS := Color("#3b3547")
const BOOT := Color("#4a3524")
const OUTLINE := Color("#2c2018")
const SHADOW := Color(0, 0, 0, 0.22)
const GOLD_BUCKLE := Color("#e8c65a")

var facing := Vector2i.DOWN
var walking := false
var _t := 0.0


func _ready() -> void:
    z_index = 2


func set_facing(dir: Vector2i) -> void:
    facing = dir
    queue_redraw()


func set_walking(value: bool) -> void:
    if walking == value:
        return
    walking = value
    _t = 0.0
    queue_redraw()


func bump(dir: Vector2i) -> void:
    var base := position
    var tw := create_tween()
    tw.tween_property(self, "position", base + Vector2(dir) * 5.0, 0.06)
    tw.tween_property(self, "position", base, 0.09)


func _process(delta: float) -> void:
    if walking:
        _t += delta
        queue_redraw()


func _draw() -> void:
    var step := 0.0
    if walking:
        step = sin(_t * 22.0)
    var lift := absf(step) * 1.2
    draw_colored_polygon(_ellipse(Vector2(0, 13), 11.0, 4.0), SHADOW)

    # Jambes et bottes
    var left_y := 8.0 - step * 2.0
    var right_y := 8.0 + step * 2.0
    draw_rect(Rect2(-7, 2, 5, 8 + 0), PANTS)
    draw_rect(Rect2(2, 2, 5, 8), PANTS)
    draw_rect(Rect2(-7, left_y + 2, 5, 4), BOOT)
    draw_rect(Rect2(2, right_y + 2, 5, 4), BOOT)

    # Torse
    draw_rect(Rect2(-8, -6, 16, 12), OUTLINE)
    draw_rect(Rect2(-7, -5, 14, 10), TUNIC)
    draw_rect(Rect2(-2, -5, 4, 10), TUNIC_DARK)
    draw_rect(Rect2(-8, 3, 16, 3), Color("#7a5232"))
    draw_rect(Rect2(-1, 3, 4, 3), GOLD_BUCKLE)

    # Bras
    var arm_swing := step * 1.5
    draw_rect(Rect2(-11, -4 + arm_swing, 4, 8), TUNIC_DARK)
    draw_rect(Rect2(7, -4 - arm_swing, 4, 8), TUNIC_DARK)
    draw_rect(Rect2(-11, 3 + arm_swing, 4, 3), SKIN)
    draw_rect(Rect2(7, 3 - arm_swing, 4, 3), SKIN)

    # Tête
    var head_y := -14.0 - lift * 0.4
    draw_circle(Vector2(0, head_y), 8.0, OUTLINE)
    draw_circle(Vector2(0, head_y), 7.0, SKIN)
    draw_rect(Rect2(-7, head_y + 3, 14, 3), SKIN_DARK)

    if facing == Vector2i.UP:
        draw_circle(Vector2(0, head_y - 1), 7.0, HAIR)
    else:
        draw_rect(Rect2(-5, head_y + 1, 2, 3), OUTLINE)
        draw_rect(Rect2(3, head_y + 1, 2, 3), OUTLINE)
        draw_rect(Rect2(-2, head_y + 5, 4, 1.5), Color("#8a5a4a"))
        if facing == Vector2i.LEFT:
            draw_rect(Rect2(-7, head_y - 2, 2, 4), HAIR)
        elif facing == Vector2i.RIGHT:
            draw_rect(Rect2(5, head_y - 2, 2, 4), HAIR)

    # Casquette
    draw_circle(Vector2(0, head_y - 4), 7.0, CAP_DARK)
    draw_circle(Vector2(0, head_y - 5), 6.0, CAP)
    draw_rect(Rect2(-2, head_y - 10, 4, 3), CAP_DARK)
    if facing == Vector2i.DOWN:
        draw_rect(Rect2(-7, head_y - 3, 14, 2), CAP_DARK)
    elif facing == Vector2i.LEFT:
        draw_rect(Rect2(-9, head_y - 4, 5, 2), CAP_DARK)
    elif facing == Vector2i.RIGHT:
        draw_rect(Rect2(4, head_y - 4, 5, 2), CAP_DARK)


func _ellipse(center: Vector2, rx: float, ry: float) -> PackedVector2Array:
    var pts := PackedVector2Array()
    for i in 20:
        var a := TAU * float(i) / 20.0
        pts.append(center + Vector2(cos(a) * rx, sin(a) * ry))
    return pts
