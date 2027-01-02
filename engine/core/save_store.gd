extends RefCounted
## Sauvegarde unique : écriture atomique (fichier temporaire + renommage) et
## mise de côté des anciens formats. Tout ce qui est lu d'un fichier est validé ici
## avant d'atteindre le jeu (le fichier peut être corrompu ou modifié).

const FORMAT_VERSION := 4
const FACINGS := ["up", "down", "left", "right"]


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


## Renvoie la sauvegarde, ou {} si elle est absente, invalide ou d'un ancien format.
static func read_data(path: String) -> Dictionary:
	if not FileAccess.file_exists(path):
		return {}
	var text := FileAccess.get_file_as_string(path)
	var parsed: Variant = JSON.parse_string(text)
	if typeof(parsed) != TYPE_DICTIONARY:
		push_warning("Sauvegarde illisible ; elle est ignorée.")
		return {}
	var data: Dictionary = parsed
	if is_int(data.get("format_version")) and int(data["format_version"]) in range(1, FORMAT_VERSION):
		# L'histoire et les quartiers de cette partie n'existent plus : elle est gardée à côté, jamais effacée.
		DirAccess.rename_absolute(ProjectSettings.globalize_path(path), ProjectSettings.globalize_path(archive_path(path, int(data["format_version"]))))
		return {}
	if not is_valid(data):
		push_warning("Sauvegarde invalide ou incompatible ; elle est ignorée.")
		return {}
	return data


static func delete(path: String) -> void:
	if FileAccess.file_exists(path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(path))


## Où est rangée une partie d'un ancien format.
static func archive_path(path: String, version: int) -> String:
	return "%s_ancienne_v%d.json" % [path.get_basename(), version]


static func has_archive(path: String) -> bool:
	return range(1, FORMAT_VERSION).any(func(version: int) -> bool: return FileAccess.file_exists(archive_path(path, version)))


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
