extends Node
## Autoload « Content » : registre de tout le contenu du jeu (res://data).
## Les systèmes ne lisent jamais les JSON eux-mêmes : ils passent par ici.
## Le contenu est validé au chargement ; les erreurs sont listées dans `errors`
## (et affichées dans la console) — le test « content » exige zéro erreur.

const ContentValidator = preload("res://engine/core/content_validator.gd")
const DATA_DIR := "res://data"

var config: Dictionary = {}
var items: Dictionary = {}
var skills: Dictionary = {}
var enemies: Dictionary = {}
var shops: Dictionary = {}
var maps: Dictionary = {}
var scripts: Dictionary = {}
var errors: Array = []


func _ready() -> void:
	reload()


func reload() -> void:
	errors.clear()
	config = _read("game.json")
	items = _read("items.json")
	skills = _read("skills.json")
	enemies = _read("enemies.json")
	shops = _read("shops.json")
	maps = _read_dir("maps")
	scripts = _read_dir("scripts")
	errors.append_array(ContentValidator.validate(self))
	for error in errors:
		push_error("[Content] %s" % error)


func item(id: String) -> Dictionary:
	return items.get(id, {})


func enemy(id: String) -> Dictionary:
	return enemies.get(id, {})


func skill(id: String) -> Dictionary:
	return skills.get(id, {})


## Commandes d'un script nommé (data/scripts/<id>.json) ou [] s'il n'existe pas.
func script_commands(id: String) -> Array:
	return scripts.get(id, {}).get("commands", [])


func script_meta(id: String) -> Dictionary:
	return scripts.get(id, {})


func _read(rel_path: String) -> Dictionary:
	var path := DATA_DIR.path_join(rel_path)
	if not FileAccess.file_exists(path):
		errors.append("%s introuvable" % rel_path)
		return {}
	var json := JSON.new()
	if json.parse(FileAccess.get_file_as_string(path)) != OK:
		errors.append("%s ligne %d : %s" % [rel_path, json.get_error_line(), json.get_error_message()])
		return {}
	if typeof(json.data) != TYPE_DICTIONARY:
		errors.append("%s : un objet JSON est attendu à la racine" % rel_path)
		return {}
	return json.data


func _read_dir(sub: String) -> Dictionary:
	var result := {}
	var files := DirAccess.get_files_at(DATA_DIR.path_join(sub))
	files.sort()
	for file_name in files:
		if file_name.get_extension() == "json":
			result[file_name.get_basename()] = _read(sub.path_join(file_name))
	return result
