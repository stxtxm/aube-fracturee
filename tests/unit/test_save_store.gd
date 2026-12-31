extends "res://tests/lib/test_case.gd"
## Sauvegarde : écriture atomique, validation, mise de côté des anciens formats.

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


## L'île des formats 1 et 2 n'existe plus : la partie est mise de côté, jamais effacée.
func test_old_island_save_is_archived() -> void:
	var v2 := JSON.stringify({"format_version": 2, "level": 4, "map": "island", "cell": [12, 9]})
	var file := FileAccess.open(PATH, FileAccess.WRITE)
	file.store_string(v2)
	file.close()
	eq(SaveStore.read_data(PATH), {}, "elle n'est pas chargée")
	ok(not FileAccess.file_exists(PATH), "elle libère l'emplacement")
	var archive := SaveStore.archive_path(PATH)
	eq(FileAccess.get_file_as_string(archive), v2, "elle est conservée telle quelle")
	SaveStore.delete(archive)


func test_future_save_is_left_alone() -> void:
	var file := FileAccess.open(PATH, FileAccess.WRITE)
	file.store_string(JSON.stringify({"format_version": SaveStore.FORMAT_VERSION + 1}))
	file.close()
	eq(SaveStore.read_data(PATH), {}, "format inconnu : ignoré")
	ok(FileAccess.file_exists(PATH), "mais le fichier reste en place")
