extends Node
## Autoload « Game » : état de la partie (ce qui est sauvegardé) et règles de
## progression du héros (stats, expérience, inventaire, équipement, drapeaux).
## Toute modification passe par les méthodes ci-dessous, qui émettent `changed`
## pour que l'interface se mette à jour d'elle-même.

signal changed(what: String)
signal flag_changed(flag: String, value: Variant)
signal notified(text: String, icon: String)

const SaveStore = preload("res://engine/core/save_store.gd")
const Conditions = preload("res://engine/core/conditions.gd")
const DEFAULT_SAVE_PATH := "user://aube_fracturee_save.json"
const SLOTS := ["weapon", "armor", "charm"]
const DIRS := {"up": Vector2i.UP, "down": Vector2i.DOWN, "left": Vector2i.LEFT, "right": Vector2i.RIGHT}

var save_path := DEFAULT_SAVE_PATH
var level := 1
var xp := 0
var hp := 1
var gold := 0
var items: Dictionary = {}
var equipment: Dictionary = {}
var flags: Dictionary = {}
var map_id := ""
var cell := Vector2i.ZERO
var facing := Vector2i.DOWN
var playtime := 0.0
## Pas faits depuis le dernier combat (non sauvegardé) : évite les rencontres en rafale.
var steps_since_battle := 0


# --- Héros ---------------------------------------------------------------

func hero() -> Dictionary:
	return Content.config.get("hero", {})


func hero_name() -> String:
	return str(hero().get("name", "Kael"))


## Valeur d'une stat au niveau courant, équipement compris (max_hp, atk, def, max_ap, crit).
func stat(stat_name: String) -> float:
	var cfg := hero()
	var value := float(cfg.get("base", {}).get(stat_name, 0)) + float(cfg.get("growth", {}).get(stat_name, 0)) * (level - 1)
	return value + equipment_bonus(stat_name)


func equipment_bonus(stat_name: String) -> float:
	var bonus := 0.0
	for slot in equipment:
		bonus += float(Content.item(str(equipment[slot])).get("stats", {}).get(stat_name, 0))
	return bonus


func max_hp() -> int:
	return int(stat("max_hp"))


func atk() -> int:
	return int(stat("atk"))


func defense() -> int:
	return int(stat("def"))


func max_ap() -> int:
	return int(stat("max_ap"))


func crit_chance() -> float:
	return stat("crit")


func max_level() -> int:
	return int(hero().get("max_level", 30))


func xp_needed(for_level: int = -1) -> int:
	var lv := level if for_level < 0 else for_level
	return int(hero().get("xp_base", 24)) + maxi(lv - 1, 0) * int(hero().get("xp_growth", 18))


## Ajoute de l'expérience ; renvoie le détail des niveaux gagnés pour l'écran de résultats.
func gain_xp(amount: int) -> Dictionary:
	var before := {"level": level, "max_hp": max_hp(), "atk": atk(), "def": defense()}
	var skills_before := known_skills()
	xp += maxi(amount, 0)
	while level < max_level() and xp >= xp_needed():
		xp -= xp_needed()
		level += 1
	if level >= max_level():
		xp = 0
	var gained := level - int(before["level"])
	if gained > 0:
		# Les PV max gagnés sont aussi rendus : monter de niveau soulage toujours.
		hp = mini(max_hp(), hp + max_hp() - int(before["max_hp"]))
		changed.emit("level")
	changed.emit("xp")
	var learned: Array = []
	for id in known_skills():
		if not skills_before.has(id):
			learned.append(id)
	return {
		"levels": gained,
		"before": before,
		"after": {"level": level, "max_hp": max_hp(), "atk": atk(), "def": defense()},
		"learned": learned,
	}


## Techniques connues au niveau courant, triées par niveau d'apprentissage.
func known_skills() -> Array:
	var ids: Array = []
	for id in Content.skills:
		if int(Content.skills[id].get("level", 1)) <= level:
			ids.append(id)
	ids.sort_custom(func(a, b): return int(Content.skills[a].get("level", 1)) < int(Content.skills[b].get("level", 1)))
	return ids


func set_hp(value: int) -> void:
	var clamped := clampi(value, 0, max_hp())
	if clamped != hp:
		hp = clamped
		changed.emit("hp")


func heal_full() -> void:
	set_hp(max_hp())


# --- Crédits et objets -----------------------------------------------------

func add_gold(amount: int) -> void:
	gold = maxi(0, gold + amount)
	changed.emit("gold")


