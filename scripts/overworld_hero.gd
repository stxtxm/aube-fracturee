extends Node2D

const CLOAK = Color("#3d527d")
const CLOAK_DARK = Color("#28375a")
const TRIM = Color("#d9b56b")
const SKIN = Color("#e8c9a4")
const STEEL = Color("#9aa7bd")

var facing := Vector2i.DOWN


func set_facing(dir: Vector2i) -> void:
    if dir == Vector2i.ZERO or dir == facing:
        facing = dir if dir != Vector2i.ZERO else facing
        queue_redraw()
        return
    facing = dir
    queue_redraw()


func facing_angle() -> float:
    if facing == Vector2i.UP:
        return 0.0
    if facing == Vector2i.RIGHT:
        return PI * 0.5
    if facing == Vector2i.DOWN:
        return PI
    return -PI * 0.5


func _draw() -> void:
    # Ombre au sol.
    draw_set_transform(Vector2(0, 11), 0.0, Vector2(1.0, 0.42))
    draw_circle(Vector2.ZERO, 11.0, Color(0, 0, 0, 0.38))

    draw_set_transform(Vector2.ZERO, facing_angle(), Vector2.ONE)

    # Cape vue de dessus.
    var cloak := PackedVector2Array([
        Vector2(-9, 9), Vector2(9, 9), Vector2(8, -1), Vector2(4, -8),
        Vector2(0, -10), Vector2(-4, -8), Vector2(-8, -1)
    ])
    draw_colored_polygon(cloak, CLOAK)
    draw_polyline(
        PackedVector2Array([
            Vector2(-8, -1), Vector2(-4, -8), Vector2(0, -10),
            Vector2(4, -8), Vector2(8, -1)
        ]),
        TRIM,
        1.4
    )

    # Épaules et capuche.
    draw_circle(Vector2(-8, 2), 3.6, CLOAK_DARK)
    draw_circle(Vector2(8, 2), 3.6, CLOAK_DARK)
    draw_circle(Vector2(0, -7), 6.2, CLOAK_DARK)

    # Visage tourné vers l'avant.
    draw_circle(Vector2(0, -8.5), 3.6, SKIN)

    # Fermoir doré.
    draw_circle(Vector2(0, 1), 2.0, TRIM)

    # Épée au flanc.
    draw_line(Vector2(9, 4), Vector2(12, -12), STEEL, 2.0)
    draw_line(Vector2(10.5, -2), Vector2(13.5, -2), TRIM, 1.6)

    draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)
