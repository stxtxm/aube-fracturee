extends "res://tests/lib/test_case.gd"
## Règles de combat (engine/battle/battle_model.gd), sans rendu.

const Model = preload("res://engine/battle/battle_model.gd")


func _model(enemy: String, seed_value: int = 7):
	return Model.from_game(enemy, seed_value)


func test_judge_timing_windows() -> void:
	var windows := {"perfect": 0.09, "good": 0.2}
	eq(Model.judge(0.05, windows), "perfect", "dans la fenêtre parfaite")
	eq(Model.judge(-0.15, windows), "good", "un peu tôt")
	eq(Model.judge(0.3, windows), "miss", "trop tard")
	eq(Model.judge(0.15, windows, true), "perfect", "l'aide double les fenêtres")


func test_timing_scales_damage() -> void:
	var perfect := 0
	var miss := 0
	for i in 40:
		var a = _model("golem", i)
		a.hero["crit"] = 0.0
		perfect += int(a.attack("perfect")["damage"])
		var b = _model("golem", i)
		b.hero["crit"] = 0.0
		miss += int(b.attack("miss")["damage"])
	ok(perfect > miss * 1.4, "un coup parfait fait nettement plus mal (%d vs %d)" % [perfect, miss])


func test_ap_economy_and_skills() -> void:
	var model = _model("golem")
	eq(int(model.hero["ap"]), 1, "Élan de départ")
	ok(not model.can_use_skill("dawn_strike"), "pas assez d'Élan")
	model.attack("perfect")
	eq(int(model.hero["ap"]), 3, "+2 Élan sur un coup parfait")
	ok(model.can_use_skill("dawn_strike"), "technique disponible")
	var result: Dictionary = model.skill("dawn_strike", "good")
	ok(result["ok"], "technique lancée")
	eq(int(model.hero["ap"]), 1, "coût déduit")
	ok(not model.can_use_skill("sunburst"), "technique non apprise refusée")


func test_guard_and_parry_reduce_damage() -> void:
	var move := {"name": "Test", "power": 1.0}
	var full := 0
	var guarded := 0
	var parried := 0
	for i in 30:
		var a = _model("golem", i)
		full += int(a.foe_hit(move, "miss")["damage"])
		var b = _model("golem", i)
		b.guard()
		guarded += int(b.foe_hit(move, "miss")["damage"])
		var c = _model("golem", i)
		parried += int(c.foe_hit(move, "perfect")["damage"])
	ok(guarded < full * 0.7, "la garde réduit les dégâts")
	ok(parried < full * 0.45, "la parade parfaite réduit fortement les dégâts")


func test_perfect_parry_blocks_status() -> void:
	var move := {"name": "Jet", "power": 0.5, "effect": "poison", "chance": 1.0}
	var model = _model("slime")
	model.foe_hit(move, "perfect")
	eq(int(model.hero["poison"]), 0, "pas de poison après une parade parfaite")
	model.foe_hit(move, "miss")
	ok(int(model.hero["poison"]) > 0, "empoisonné sans parade")
	var start: Dictionary = model.hero_turn_start()
	ok(int(start["poison"]) > 0, "le poison fait des dégâts en début de tour")


func test_telegraphed_move_hits_next_turn() -> void:
	var model = _model("loup", 1)
	var telegraphed := false
	for i in 30:
		var plan: Dictionary = model.foe_plan()
		if plan["type"] == "telegraph":
			telegraphed = true
			var next: Dictionary = model.foe_plan()
			eq(next["type"], "move", "l'attaque chargée suit")
			ok(bool(next["charged"]), "marquée comme chargée")
			eq(next["move"]["name"], plan["move"]["name"], "même attaque")
			break
	ok(telegraphed, "le loup finit par charger son bond")


func test_boss_phase_changes_moves() -> void:
	var model = _model("ambrelin")
	model.foe["hp"] = int(model.foe["max_hp"] * 0.45)
	model.hero["atk"] = 30
	var hit: Dictionary = model.attack("good")
	ok(not hit["phase"].is_empty(), "passage de phase sous 40 %")
	eq(model.phase, 0, "phase 0 active")
	var names: Array = model.current_moves().map(func(m: Dictionary) -> String: return m["name"])
	contains(names, "Carapace d'ambre", "nouvelles attaques")


func test_flee_rules() -> void:
	var boss = _model("ambrelin")
	ok(not boss.flee()["ok"], "on ne fuit pas un gardien")
	var model = _model("gobelin", 3)
	var fled := false
	for i in 10:
		fled = fled or bool(model.flee()["ok"])
	ok(fled, "la fuite finit par réussir (chance croissante)")


func test_rewards() -> void:
	var model = _model("gobelin")
	var rewards: Dictionary = model.rewards()
	eq(int(rewards["xp"]), int(Content.enemy("gobelin")["xp"]), "XP")
	eq(int(rewards["gold"]), int(Content.enemy("gobelin")["gold"]), "or")
