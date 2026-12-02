extends "res://tests/lib/test_case.gd"
## Équilibrage : simule des centaines de combats avec un joueur « moyen »
## (timing imparfait) au niveau et à l'équipement attendus à chaque étape.
## Un gardien doit être battable sans être trivial.

const Model = preload("res://engine/battle/battle_model.gd")
const RUNS := 300

## Étapes de l'aventure : ennemi, niveau attendu, équipement, objets.
const STAGES := [
	{"enemy": "gobelin", "level": 1, "gear": [], "items": {"tonic": 3}, "min": 0.97, "max": 1.0},
	{"enemy": "ambrelin", "level": 4, "gear": ["bronze_blade", "leather_coat"], "items": {"tonic": 4}, "min": 0.6, "max": 0.97},
	{"enemy": "croc", "level": 7, "gear": ["warden_blade", "warden_coat", "heart_charm"], "items": {"tonic": 3, "elixir": 1}, "min": 0.6, "max": 0.97},
	{"enemy": "sentinelle", "level": 9, "gear": ["warden_blade", "warden_coat", "sun_charm"], "items": {"tonic": 3, "elixir": 2}, "min": 0.6, "max": 0.97},
	{"enemy": "nocturne", "level": 11, "gear": ["dawn_blade", "tide_cloak", "sun_charm"], "items": {"tonic": 3, "elixir": 2}, "min": 0.55, "max": 0.95},
]


func test_guardians_are_fair() -> void:
	for stage in STAGES:
		var rate := _win_rate(stage, RUNS)
		print("    %s (Nv %d) : %d %% de victoires" % [stage["enemy"], stage["level"], int(rate * 100)])
		between(rate, float(stage["min"]), float(stage["max"]), "victoires contre %s" % stage["enemy"])


func test_underleveled_guardian_is_dangerous() -> void:
	var stage: Dictionary = STAGES[1].duplicate(true)
	stage["level"] = 2
	stage["gear"] = []
	stage["items"] = {"tonic": 1}
	ok(_win_rate(stage, RUNS) < 0.5, "Ambrelin au niveau 2 sans équipement reste risqué")


func test_regular_encounters_are_short() -> void:
	for pair in [["gobelin", 2], ["corbeau", 4], ["loup", 5], ["spectre", 7], ["golem", 8]]:
		var turns := _average_turns({"enemy": pair[0], "level": pair[1], "gear": [], "items": {"tonic": 2}}, 100)
		between(turns, 1.5, 6.5, "durée d'un combat contre %s (tours)" % pair[0])


func _hero(stage: Dictionary) -> Dictionary:
	var cfg: Dictionary = Content.config["hero"]
	var stats := {"name": "Kael", "level": stage["level"], "crit": float(cfg["base"].get("crit", 0.0))}
	for key in ["max_hp", "atk", "def", "max_ap"]:
		stats[key] = float(cfg["base"].get(key, 0)) + float(cfg["growth"].get(key, 0)) * (int(stage["level"]) - 1)
	for id in stage["gear"]:
		var item_stats: Dictionary = Content.item(id).get("stats", {})
		for key in item_stats:
			stats[key] = float(stats.get(key, 0)) + float(item_stats[key])
	for key in ["max_hp", "atk", "def", "max_ap"]:
		stats[key] = int(stats[key])
	stats["hp"] = stats["max_hp"]
	var skills: Array = []
	for id in Content.skills:
		if int(Content.skills[id]["level"]) <= int(stage["level"]):
			skills.append(id)
	stats["skills"] = skills
	return stats


func _win_rate(stage: Dictionary, runs: int) -> float:
	var wins := 0
	for i in runs:
		if _simulate(stage, i)["result"] == "win":
			wins += 1
	return float(wins) / runs


func _average_turns(stage: Dictionary, runs: int) -> float:
	var total := 0
	for i in runs:
		total += int(_simulate(stage, i)["turns"])
	return float(total) / runs


## Un joueur moyen : 30 % parfait / 45 % bien / 25 % raté en attaque,
## 15 % parade / 35 % bloqué / 50 % raté en défense.
func _simulate(stage: Dictionary, seed_value: int) -> Dictionary:
	var model = Model.new(Content.enemy(stage["enemy"]), _hero(stage), Content.config["battle"], Content.skills, Content.items, seed_value)
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_value * 7919 + 13
	var bag: Dictionary = stage["items"].duplicate()
	for turn in 60:
		var start: Dictionary = model.hero_turn_start()
		if model.is_over() != "":
			break
		if not start["stunned"]:
			_hero_act(model, bag, rng)
		if model.is_over() != "":
			break
		var plan: Dictionary = model.foe_plan()
		if plan["type"] == "move":
			var move: Dictionary = plan["move"]
			if move.has("power"):
				for hit in int(move.get("hits", 1)):
					model.foe_hit(move, _roll(rng, 0.15, 0.35))
					if model.is_over() != "":
						break
			else:
				model.foe_buff(move)
		if model.is_over() != "":
			break
	return {"result": model.is_over(), "turns": model.turn}


func _hero_act(model, bag: Dictionary, rng: RandomNumberGenerator) -> void:
	var hero: Dictionary = model.hero
	var ratio := float(hero["hp"]) / float(hero["max_hp"])
	if ratio < 0.35:
		for id in ["elixir", "tonic"]:
			if int(bag.get(id, 0)) > 0:
				bag[id] -= 1
				model.item(id)
				return
		if model.can_use_skill("second_wind"):
			model.skill("second_wind")
			return
	if not model.foe["charging"].is_empty():
		model.guard()
		return
	for id in ["sunburst", "dawn_strike"]:
		if model.can_use_skill(id):
			model.skill(id, _roll(rng, 0.3, 0.45))
			return
	model.attack(_roll(rng, 0.3, 0.45))


static func _roll(rng: RandomNumberGenerator, perfect: float, good: float) -> String:
	var roll := rng.randf()
	if roll < perfect:
		return "perfect"
	if roll < perfect + good:
		return "good"
	return "miss"
