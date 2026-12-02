extends Node2D

const STONE := Color("#82919a")
const STONE_EDGE := Color("#344752")
const GLYPH := Color("#f0d98a")


func _ready() -> void:
    z_index = 4
    queue_redraw()


func _draw() -> void:
    draw_colored_polygon(PackedVector2Array([
        Vector2(-13, 9), Vector2(-9, 5), Vector2(0, 4), Vector2(9, 5),
        Vector2(13, 9), Vector2(9, 13), Vector2(0, 14), Vector2(-9, 13),
    ]), Color(0.06, 0.12, 0.11, 0.35))
    var body := PackedVector2Array([
        Vector2(-9, 8), Vector2(-10, -11), Vector2(-6, -18),
        Vector2(6, -18), Vector2(10, -11), Vector2(9, 8),
    ])
    draw_colored_polygon(body, STONE_EDGE)
    var face := PackedVector2Array([
        Vector2(-7, 6), Vector2(-8, -10), Vector2(-5, -15),
        Vector2(4, -15), Vector2(7, -10), Vector2(6, 6),
    ])
    draw_colored_polygon(face, STONE)
    draw_line(Vector2(-4, -8), Vector2(0, -3), GLYPH, 2.0)
    draw_line(Vector2(0, -3), Vector2(4, -8), GLYPH, 2.0)
    draw_line(Vector2(0, -3), Vector2(0, 4), GLYPH, 2.0)
    draw_line(Vector2(-3, 1), Vector2(3, 1), GLYPH, 2.0)
    draw_circle(Vector2(0, -20), 2.0, GLYPH)
