extends Node2D

const WOOD := Color("#573723")
const WOOD_LIGHT := Color("#c18a4e")
const CANOPY := Color("#d84d47")
const CANOPY_LIGHT := Color("#ffe4a3")
const SIGN := Color("#183b47")
const GOLD := Color("#ffdb78")
const SKIN := Color("#ffd09d")
const HAIR := Color("#423047")
const COAT := Color("#278d81")


func _ready() -> void:
    z_index = 7
    queue_redraw()


func _draw() -> void:
    draw_colored_polygon(PackedVector2Array([
        Vector2(-27, 15), Vector2(-19, 9), Vector2(0, 7), Vector2(19, 9),
        Vector2(27, 15), Vector2(19, 19), Vector2(0, 20), Vector2(-19, 19),
    ]), Color(0.02, 0.06, 0.08, 0.52))

    draw_rect(Rect2(-24, -45, 48, 14), WOOD)
    draw_rect(Rect2(-22, -43, 44, 10), SIGN)
    draw_rect(Rect2(-25, -46, 50, 2), GOLD)
    draw_rect(Rect2(-25, -32, 50, 2), GOLD)
    draw_string(ThemeDB.fallback_font, Vector2(-15, -35), "SHOP", HORIZONTAL_ALIGNMENT_CENTER, 30, 8, GOLD)
    draw_rect(Rect2(-22, -31, 4, 17), WOOD_LIGHT)
    draw_rect(Rect2(18, -31, 4, 17), WOOD_LIGHT)

    draw_rect(Rect2(-26, -19, 52, 18), WOOD)
    draw_rect(Rect2(-24, -17, 48, 10), CANOPY)
    for stripe_x in [-18, -6, 6, 18]:
        draw_colored_polygon(PackedVector2Array([
            Vector2(stripe_x - 4, -17), Vector2(stripe_x + 2, -17),
            Vector2(stripe_x + 6, -7), Vector2(stripe_x, -7),
        ]), CANOPY_LIGHT)
    draw_rect(Rect2(-27, -7, 54, 4), GOLD)
    for stripe_x in [-20, -8, 4, 16]:
        draw_circle(Vector2(stripe_x, -3), 2.0, CANOPY)

    draw_rect(Rect2(-5, -17, 10, 11), SKIN)
    draw_rect(Rect2(-7, -20, 14, 5), HAIR)
    draw_rect(Rect2(-8, -16, 3, 7), HAIR)
    draw_rect(Rect2(5, -16, 3, 7), HAIR)
    draw_rect(Rect2(-3, -12, 2, 2), Color("#302639"))
    draw_rect(Rect2(2, -12, 2, 2), Color("#302639"))
    draw_rect(Rect2(-8, -6, 16, 12), COAT)
    draw_rect(Rect2(-9, 3, 18, 3), GOLD)
    draw_rect(Rect2(-11, 6, 22, 8), WOOD)
    draw_rect(Rect2(-9, 7, 18, 4), WOOD_LIGHT)
    draw_rect(Rect2(-18, 14, 8, 3), WOOD)
    draw_rect(Rect2(10, 14, 8, 3), WOOD)

    draw_circle(Vector2(-25, -24), 3.0, GOLD)
    draw_circle(Vector2(-25, -24), 1.2, Color("#fff4bf"))
