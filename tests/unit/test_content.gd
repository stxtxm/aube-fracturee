extends "res://tests/lib/test_case.gd"
## Tout le contenu de data/ doit être valide (références, formes, sprites, sons),
## sans drapeau orphelin, et chaque quartier doit pouvoir se parcourir en entier.

const ContentValidator = preload("res://engine/core/content_validator.gd")
const ScriptSchema = preload("res://engine/script/script_schema.gd")
const MapView = preload("res://engine/world/map_view.gd")
const World = preload("res://engine/world/world.gd")
const NEIGHBOURS := [Vector2i.UP, Vector2i.DOWN, Vector2i.LEFT, Vector2i.RIGHT]


func test_content_has_no_errors() -> void:
	Content.reload()
	if not Content.errors.is_empty():
		for error in Content.errors:
			fail(str(error))
	eq(Content.errors.size(), 0, "contenu valide")


func test_validator_catches_broken_references() -> void:
	var original: Dictionary = Content.maps["quai"].duplicate(true)
	var config: Dictionary = Content.config.duplicate(true)
	Content.maps["quai"]["entities"].append({"id": "orso", "kind": "chest", "cell": [999, 0], "item": "inexistant"})
	Content.maps["quai"]["entities"].append({"id": "trou", "kind": "exit", "cell": [21, 5], "map": "neons", "to": [0, 999], "dir": "up"})
	Content.config["quests"][0]["steps"][0]["target"] = "personne"
	var errors: Array = ContentValidator.validate(Content)
	Content.maps["quai"] = original
	Content.config = config
	var text := "\n".join(errors)
	contains(text, "id dupliqué", "doublon d'id")
	contains(text, "case hors de la carte", "case hors limites")
	contains(text, "inexistant", "objet inconnu")
	contains(text, "arrivée hors de la carte", "passage vers le vide")
	contains(text, "cible inconnue « personne »", "étape de quête sans cible")


func test_script_lint() -> void:
	eq(ScriptSchema.lint_commands([{"cmd": "say", "text": "Bonjour"}], "t").size(), 0, "say valide")
	ok(ScriptSchema.lint_commands([{"cmd": "dire", "text": "x"}], "t").size() > 0, "commande inconnue")
	ok(ScriptSchema.lint_commands([{"cmd": "say"}], "t").size() > 0, "clé obligatoire manquante")
	ok(ScriptSchema.lint_commands([{"cmd": "say", "text": "x", "vitesse": 2}], "t").size() > 0, "clé inconnue")
	var nested := [{"cmd": "if", "cond": "a", "then": [{"cmd": "emote", "actor": "player", "icon": "danse"}]}]
	ok(ScriptSchema.lint_commands(nested, "t").size() > 0, "erreur dans un bloc imbriqué")


## Un drapeau lu mais jamais posé est une porte qui ne s'ouvre pas ; un script, un objet
## ou un ennemi jamais cité est du contenu que personne ne verra.
func test_nothing_is_orphaned() -> void:
	var read := {}
	var cited := {"suivi": true}
	_collect(Content.config, read, cited)
	for source: Dictionary in [Content.maps, Content.scripts, Content.shops, Content.enemies]:
		_collect(source, read, cited)
	for flag: String in read:
		ok(cited.has(flag), "le drapeau « %s » est lu mais jamais posé" % flag)
	for script: String in Content.scripts:
		ok(cited.has(script), "le script « %s » n'est jamais lancé" % script)
	for item: String in Content.items:
		ok(cited.has(item), "l'objet « %s » est introuvable en jeu" % item)
	for enemy: String in Content.enemies:
		ok(cited.has(enemy), "l'ennemi « %s » n'apparaît nulle part" % enemy)


func _collect(value: Variant, read: Dictionary, cited: Dictionary) -> void:
	if typeof(value) == TYPE_ARRAY:
		for item in value:
			_collect(item, read, cited)
	if typeof(value) != TYPE_DICTIONARY:
		return
	for key in value:
		if key in ["if", "cond", "done"]:
			_read_flags(value[key], read)
		elif key == "items" and typeof(value[key]) == TYPE_DICTIONARY:
			cited.merge(value[key])
		elif key in ["flag", "item", "enemy", "script", "interact", "touch"] and typeof(value[key]) == TYPE_STRING:
			cited[value[key]] = true
		_collect(value[key], read, cited)
	if value.get("kind") == "chest":
		cited["chest:%s" % value["id"]] = true
	if value.get("kind") == "trigger" and value.get("once", false):
		cited["trigger:%s" % value["id"]] = true


func _read_flags(cond: Variant, read: Dictionary) -> void:
	match typeof(cond):
		TYPE_STRING:
			read[str(cond).trim_prefix("!")] = true
		TYPE_ARRAY:
			for sub in cond:
				_read_flags(sub, read)
		TYPE_DICTIONARY:
			for key in ["all", "any", "not"]:
				_read_flags(cond.get(key), read)
			if cond.has("flag"):
				read[cond["flag"]] = true


## Depuis l'entrée de chaque quartier, on atteint à pied tout ce qui s'y trouve. Ce qui
## dépend d'une condition (grille, gardien) finit par s'ouvrir : il ne compte pas comme un mur.
func test_every_entity_can_be_reached() -> void:
	for map_id: String in Content.maps:
		var map: Dictionary = Content.maps[map_id]
		var grid: Array = MapView.parse(map["rows"], map["legend"])
		var blocked := {}
		for entity in map["entities"]:
			if not entity.has("if") and bool(entity.get("solid", World.SOLID_BY_DEFAULT.has(str(entity["kind"])))):
				for cell: Vector2i in World.cells_of(entity):
					blocked[cell] = true
		var start: Array = map["spawn"]["cell"]
		var seen := {Vector2i(int(start[0]), int(start[1])): true}
		var queue: Array = seen.keys()
		while not queue.is_empty():
			var at: Vector2i = queue.pop_back()
			for step: Vector2i in NEIGHBOURS:
				var next := at + step
				if seen.has(next) or blocked.has(next) or next.y < 0 or next.y >= grid.size() or next.x < 0 or next.x >= grid[next.y].size():
					continue
				if not MapView.solid(int(grid[next.y][next.x])):
					seen[next] = true
					queue.append(next)
		for entity in map["entities"]:
			var walked_on: bool = entity["kind"] in ["exit", "trigger"]
			if not walked_on and not entity.has("interact") and not entity["kind"] in ["chest", "stele", "sign", "shop"]:
				continue
			var reachable: bool = World.cells_of(entity).any(func(cell: Vector2i) -> bool:
				return seen.has(cell) or not walked_on and NEIGHBOURS.any(func(step: Vector2i) -> bool: return seen.has(cell + step)))
			ok(reachable, "%s : « %s » est hors d'atteinte" % [map_id, entity["id"]])
		for other: String in Content.maps:
			for exit in Content.maps[other]["entities"]:
				if exit["kind"] == "exit" and exit["map"] == map_id:
					ok(seen.has(Vector2i(int(exit["to"][0]), int(exit["to"][1]))), "%s : arrivée de « %s » coupée du reste" % [map_id, exit["id"]])
