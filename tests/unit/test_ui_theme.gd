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


## La taille logique suit le petit côté : lisible sur téléphone, aérée sur bureau.
func test_base_size_adapts_to_every_screen() -> void:
	eq(UI.base_size(Vector2(1080, 2424), 2.0), Vector2i(540, 960), "téléphone debout")
	eq(UI.base_size(Vector2(2424, 1080), 2.0), Vector2i(960, 540), "téléphone couché")
	eq(UI.base_size(Vector2(1280, 720)), Vector2i(1280, 720), "fenêtre de bureau")
	eq(UI.base_size(Vector2(3840, 2160)), Vector2i(1280, 720), "écran 4K : même mise en page, plus grande")
	eq(UI.base_size(Vector2(800, 600)), Vector2i(1066, 600), "petite fenêtre")
	eq(UI.base_size(Vector2.ZERO), Vector2i(960, 540), "fenêtre sans taille (headless)")
