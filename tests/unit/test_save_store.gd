extends "res://tests/lib/test_case.gd"
## Sauvegarde : écriture atomique, validation, migration v1 → v2.

const SaveStore = preload("res://engine/core/save_store.gd")
const PATH := "user://test_store.json"


func after_each() -> void:
	SaveStore.delete(PATH)


func test_round_trip() -> void:
	var data: Dictionary = Game.to_save()
	ok(SaveStore.write_data(PATH, data), "écriture")
	ok(not FileAccess.file_exists(PATH + ".tmp"), "pas de fichier temporaire résiduel")
	var read := SaveStore.read_data(PATH)
	eq(int(read["level"]), Game.level, "niveau relu")
	eq(read["map"], Game.map_id, "carte relue")
	eq(int(read["format_version"]), SaveStore.FORMAT_VERSION, "version")


func test_rejects_invalid_data() -> void:
	var data: Dictionary = Game.to_save()
	data["hp"] = -5
	ok(not SaveStore.write_data(PATH, data), "une sauvegarde invalide n'est pas écrite")
	var file := FileAccess.open(PATH, FileAccess.WRITE)
	file.store_string("{ pas du json")
	file.close()
	eq(SaveStore.read_data(PATH), {}, "un fichier corrompu donne {}")


func test_migrates_v1_saves() -> void:
	var v1 := {
		"format_version": 1, "level": 4, "xp": 10, "hp": 30, "gold": 55, "heals": 2, "wins": 6,
		"hero_x": 12, "hero_y": 9, "signal_sent": false, "equipment": ["bronze_blade", "heart_charm"],
	}
	var file := FileAccess.open(PATH, FileAccess.WRITE)
	file.store_string(JSON.stringify(v1))
	file.close()
	var data := SaveStore.read_data(PATH)
	ok(not data.is_empty(), "la v1 est lue")
	eq(int(data["format_version"]), SaveStore.FORMAT_VERSION, "migrée en v2")
	eq(int(data["level"]), 4, "niveau conservé")
	eq(int(data["gold"]), 55, "or conservé")
	eq(data["equipment"].get("weapon"), "bronze_blade", "arme convertie")
	eq(data["equipment"].get("charm"), "heart_charm", "talisman converti")
	ok(int(data["items"].get("tonic", 0)) >= 2, "soins convertis en toniques")
	ok(data["flags"].get("intro_done", false), "l'introduction est considérée comme vue")
	ok(Game.apply_save(data), "la sauvegarde migrée s'applique")
	eq(Game.equipped("weapon"), "bronze_blade", "équipement actif après migration")
