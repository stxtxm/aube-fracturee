extends "res://tests/lib/test_case.gd"
## Layout helpers for narrow phones, short landscape screens, and cutouts.

const UI = preload("res://engine/ui/ui_theme.gd")


func test_centered_rect_fits_portrait_phone() -> void:
	var rect := UI.centered_rect(Vector2(360, 800), Vector2(1080, 620))
	eq(rect.position.x, 16.0, "marge horizontale")
	eq(rect.size, Vector2(328, 620), "dimensions contenues dans l'écran")


func test_centered_rect_respects_safe_insets() -> void:
	var rect := UI.centered_rect(Vector2(800, 360), Vector2(1080, 620), 16.0, Vector4(28, 20, 8, 24))
	eq(rect.position.x, 28.0, "encoche gauche")
	eq(rect.position.y, 20.0, "encoche haute")
	eq(rect.size, Vector2(756, 316), "dimensions dans la zone sûre")
