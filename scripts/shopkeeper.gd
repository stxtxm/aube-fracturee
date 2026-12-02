extends Node2D

const WOOD := Color("#67432e")
const WOOD_LIGHT := Color("#a97546")
const CANOPY := Color("#a94f47")
const CANOPY_LIGHT := Color("#e7bd77")
const SKIN := Color("#e8b483")
const HAIR := Color("#423047")
const COAT := Color("#376d65")


func _ready() -> void:
    z_index = 4
    queue_redraw()


func _draw() -> void:
    draw_colored_polygon(PackedVector2Array([
        Vector2(-21, 12), Vector2(-15, 8), Vector2(0, 7), Vector2(15, 8),
        Vector2(21, 12), Vector2(15, 15), Vector2(0, 16), Vector2(-15, 15),
    ]), Color(0.05, 0.1, 0.12, 0.35))

    draw_rect(Rect2(-18, -31, 36, 15), WOOD)
    draw_rect(Rect2(-16, -29, 32, 9), CANOPY)
    for stripe_x in [-12, 0, 12]:
        draw_colored_polygon(PackedVector2Array([
            Vector2(stripe_x - 4, -29), Vector2(stripe_x + 2, -29),
            Vector2(stripe_x + 6, -20), Vector2(stripe_x, -20),
        ]), CANOPY_LIGHT)
    draw_rect(Rect2(-19, -20, 38, 3), WOOD_LIGHT)
    draw_rect(Rect2(-17, -17, 3, 21), WOOD)
    draw_rect(Rect2(14, -17, 3, 21), WOOD)

    draw_rect(Rect2(-6, -17, 12, 12), SKIN)
    draw_rect(Rect2(-7, -19, 14, 5), HAIR)
    draw_rect(Rect2(-8, -15, 3, 7), HAIR)
    draw_rect(Rect2(5, -15, 3, 7), HAIR)
    draw_rect(Rect2(-3, -12, 2, 2), Color("#302639"))
    draw_rect(Rect2(2, -12, 2, 2), Color("#302639"))
    draw_rect(Rect2(-7, -6, 14, 9), COAT)
    draw_rect(Rect2(-8, 1, 16, 3), Color("#d2b778"))

    draw_rect(Rect2(-20, -4, 40, 13), WOOD)
    draw_rect(Rect2(-18, -2, 36, 8), WOOD_LIGHT)
    draw_rect(Rect2(-8, 0, 16, 3), Color("#d6bd82"))
    draw_rect(Rect2(-15, 10, 7, 3), WOOD)
    draw_rect(Rect2(8, 10, 7, 3), WOOD)