func spend_gold(amount: int) -> bool:
	if amount < 0 or gold < amount:
		return false
	add_gold(-amount)
	return true


func item_count(id: String) -> int:
	return int(items.get(id, 0))


func add_item(id: String, count: int = 1) -> void:
	if Content.item(id).is_empty():
		push_warning("Objet inconnu « %s » ignoré." % id)
		return
	var total := item_count(id) + count
	if total > 0:
		items[id] = total
	else:
		items.erase(id)
	changed.emit("items")


## Ajoute un objet et l'équipe d'office s'il améliore l'équipement. Vrai s'il est équipé.
func acquire(id: String, count: int = 1) -> bool:
	var upgrade := is_upgrade(id)
	add_item(id, count)
	return upgrade and equip(id)


func remove_item(id: String, count: int = 1) -> bool:
	if item_count(id) < count:
		return false
	add_item(id, -count)
	for slot in equipment.keys():
		if equipment[slot] == id and item_count(id) <= 0:
			unequip(slot)
	return true


## Utilise un consommable hors combat. Renvoie {"ok": bool, "text": String}.
func use_item(id: String) -> Dictionary:
	var item := Content.item(id)
	if item.get("kind") != "consumable" or item_count(id) <= 0:
		return {"ok": false, "text": "Impossible d'utiliser cet objet."}
	if bool(item.get("battle_only", false)):
		return {"ok": false, "text": "Utilisable seulement en combat."}
	if item.has("heal"):
		if hp >= max_hp():
			return {"ok": false, "text": "Les PV sont déjà au maximum."}
		var before := hp
		set_hp(hp + int(item["heal"]))
		remove_item(id)
		return {"ok": true, "text": "%s : +%d PV" % [item["name"], hp - before], "healed": hp - before}
	if item.has("cure"):
		return {"ok": false, "text": "Aucune altération à soigner hors combat."}
	return {"ok": false, "text": "Rien ne se passe."}


func equip(id: String) -> bool:
	var item := Content.item(id)
	var slot := str(item.get("kind", ""))
	if not SLOTS.has(slot) or item_count(id) <= 0:
		return false
	equipment[slot] = id
	hp = mini(hp, max_hp())
	changed.emit("equipment")
	return true


func unequip(slot: String) -> void:
	if equipment.erase(slot):
		hp = mini(hp, max_hp())
		changed.emit("equipment")


func equipped(slot: String) -> String:
	return str(equipment.get(slot, ""))


## Vrai si l'objet améliore l'emplacement correspondant (palier supérieur).
func is_upgrade(id: String) -> bool:
	var item := Content.item(id)
	var slot := str(item.get("kind", ""))
	if not SLOTS.has(slot):
		return false
	var current := Content.item(equipped(slot))
	return int(item.get("tier", 0)) > int(current.get("tier", 0))


# --- Drapeaux, conditions, textes ---------------------------------------

func flag(flag_name: String, default: Variant = false) -> Variant:
	return flags.get(flag_name, default)


func set_flag(flag_name: String, value: Variant = true) -> void:
	var falsy: bool = value == null or (typeof(value) == TYPE_BOOL and not value)
	if falsy:
		if not flags.has(flag_name):
			return
		flags.erase(flag_name)
	else:
		if typeof(flags.get(flag_name)) == typeof(value) and flags.get(flag_name) == value:
			return
		flags[flag_name] = value
	flag_changed.emit(flag_name, value)
	changed.emit("flags")


func check(cond: Variant) -> bool:
	return Conditions.check(cond, self)


## Étape en cours d'une quête : celle qui suit la dernière accomplie ({} si tout est fait).
## Une étape facultative sautée ne retient donc jamais le joueur.
func quest_step(quest: Dictionary) -> Dictionary:
	var current := {}
	var steps: Array = quest.get("steps", []).duplicate()
	steps.reverse()
	for step in steps:
		if check(step.get("done", false)):
			break
		current = step
	return current


## Quêtes découvertes, en cours ou terminées, dans l'ordre de game.json (la principale d'abord).
func quests(finished: bool = false) -> Array:
	return Content.config.get("quests", []).filter(func(quest: Dictionary) -> bool:
		return check(quest.get("if")) and quest_step(quest).is_empty() == finished)


## Quête que suit le guidage : celle choisie dans le journal (drapeau « suivi »),
## sinon la principale.
func tracked_quest() -> Dictionary:
	var active := quests()
	for quest in active:
		if str(quest["id"]) == str(flag("suivi", "")):
			return quest
	return active[0] if not active.is_empty() else {}


