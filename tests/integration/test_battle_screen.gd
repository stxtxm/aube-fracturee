extends "res://tests/lib/test_case.gd"
## Écran de combat piloté automatiquement (autopilot + timing forcé).

const BattleScreen = preload("res://engine/battle/battle_screen.gd")


func before_each() -> void:
	Engine.time_scale = 6.0


func after_each() -> void:
	tree.root.size = Vector2i(1280, 720)


func _battle(timing: String, policy: Callable) -> BattleScreen:
	var battle: BattleScreen = add(BattleScreen.new())
	battle.auto_timing = timing
	battle.autopilot = policy
	return battle


func test_win_gives_rewards() -> void:
	var gold := Game.gold
	var battle := _battle("perfect", func(_b) -> Dictionary: return {"type": "attack"})
	var result: String = await battle.start("gobelin", {"bg": "meadow"})
	eq(result, "win", "victoire")
	ok(Game.gold > gold, "or gagné")
	ok(Game.xp > 0 or Game.level > 1, "XP gagnée")
	ok(Game.hp > 0, "PV synchronisés")


func test_items_and_skills_in_battle() -> void:
	Game.gain_xp(500)
	Game.set_hp(10)
	Game.add_item("tonic", 1)
	var tonics := Game.item_count("tonic")
	var used := [false]
	var battle := _battle("good", func(b) -> Dictionary:
		if not used[0]:
			used[0] = true
			return {"type": "item", "id": "tonic"}
		if b.model.can_use_skill("dawn_strike"):
			return {"type": "skill", "id": "dawn_strike"}
		return {"type": "attack"}
	)
	var result: String = await battle.start("slime", {})
	eq(result, "win", "victoire")
	eq(Game.item_count("tonic"), tonics - 1, "tonique consommé")


func test_flee() -> void:
	var battle := _battle("miss", func(_b) -> Dictionary: return {"type": "flee"})
	var result: String = await battle.start("gobelin", {"seed": 4})
	eq(result, "flee", "fuite réussie")


func test_cannot_flee_bosses() -> void:
	var tries := [0]
	var battle := _battle("perfect", func(b) -> Dictionary:
		tries[0] += 1
		if tries[0] <= 2:
			return {"type": "flee"}
		return {"type": "attack"}
	)
	Game.gain_xp(3000)
	var result: String = await battle.start("ambrelin", {})
	ne(result, "flee", "pas de fuite face à un gardien")


func test_squash_and_shadow_effects() -> void:
	var battle := _battle("perfect", func(_b) -> Dictionary: return {"type": "attack"})
	await battle.start("gobelin", {"bg": "meadow", "seed": 2})
	# L'ombre reste collée au sol, sous le sprite, à l'échelle de base.
	eq(battle._hero_shadow.position.x, battle._hero.position.x, "ombre alignée en x")
	eq(battle._hero_shadow.position.y, battle._hero_home.y, "ombre au sol")
	ok(battle._hero_shadow.scale.is_equal_approx(battle._hero_shadow_scale0), "ombre à l'échelle de base")
	var used: Rect2i = battle._hero.texture.get_image().get_used_rect()
	eq(battle._hero.offset.y, battle._hero.texture.get_height() * 0.5 - used.end.y, "pieds du héros sur l'origine")
	# En l'air, l'ombre rétrécit.
	battle._hero.position = battle._hero_home + Vector2(0, -80)
	battle._update_shadow(battle._hero_shadow, battle._hero, battle._hero_home, battle._hero_shadow_scale0)
	var shrunk: Vector2 = battle._hero_shadow_scale0 * (1.0 - 0.45 * 0.5)
	ok(battle._hero_shadow.scale.is_equal_approx(shrunk), "ombre rétrécie en l'air")
	battle._hero.position = battle._hero_home
	# Un écrasement enchaîné revient à l'échelle de base et se nettoie.
	battle._squash(battle._hero, battle._hero_scale0, 0.3, 0.1)
	battle._squash(battle._hero, battle._hero_scale0, -0.2, 0.1)
	await battle._wait(0.5)
	ok(battle._hero.scale.is_equal_approx(battle._hero_scale0), "écrasement revenu à la base")
	ok(battle._squash_tweens.is_empty(), "tweens d'écrasement nettoyés")


func test_portrait_layout_keeps_stage_clear() -> void:
	tree.root.size = Vector2i(1080, 2424)
	await tree.process_frame
	var battle := _battle("perfect", func(_b) -> Dictionary: return {"type": "attack"})
	await battle.start("gobelin", {"bg": "meadow", "seed": 5})
	eq(battle._menu.columns, 2, "menu en deux colonnes en portrait")
	var foe_top: float = battle._foe_home.y - battle._foe.texture.get_height() * battle._foe_scale0.y
	ok(battle._foe_panel.get_global_rect().end.y < foe_top, "le HUD ennemi ne masque pas l'ennemi")
	var hero_top: float = battle._hero_home.y - battle._hero.texture.get_height() * battle._hero_scale0.y
	ok(battle._hero_panel.get_global_rect().end.y < hero_top, "le HUD héros ne masque pas le héros")
	ok(battle._menu_panel.get_global_rect().position.y > battle._hero_home.y, "le menu reste sous la scène")
	ok(battle._hint.get_global_rect().position.y > battle._hero_home.y, "l'aide reste sous la scène")


func test_landscape_layout_keeps_stage_clear() -> void:
	tree.root.size = Vector2i(1616, 720)
	await tree.process_frame
	var battle := _battle("perfect", func(_b) -> Dictionary: return {"type": "attack"})
	await battle.start("gobelin", {"bg": "meadow", "seed": 6})
	eq(battle._menu.columns, 2, "menu en deux colonnes en paysage")
	var foe_top: float = battle._foe_home.y - battle._foe.texture.get_height() * battle._foe_scale0.y
	ok(battle._foe_panel.get_global_rect().end.y < foe_top, "le HUD ennemi ne masque pas l'ennemi")
	ok(battle._hero_panel.get_global_rect().end.y < foe_top, "le HUD héros reste au-dessus de la scène")
	ok(battle._menu_panel.get_global_rect().position.y > battle._foe_home.y, "le menu reste sous l'ennemi")
	ok(battle._message.get_global_rect().position.y > battle._hero_home.y, "le message reste sous le héros")
	ok(battle._hint.get_global_rect().position.y > battle._hero_home.y, "l'aide reste sous le héros")
