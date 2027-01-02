extends RefCounted
## Vérifie la cohérence de tout le contenu chargé par l'autoload Content :
## formes, références croisées (objets, ennemis, scripts, sprites, sons) et cartes.
## Chaque erreur est une phrase lisible avec son emplacement (fichier/chemin).

const Conditions = preload("res://engine/core/conditions.gd")
const ScriptSchema = preload("res://engine/script/script_schema.gd")
const EntitySchema = preload("res://engine/world/entity_schema.gd")
const MapView = preload("res://engine/world/map_view.gd")
const Icons = preload("res://engine/ui/icons.gd")

const ITEM_KINDS := ["consumable", "weapon", "armor", "charm", "key"]
const MOVE_EFFECTS := ["guard", "harden", "poison", "stun", "drain", "heal"]
const SKILL_EFFECTS := ["stun", "poison"]
## Nature d'un ennemi : certaines techniques sont plus fortes contre l'une d'elles.
const ENEMY_TYPES := ["machine", "ombre"]
const BATTLE_BG := "res://assets/battle/%s.webp"
const PORTRAIT := "res://assets/portraits/%s.webp"
const PICTURE := "res://assets/pictures/%s.webp"


static func validate(content: Object) -> Array:
	var errors: Array = []
	_check_config(content, errors)
	_check_items(content, errors)
	_check_skills(content, errors)
	_check_enemies(content, errors)
	_check_shops(content, errors)
	for map_id in content.maps:
		_check_map(content, map_id, content.maps[map_id], errors)
	for script_id in content.scripts:
		_check_script(content, "scripts/%s.json" % script_id, content.scripts[script_id], errors)
	return errors


static func _check_config(content: Object, errors: Array) -> void:
	var cfg: Dictionary = content.config
	var hero: Dictionary = cfg.get("hero", {})
	for key in ["max_hp", "atk", "def", "max_ap"]:
		if float(hero.get("base", {}).get(key, 0)) <= 0:
			errors.append("game.json : hero.base.%s doit être > 0" % key)
	for key in ["sprite", "battle_sprite"]:
		if not ResourceLoader.exists(str(hero.get(key, ""))):
			errors.append("game.json : hero.%s introuvable (%s)" % [key, hero.get(key)])
	var start: Dictionary = cfg.get("start", {})
	for key in ["map", "rescue"]:
		if not content.maps.has(str(start.get(key, ""))):
			errors.append("game.json : start.%s « %s » n'existe pas dans data/maps" % [key, start.get(key)])
	if start.has("script") and not content.scripts.has(str(start["script"])):
		errors.append("game.json : start.script « %s » n'existe pas dans data/scripts" % start["script"])
	for id in start.get("items", {}):
		if not content.items.has(id):
			errors.append("game.json : start.items référence l'objet inconnu « %s »" % id)
	var guide: Dictionary = cfg.get("guide", {})
	if not guide.is_empty():
		_check_color(guide.get("color", ""), "game.json : guide", errors)
		for e in Conditions.lint(guide.get("if")):
			errors.append("game.json : guide : %s" % e)
	for state in cfg.get("dawn", []):
		for key in ["tint", "sun"]:
			if state.has(key):
				_check_color(state[key], "game.json : dawn", errors)
		for e in Conditions.lint(state.get("if")):
			errors.append("game.json : dawn : %s" % e)
	for id in cfg.get("speakers", {}):
		var speaker: Dictionary = cfg["speakers"][id]
		if speaker.has("portrait") and not ResourceLoader.exists(PORTRAIT % speaker["portrait"]):
			errors.append("game.json : speakers « %s » : portrait introuvable (%s)" % [id, speaker["portrait"]])
	_check_quests(content, cfg.get("quests", []), errors)


static func _check_quests(content: Object, quests: Array, errors: Array) -> void:
	var known := {}
	for map_id in content.maps:
		for entity in content.maps[map_id].get("entities", []):
			known[str(entity.get("id"))] = true
	var ids := {}
	for quest in quests:
		var where := "game.json : quête « %s »" % quest.get("id", "?")
		if ids.has(quest.get("id")) or str(quest.get("name", "")).is_empty() or quest.get("steps", []).is_empty():
			errors.append("%s : id unique, name et steps requis" % where)
		ids[quest.get("id")] = true
		for e in Conditions.lint(quest.get("if")):
			errors.append("%s : if : %s" % [where, e])
		for step in quest.get("steps", []):
			var here := "%s, étape « %s »" % [where, step.get("id", "?")]
			if str(step.get("text", "")).is_empty():
				errors.append("%s : texte manquant" % here)
			for e in Conditions.lint(step.get("done")):
				errors.append("%s : done : %s" % [here, e])
			var target: Variant = step.get("target", [])
			for id in target if typeof(target) == TYPE_ARRAY else [target]:
				if not known.has(str(id)):
					errors.append("%s : cible inconnue « %s »" % [here, id])


