extends RefCounted
## Sauvegarde unique : écriture atomique (fichier temporaire + renommage) et
## migrations de format. Tout ce qui est lu d'un fichier est validé ici avant
## d'atteindre le jeu (le fichier peut être corrompu ou modifié).

const FORMAT_VERSION := 2
const FACINGS := ["up", "down", "left", "right"]
# Format v1 (≤ 0.9.7) : équipement en liste, emplacements déduits de ces ids figés.
const V1_SLOTS := {
	"bronze_blade": "weapon", "warden_blade": "weapon",
	"leather_coat": "armor", "warden_coat": "armor",
	"heart_charm": "charm",
}


static func write_data(path: String, data: Dictionary) -> bool:
	if not is_valid(data):
		push_error("Refus d'écrire une sauvegarde invalide.")
		return false
	var tmp := path + ".tmp"
	var file := FileAccess.open(tmp, FileAccess.WRITE)
	if file == null:
		push_error("Ouverture de la sauvegarde impossible (%s)." % error_string(FileAccess.get_open_error()))
		return false
	file.store_string(JSON.stringify(data, "\t"))
	file.flush()
	var error := file.get_error()
	file.close()
	if error != OK:
		push_error("Écriture de la sauvegarde impossible (%s)." % error_string(error))
		return false
	var final_abs := ProjectSettings.globalize_path(path)
	var tmp_abs := ProjectSettings.globalize_path(tmp)
	if DirAccess.rename_absolute(tmp_abs, final_abs) != OK:
		# Certaines plateformes refusent d'écraser : on retire l'ancienne puis on renomme.
		DirAccess.remove_absolute(final_abs)
		if DirAccess.rename_absolute(tmp_abs, final_abs) != OK:
			push_error("Remplacement de la sauvegarde impossible.")
			return false
	return true


## Renvoie la sauvegarde migrée au format courant, ou {} si absente/invalide.
static func read_data(path: String) -> Dictionary:
	if not FileAccess.file_exists(path):
		return {}
	var text := FileAccess.get_file_as_string(path)
	var parsed: Variant = JSON.parse_string(text)
	if typeof(parsed) != TYPE_DICTIONARY:
		push_warning("Sauvegarde illisible ; elle est ignorée.")
		return {}
	var data := migrate(parsed)
	if not is_valid(data):
		push_warning("Sauvegarde invalide ou incompatible ; elle est ignorée.")
		return {}
	return data


static func delete(path: String) -> void:
	if FileAccess.file_exists(path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(path))


static func migrate(data: Dictionary) -> Dictionary:
	if is_int(data.get("format_version")) and int(data["format_version"]) == 1:
		return _from_v1(data)
	return data


static func _from_v1(old: Dictionary) -> Dictionary:
	var items := {}
	var equipment := {}
	if typeof(old.get("equipment")) == TYPE_ARRAY:
		for raw_id in old["equipment"]:
			var id := str(raw_id)
			if V1_SLOTS.has(id) and not equipment.has(V1_SLOTS[id]):
				items[id] = 1
				equipment[V1_SLOTS[id]] = id
	# Les charges de soin de la v1 deviennent des Toniques.
	var tonics := 2
	if is_int(old.get("heals")):
		tonics = clampi(int(old["heals"]), 0, 2)
	items["tonic"] = tonics + 1
	return {
		"format_version": FORMAT_VERSION,
		"level": old.get("level", 1),
		"xp": old.get("xp", 0),
		"hp": old.get("hp", 1),
		"gold": old.get("gold", 0),
		"items": items,
		"equipment": equipment,
		# Un joueur de la v1 a déjà vécu l'introduction et ses premiers combats.
		"flags": {"legacy_save": true, "intro_done": true, "first_battle_done": true},
		"map": "island",
		"cell": [old.get("hero_x", 0), old.get("hero_y", 0)],
		"facing": "down",
		"playtime": 0,
	}


static func is_valid(data: Dictionary) -> bool:
	if not is_int(data.get("format_version")) or int(data["format_version"]) != FORMAT_VERSION:
		return false
	for key in ["level", "xp", "hp", "gold"]:
		if not is_int(data.get(key)) or int(data[key]) < 0:
			return false
	if int(data["level"]) < 1 or int(data["level"]) > 99 or int(data["hp"]) < 1:
		return false
	if typeof(data.get("items")) != TYPE_DICTIONARY or typeof(data.get("equipment")) != TYPE_DICTIONARY:
		return false
	for id in data["items"]:
		if typeof(id) != TYPE_STRING or not is_int(data["items"][id]) or int(data["items"][id]) < 0:
			return false
	for slot in data["equipment"]:
		if typeof(data["equipment"][slot]) != TYPE_STRING:
			return false
	if typeof(data.get("flags")) != TYPE_DICTIONARY:
		return false
	if typeof(data.get("map")) != TYPE_STRING or str(data["map"]).is_empty():
		return false
	var cell: Variant = data.get("cell")
	if typeof(cell) != TYPE_ARRAY or cell.size() != 2 or not is_int(cell[0]) or not is_int(cell[1]):
		return false
	if int(cell[0]) < 0 or int(cell[1]) < 0:
		return false
	if not FACINGS.has(str(data.get("facing", ""))):
		return false
	var playtime: Variant = data.get("playtime", 0)
	return typeof(playtime) in [TYPE_INT, TYPE_FLOAT] and is_finite(float(playtime)) and float(playtime) >= 0.0


static func is_int(value: Variant) -> bool:
	if typeof(value) == TYPE_INT:
		return true
	return typeof(value) == TYPE_FLOAT and is_finite(value) and floorf(value) == value
