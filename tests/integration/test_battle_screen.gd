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
	var result: String = await battle.start("drone", {"bg": "quai"})
	eq(result, "win", "victoire")
	ok(Game.gold > gold, "or gagné")
	ok(Game.xp > 0 or Game.level > 1, "XP gagnée")
	ok(Game.hp > 0, "PV synchronisés")


func test_items_and_skills_in_battle() -> void:
	Game.gain_xp(500)
	Game.set_hp(10)
	Game.add_item("injecteur", 1)
	var injecteurs := Game.item_count("injecteur")
	var used := [false]
	var battle := _battle("good", func(b) -> Dictionary:
		if not used[0]:
			used[0] = true
			return {"type": "item", "id": "injecteur"}
		if b.model.can_use_skill("tir_charge"):
			return {"type": "skill", "id": "tir_charge"}
		return {"type": "attack"}
	)
	var result: String = await battle.start("rat", {})
	eq(result, "win", "victoire")
	eq(Game.item_count("injecteur"), injecteurs - 1, "injecteur consommé")


func test_flee() -> void:
	var battle := _battle("miss", func(_b) -> Dictionary: return {"type": "flee"})
	var result: String = await battle.start("drone", {"seed": 4})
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
	var result: String = await battle.start("collecteur", {})
	ne(result, "flee", "pas de fuite face à un gardien")


func test_squash_and_shadow_effects() -> void:
	var battle := _battle("perfect", func(_b) -> Dictionary: return {"type": "attack"})
	await battle.start("drone", {"bg": "quai", "seed": 2})
	# L'ombre reste collée au sol, sous le sprite, à l'échelle de base.
	eq(battle._hero_shadow.position.x, battle._hero.position.x, "ombre alignée en x")
	eq(battle._hero_shadow.position.y, battle._hero_home.y, "ombre au sol")
	ok(battle._hero_shadow.scale.is_equal_approx(battle._hero_shadow_scale0), "ombre à l'échelle de base")
	var image: Image = battle._hero.texture.get_image()
	var feet := image.get_height() - 1
	while range(0, image.get_width() / 8, 3).all(func(x: int) -> bool: return image.get_pixel(x, feet).a < 0.8):
		feet -= 1
	between(battle._hero.offset.y + feet - image.get_height() * 0.5, -12.0, 12.0, "pieds du héros sur l'origine")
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
	await battle.start("drone", {"bg": "quai", "seed": 5})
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
	await battle.start("drone", {"bg": "quai", "seed": 6})
	eq(battle._menu.columns, 5, "menu sur une seule rangée en paysage")
	var foe_top: float = battle._foe_home.y - battle._foe.texture.get_height() * battle._foe_scale0.y
	ok(battle._foe_panel.get_global_rect().end.y < foe_top, "le HUD ennemi ne masque pas l'ennemi")
	ok(battle._hero_panel.get_global_rect().end.y < foe_top, "le HUD héros reste au-dessus de la scène")
	var before := battle._stage.get_child_count()
	battle._strike_feedback({"timing": "perfect", "stunned": true, "strong": true}, "impact", 20)
	var texts: Array = battle._stage.get_children().slice(before).filter(func(node: Node) -> bool: return node is Label)
	eq(texts.size(), 4, "parfait, dégâts, point faible, étourdi")
	for text: Label in texts:
		ok(text.position.y - 46.0 >= battle._foe_panel.get_rect().end.y, "« %s » monte sans recouvrir la plaque" % text.text)
		for other: Label in texts:
			ok(other == text or not text.get_rect().intersects(other.get_rect()), "« %s » et « %s » se lisent" % [text.text, other.text])
	battle._menu_panel.show()
	battle._show_main_menu()
	await tree.process_frame
	await tree.process_frame
	ok(battle._menu_panel.get_global_rect().position.y > battle._hero_home.y, "le menu reste sous la scène")
	ok(battle._menu_scroll.size.y >= battle._menu.size.y, "les cinq commandes tiennent sans défiler")
	ok(battle._message.get_global_rect().position.y > battle._hero_home.y, "le message reste sous le héros")
	ok(battle._hint.get_global_rect().position.y > battle._hero_home.y, "l'aide reste sous le héros")


func test_a_tall_boss_fits_between_the_plates_and_the_menu() -> void:
	for size: Vector2i in [Vector2i(540, 960), Vector2i(1536, 2048), Vector2i(900, 960), Vector2i(844, 390), Vector2i(1280, 720)]:
		tree.root.size = size
		await frames(2)
		var battle := _battle("perfect", func(_b) -> Dictionary: return {"type": "guard"})
		battle.start("zenith", {"bg": "tour", "seed": 1})
		battle._menu_panel.show()
		battle._show_main_menu()
		await frames(2)
		var plate: Control = battle._hero_panel if battle._portrait else battle._foe_panel
		var head: float = battle._foe_home.y + (battle._foe_foot - battle._foe.texture.get_height() * 0.5) * battle._foe_scale0.y
		ok(plate.get_rect().end.y <= head, "%s : les plaques ne couvrent pas la tête de ZÉNITH" % size)
		ok(battle._hero_home.y <= battle._menu_panel.get_rect().position.y, "%s : le menu ne couvre pas les pieds de Kael" % size)
		battle.queue_free()