static func _check_color(value: Variant, where: String, errors: Array) -> void:
	if not Color.html_is_valid(str(value)):
		errors.append("%s : couleur invalide « %s »" % [where, value])


static func _check_items(content: Object, errors: Array) -> void:
	for id in content.items:
		var item: Dictionary = content.items[id]
		var where := "items.json « %s »" % id
		if str(item.get("name", "")).is_empty():
			errors.append("%s : nom manquant" % where)
		if not ITEM_KINDS.has(str(item.get("kind", ""))):
			errors.append("%s : kind doit être parmi %s" % [where, ITEM_KINDS])
		if Icons.texture(str(item.get("icon", ""))) == null:
			errors.append("%s : icône inconnue « %s »" % [where, item.get("icon")])
		if float(item.get("price", 0)) < 0:
			errors.append("%s : prix négatif" % where)
		if item.get("kind") == "weapon":
			_check_color(item.get("color"), where, errors)


static func _check_skills(content: Object, errors: Array) -> void:
	for id in content.skills:
		var skill: Dictionary = content.skills[id]
		var where := "skills.json « %s »" % id
		if int(skill.get("ap", 0)) <= 0 or int(skill.get("level", 0)) < 1:
			errors.append("%s : ap > 0 et level ≥ 1 requis" % where)
		if not skill.has("power") and not skill.has("heal_pct"):
			errors.append("%s : power ou heal_pct requis" % where)
		if skill.has("effect") and not SKILL_EFFECTS.has(str(skill["effect"])):
			errors.append("%s : effet inconnu « %s »" % [where, skill["effect"]])
		if skill.has("strong") and not ENEMY_TYPES.has(skill["strong"]):
			errors.append("%s : strong doit être parmi %s" % [where, ENEMY_TYPES])


static func _check_enemies(content: Object, errors: Array) -> void:
	for id in content.enemies:
		var enemy: Dictionary = content.enemies[id]
		var where := "enemies.json « %s »" % id
		if not ResourceLoader.exists(str(enemy.get("sprite", ""))):
			errors.append("%s : sprite introuvable (%s)" % [where, enemy.get("sprite")])
		if not ENEMY_TYPES.has(enemy.get("type")):
			errors.append("%s : type doit être parmi %s" % [where, ENEMY_TYPES])
		for key in ["hp", "atk", "level"]:
			if float(enemy.get(key, 0)) <= 0:
				errors.append("%s : %s doit être > 0" % [where, key])
		_check_moves(enemy.get("moves", []), where, errors)
		for phase in enemy.get("phases", []):
			if not (float(phase.get("hp_below", 0)) > 0.0 and float(phase.get("hp_below", 0)) < 1.0):
				errors.append("%s : phase.hp_below doit être entre 0 et 1" % where)
			_check_moves(phase.get("moves", []), where + " (phase)", errors)
		for drop in enemy.get("drops", []):
			if not content.items.has(str(drop.get("item", ""))):
				errors.append("%s : butin inconnu « %s »" % [where, drop.get("item")])


static func _check_moves(moves: Variant, where: String, errors: Array) -> void:
	if typeof(moves) != TYPE_ARRAY or moves.is_empty():
		errors.append("%s : au moins une attaque (moves) requise" % where)
		return
	for move in moves:
		if str(move.get("name", "")).is_empty() or float(move.get("weight", 0)) <= 0:
			errors.append("%s : chaque attaque a besoin d'un nom et d'un poids > 0" % where)
		if move.has("effect") and not MOVE_EFFECTS.has(str(move["effect"])):
			errors.append("%s : effet inconnu « %s »" % [where, move["effect"]])
		if not move.has("power") and not move.has("effect"):
			errors.append("%s : « %s » n'a ni power ni effect" % [where, move.get("name")])


static func _check_shops(content: Object, errors: Array) -> void:
	for id in content.shops:
		var shop: Dictionary = content.shops[id]
		for entry in shop.get("items", []):
			var item_id := str(entry.get("item", ""))
			if not content.items.has(item_id):
				errors.append("shops.json « %s » : objet inconnu « %s »" % [id, item_id])
			elif int(content.items[item_id].get("price", 0)) <= 0:
				errors.append("shops.json « %s » : « %s » n'a pas de prix" % [id, item_id])
			for e in Conditions.lint(entry.get("if")):
				errors.append("shops.json « %s » : %s" % [id, e])