## Remplace {hero}, {gold}, {level}, {item:id} et {flag:nom} dans un texte.
func format_text(text: String) -> String:
	var out := text.replace("{hero}", hero_name()).replace("{gold}", str(gold)).replace("{level}", str(level))
	var regex := RegEx.create_from_string("\\{(item|flag):([A-Za-z0-9_:]+)\\}")
	for m in regex.search_all(out):
		var value := str(item_count(m.get_string(2))) if m.get_string(1) == "item" else str(flag(m.get_string(2), 0))
		out = out.replace(m.get_string(0), value)
	return out


func notify(text: String, icon: String = "") -> void:
	notified.emit(text, icon)


# --- Partie et sauvegarde ------------------------------------------------

func new_game() -> void:
	var start: Dictionary = Content.config.get("start", {})
	level = 1
	xp = 0
	gold = int(start.get("gold", 0))
	items = {}
	for id in start.get("items", {}):
		items[id] = int(start["items"][id])
	equipment = start.get("equipment", {}).duplicate()
	flags = start.get("flags", {}).duplicate(true)
	map_id = str(start.get("map", ""))
	cell = _to_cell(start.get("cell", [0, 0]))
	facing = DIRS.get(str(start.get("facing", "down")), Vector2i.DOWN)
	playtime = 0.0
	steps_since_battle = 0
	hp = max_hp()
	changed.emit("all")


func to_save() -> Dictionary:
	return {
		"format_version": SaveStore.FORMAT_VERSION,
		"level": level,
		"xp": xp,
		"hp": maxi(hp, 1),
		"gold": gold,
		"items": items.duplicate(),
		"equipment": equipment.duplicate(),
		"flags": flags.duplicate(true),
		"map": map_id,
		"cell": [cell.x, cell.y],
		"facing": dir_name(facing),
		"playtime": int(playtime),
	}


## Applique une sauvegarde déjà validée par SaveStore, en écartant ce que le
## contenu actuel ne connaît plus (objets retirés, carte renommée…).
func apply_save(data: Dictionary) -> bool:
	if not SaveStore.is_valid(data):
		return false
	level = clampi(int(data["level"]), 1, max_level())
	xp = clampi(int(data["xp"]), 0, maxi(xp_needed() - 1, 0))
	gold = int(data["gold"])
	items = {}
	for id in data["items"]:
		if Content.items.has(id) and int(data["items"][id]) > 0:
			items[id] = int(data["items"][id])
	equipment = {}
	for slot in data["equipment"]:
		var id := str(data["equipment"][slot])
		if SLOTS.has(slot) and Content.item(id).get("kind") == slot and items.has(id):
			equipment[slot] = id
	flags = data["flags"].duplicate(true)
	for id in flags:
		if typeof(flags[id]) == TYPE_FLOAT:
			flags[id] = int(flags[id])  # le JSON rend les compteurs en nombres à virgule
	map_id = str(data["map"])
	cell = _to_cell(data["cell"])
	if not Content.maps.has(map_id):
		map_id = str(Content.config.get("start", {}).get("rescue", ""))
		cell = Vector2i(-1, -1)  # World la remplace par l'entrée de la carte
	facing = DIRS.get(str(data["facing"]), Vector2i.DOWN)
	playtime = float(data.get("playtime", 0))
	hp = clampi(int(data["hp"]), 1, max_hp())
	steps_since_battle = 0
	changed.emit("all")
	return true


func save_game() -> bool:
	return SaveStore.write_data(save_path, to_save())


func load_game() -> bool:
	var data := SaveStore.read_data(save_path)
	return not data.is_empty() and apply_save(data)


func has_save() -> bool:
	return not SaveStore.read_data(save_path).is_empty()


func save_summary() -> Dictionary:
	var data := SaveStore.read_data(save_path)
	if data.is_empty():
		return {}
	return {"level": int(data["level"]), "playtime": int(data.get("playtime", 0)), "place": str(Content.maps.get(str(data["map"]), {}).get("name", ""))}


static func dir_name(dir: Vector2i) -> String:
	for key in DIRS:
		if DIRS[key] == dir:
			return key
	return "down"


static func _to_cell(value: Variant) -> Vector2i:
	if typeof(value) == TYPE_ARRAY and value.size() == 2:
		return Vector2i(int(value[0]), int(value[1]))
	return Vector2i.ZERO
