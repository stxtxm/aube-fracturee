extends "res://tests/lib/test_case.gd"
## Équilibrage : simule des centaines de combats avec un joueur « moyen »
## (timing imparfait) au niveau et à l'équipement attendus à chaque étape.
## Un gardien doit être battable sans être trivial.

const Model = preload("res://engine/battle/battle_model.gd")
const Duel = preload("res://tests/lib/duel.gd")
const RUNS := 300

## Étapes de l'aventure : ennemi, niveau conseillé dans le journal, et ce que possède alors
## un joueur qui suit la flèche sans rien fouiller (mesuré par test_game_flow).
const STAGES := [
	{"enemy": "drone", "level": 1, "gear": ["decoupeur"], "items": {"injecteur": 2}, "min": 0.97, "max": 1.0},
	{"enemy": "collecteur", "level": 3, "gear": ["decoupeur"], "items": {"injecteur": 3}, "min": 0.6, "max": 0.97},
	{"enemy": "controleur", "level": 6, "gear": ["pistolet", "veste"], "items": {"injecteur": 3}, "min": 0.6, "max": 0.97},
	{"enemy": "anesthesiste", "level": 8, "gear": ["carabine", "veste", "pace"], "items": {"injecteur": 3, "injecteur_plus": 1}, "min": 0.6, "max": 0.97},
	{"enemy": "choeur", "level": 10, "gear": ["carabine", "manteau", "pace"], "items": {"injecteur_plus": 3}, "min": 0.6, "max": 0.97},
	{"enemy": "zenith", "level": 12, "gear": ["lance", "manteau", "montre"], "items": {"nano": 3}, "min": 0.6, "max": 0.97},
	{"enemy": "nocturne", "level": 13, "gear": ["lance", "exo", "montre"], "items": {"injecteur_plus": 2, "nano": 3}, "min": 0.55, "max": 0.95},
]


func test_guardians_are_fair() -> void:
	for stage in STAGES:
		var rate := _win_rate(stage, RUNS)
		print("    %s (Nv %d) : %d %% de victoires, %.1f tours" % [stage["enemy"], stage["level"], int(rate * 100), _average_turns(stage, 60)])
		between(rate, float(stage["min"]), float(stage["max"]), "victoires contre %s" % stage["enemy"])


func test_underleveled_guardian_is_dangerous() -> void:
	ok(_win_rate({"enemy": "collecteur", "level": 1, "gear": ["decoupeur"], "items": {"injecteur": 1}}, RUNS) < 0.5, "le Collecteur au niveau 1 reste risqué")
	ok(_win_rate({"enemy": "zenith", "level": 9, "gear": ["carabine", "gilet", "pace"], "items": {"nano": 2}}, RUNS) < 0.5, "ZÉNITH au niveau 9 reste risqué")


## Chaque ennemi courant, au niveau où on le croise et avec l'arme du moment.
func test_regular_encounters_are_short() -> void:
	for stage in [
		["rat", 1, "decoupeur"], ["pub", 4, "decoupeur"], ["huissier", 5, "pistolet"], ["usager", 6, "pistolet"], ["cables", 6, "pistolet"],
		["brancard", 8, "carabine"], ["perfuseur", 8, "carabine"], ["choriste", 9, "carabine"], ["parefeu", 10, "carabine"],
		["molosse", 12, "lance"], ["seraphin", 12, "lance"],
	]:
		var fight := {"enemy": stage[0], "level": stage[1], "gear": [stage[2]], "items": {"injecteur": 2}}
		between(_average_turns(fight, 100), 1.5, 6.5, "durée d'un combat contre %s (tours)" % stage[0])
		ok(_win_rate(fight, 100) > 0.9, "%s se bat sans protection au niveau %d" % [stage[0], stage[1]])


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
		if _simulate(stage, i).is_over() == "win":
			wins += 1
	return float(wins) / runs


func _average_turns(stage: Dictionary, runs: int) -> float:
	var total := 0
	for i in runs:
		total += int(_simulate(stage, i).turn)
	return float(total) / runs


func _simulate(stage: Dictionary, seed_value: int):
	var model = Model.new(Content.enemy(stage["enemy"]), _hero(stage), Content.config["battle"], Content.skills, Content.items, seed_value)
	Duel.play(model, stage["items"].duplicate(), seed_value)
	return model