static func _check_map(content: Object, map_id: String, data: Dictionary, errors: Array) -> void:
	var where := "maps/%s.json" % map_id
	var rows: Array = data.get("rows", [])
	var legend: Dictionary = data.get("legend", {})
	if rows.is_empty():
		errors.append("%s : « rows » vide" % where)
		return
	var width := str(rows[0]).length()
	for y in rows.size():
		var row := str(rows[y])
		if row.length() != width:
			errors.append("%s : ligne %d longue de %d au lieu de %d" % [where, y, row.length(), width])
		for ch in row:
			if not legend.has(ch):
				errors.append("%s : caractère « %s » (ligne %d) absent de la légende" % [where, ch, y])
				break
	for ch in legend:
		if not MapView.TILE_NAMES.has(str(legend[ch])):
			errors.append("%s : tuile inconnue « %s » dans la légende" % [where, legend[ch]])
	var bounds := Rect2i(0, 0, width, rows.size())
	var spawn: Array = data.get("spawn", {}).get("cell", [-1, -1])
	if not bounds.has_point(Vector2i(int(spawn[0]), int(spawn[1]))):
		errors.append("%s : spawn hors de la carte" % where)
	for zone in data.get("zones", []):
		var rect: Array = zone.get("rect", [])
		if rect.size() != 4:
			errors.append("%s : zone « %s » : rect [x, y, l, h] attendu" % [where, zone.get("id")])
		for e in Conditions.lint(zone.get("if")):
			errors.append("%s : zone « %s » : %s" % [where, zone.get("id"), e])
		var table: Dictionary = zone.get("encounters", {})
		for entry in table.get("table", []):
			if not content.enemies.has(str(entry.get("enemy", ""))):
				errors.append("%s : zone « %s » : ennemi inconnu « %s »" % [where, zone.get("id"), entry.get("enemy")])
			for e in Conditions.lint(entry.get("if")):
				errors.append("%s : zone « %s » : %s" % [where, zone.get("id"), e])
	if data.has("music"):
		_check_audio("music", str(data["music"]), where, errors)
	var images: Array = MapView.images(map_id, width, rows.size()).values() + [MapView.OBSTACLES % map_id]
	if data.get("zones", []).any(func(zone: Dictionary) -> bool: return zone.has("encounters")):
		images.append(BATTLE_BG % map_id)
	for path in images:
		if not ResourceLoader.exists(path):
			errors.append("%s : image introuvable (%s)" % [where, path])
	for color in [data.get("motes", "#ffffff"), data.get("tint", "#ffffff")]:
		_check_color(color, where, errors)
	var ids := {}
	var entities: Array = data.get("entities", [])
	for i in entities.size():
		var entity: Dictionary = entities[i]
		var here := "%s entities[%d] (%s)" % [where, i, entity.get("id", "?")]
		errors.append_array(EntitySchema.lint(entity, here))
		var id := str(entity.get("id", ""))
		if ids.has(id):
			errors.append("%s : id dupliqué" % here)
		ids[id] = true
		var cell: Array = entity.get("cell", [-1, -1])
		if not bounds.has_point(Vector2i(int(cell[0]), int(cell[1]))):
			errors.append("%s : case hors de la carte" % here)
		for e in Conditions.lint(entity.get("if")):
			errors.append("%s : if : %s" % [here, e])
		for key in ["sprite", "keeper"]:
			if entity.has(key) and not ResourceLoader.exists(str(entity[key])):
				errors.append("%s : %s introuvable (%s)" % [here, key, entity[key]])
		var kind := str(entity.get("kind", ""))
		if EntitySchema.DEFAULT_SPRITES.has(kind) and not entity.has("sprite") and not ResourceLoader.exists(EntitySchema.DEFAULT_SPRITES[kind]):
			errors.append("%s : sprite par défaut introuvable (%s)" % [here, EntitySchema.DEFAULT_SPRITES[kind]])
		if kind == "exit":
			_check_arrival(content, entity, here, errors)
			if not EntitySchema.EXIT_SPRITES.has(entity.get("dir")):
				errors.append("%s : dir doit être parmi %s" % [here, EntitySchema.EXIT_SPRITES.keys()])
		if kind == "shop" and not content.shops.has(str(entity.get("shop", ""))):
			errors.append("%s : boutique inconnue « %s »" % [here, entity.get("shop")])
		if kind == "chest" and entity.has("item") and not content.items.has(str(entity["item"])):
			errors.append("%s : objet inconnu « %s »" % [here, entity["item"]])
		for key in ["interact", "touch"]:
			if not entity.has(key):
				continue
			var script: Variant = entity[key]
			if typeof(script) == TYPE_STRING:
				if not content.scripts.has(script):
					errors.append("%s : script « %s » introuvable dans data/scripts" % [here, script])
			else:
				_check_commands(content, script, "%s.%s" % [here, key], errors)


## Arrivée sur une carte (passage ou commande travel) : case libre d'une carte existante.
static func _check_arrival(content: Object, data: Dictionary, where: String, errors: Array) -> void:
	var map: Dictionary = content.maps.get(str(data.get("map", "")), {})
	var to: Array = data.get("to", [])
	if map.is_empty() or to.size() != 2:
		errors.append("%s : map et to [x, y] d'une carte existante requis" % where)
		return
	var rows: Array = map.get("rows", [])
	var x := int(to[0])
	var y := int(to[1])
	if y < 0 or y >= rows.size() or x < 0 or x >= str(rows[y]).length():
		errors.append("%s : arrivée hors de la carte « %s »" % [where, data["map"]])
	elif MapView.solid(MapView.TILE_NAMES.find(str(map.get("legend", {}).get(str(rows[y])[x])))):
		errors.append("%s : arrivée dans un obstacle de « %s »" % [where, data["map"]])


static func _check_script(content: Object, where: String, data: Variant, errors: Array) -> void:
	if typeof(data) != TYPE_DICTIONARY or not data.has("commands"):
		errors.append("%s : objet {\"commands\": [...]} attendu" % where)
		return
	_check_commands(content, data["commands"], where, errors)


static func _check_commands(content: Object, list: Variant, where: String, errors: Array) -> void:
	errors.append_array(ScriptSchema.lint_commands(list, where))
	ScriptSchema.walk(list, func(cmd: Dictionary) -> void:
		var name := str(cmd.get("cmd", ""))
		var label := "%s (%s)" % [where, name]
		for e in Conditions.lint(cmd.get("if")):
			errors.append("%s : if : %s" % [label, e])
		match name:
			"if":
				for e in Conditions.lint(cmd.get("cond")):
					errors.append("%s : cond : %s" % [label, e])
			"call":
				if not content.scripts.has(str(cmd.get("script", ""))):
					errors.append("%s : script « %s » introuvable" % [label, cmd.get("script")])
			"give_item", "take_item":
				if not content.items.has(str(cmd.get("item", ""))):
					errors.append("%s : objet inconnu « %s »" % [label, cmd.get("item")])
			"shop":
				if not content.shops.has(str(cmd.get("id", ""))):
					errors.append("%s : boutique inconnue « %s »" % [label, cmd.get("id")])
			"battle":
				if not content.enemies.has(str(cmd.get("enemy", ""))):
					errors.append("%s : ennemi inconnu « %s »" % [label, cmd.get("enemy")])
				if cmd.has("bg") and not ResourceLoader.exists(BATTLE_BG % cmd["bg"]):
					errors.append("%s : décor inconnu « %s »" % [label, cmd["bg"]])
				if cmd.has("music"):
					_check_audio("music", str(cmd["music"]), label, errors)
			"travel":
				_check_arrival(content, cmd, label, errors)
			"picture":
				if cmd.get("id") != null and not ResourceLoader.exists(PICTURE % cmd["id"]):
					errors.append("%s : image introuvable (%s)" % [label, PICTURE % cmd["id"]])
			"say":
				# Un nom libre commence par une majuscule ; en minuscules, c'est un id de speakers.
				var who := str(cmd.get("who", ""))
				if not who.is_empty() and who == who.to_lower() and not content.config.get("speakers", {}).has(who):
					errors.append("%s : interlocuteur inconnu « %s »" % [label, who])
			"music":
				if cmd.get("id") != null and not str(cmd.get("id", "")).is_empty():
					_check_audio("music", str(cmd["id"]), label, errors)
			"sfx":
				_check_audio("sfx", str(cmd.get("id", "")), label, errors)
			"ambience":
				if cmd.get("id") != null and not str(cmd.get("id", "")).is_empty():
					_check_audio("sfx", str(cmd["id"]), label, errors)
			"choice":
				for option in cmd.get("options", []):
					if typeof(option) == TYPE_DICTIONARY:
						for e in Conditions.lint(option.get("if")):
							errors.append("%s : option.if : %s" % [label, e])
	)


static func _check_audio(kind: String, id: String, where: String, errors: Array) -> void:
	var path := "res://assets/audio/%s/%s.%s" % [kind, id, "ogg" if kind == "music" else "wav"]
	if not ResourceLoader.exists(path):
		errors.append("%s : son introuvable (%s)" % [where, path])
