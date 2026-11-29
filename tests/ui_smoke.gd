extends SceneTree

var failures := 0
var checks := 0


func _initialize() -> void:
	_run()


func check(condition: bool, label: String) -> void:
	checks += 1
	if condition:
		print("  ok  ", label)
	else:
		failures += 1
		printerr("  FAIL ", label)


func _run() -> void:
	await _test_overworld()
	await _test_battle()

	if failures == 0:
		print("UI TESTS: PASS (%d vérifications)" % checks)
	else:
		printerr("UI TESTS: FAIL (%d échec(s) / %d vérifications)" % [failures, checks])
	quit(0 if failures == 0 else 1)


func _find_walkable_adjacent(world, cell: Vector2i) -> Vector2i:
	for dir in [Vector2i.UP, Vector2i.DOWN, Vector2i.LEFT, Vector2i.RIGHT]:
		var c: Vector2i = cell + dir
		if not world._is_blocked(c) and world._enemy_at(c) < 0:
			return c
	return Vector2i(-1, -1)


func _move_hero_to(world, target: Vector2i) -> bool:
	# Placement direct pour les tests de fumée : on valide la logique de jeu,
	# pas le pathfinding.
	if world._is_blocked(target):
		return false
	world.grid_pos = target
	world.hero.position = world._cell_center(target)
	return true


func _test_overworld() -> void:
	var world = load("res://scenes/Main.tscn").instantiate()
	world.map_seed = 123456
	root.add_child(world)
	await process_frame
	await process_frame
	await create_timer(0.2).timeout

	check(world.get("intro_overlay") != null, "la carte charge son script")
	if world.get("intro_overlay") == null:
		world.queue_free()
		await process_frame
		return

	check(world.intro_overlay.visible, "l'écran titre s'affiche au lancement")
	check(world.start_button != null, "le bouton Partir est présent")
	check(world.update_button != null, "le bouton de mise à jour est présent")
	check(world.update_panel != null, "le panneau de mise à jour est présent")
	check(world.build_label != null, "le build courant est affiché")
	check(world.build_label.text.begins_with("BUILD "), "le libellé du build est formaté")
	check(world.status_label.text == "GARDIENS 3 / 3", "le HUD affiche les gardiens")
	check(world.grid_pos == world.spawn_pos, "Kael démarre au point d'apparition")
	check(world.hero.position == world._cell_center(world.spawn_pos), "Kael est placé au centre de sa tuile")

	# La carte est procédurale.
	check(world.tiles.size() == world.MAP_H, "la carte a la hauteur attendue")
	check(world.tiles[0].size() == world.MAP_W, "la carte a la largeur attendue")
	var tall_grass_count := 0
	for y in world.MAP_H:
		for x in world.MAP_W:
			if world._tile_at(Vector2i(x, y)) == ",":
				tall_grass_count += 1
	check(tall_grass_count >= 40, "la génération crée des hautes herbes")

	# Déplacement relatif.
	world.intro_overlay.visible = false
	var start_pos: Vector2i = world.grid_pos
	var moved := false
	for dir in [Vector2i.RIGHT, Vector2i.LEFT, Vector2i.DOWN, Vector2i.UP]:
		var target: Vector2i = start_pos + dir
		if not world._is_blocked(target) and world._enemy_at(target) < 0:
			world.try_step(dir)
			await create_timer(0.25).timeout
			check(world.grid_pos == target, "un pas déplace Kael d'une tuile")
			moved = true
			break
	check(moved, "au moins une direction de départ est libre")

	# Rencontre aléatoire : on force les conditions.
	world.battle_active = false
	world.moving = false
	var grass_cell := Vector2i(-1, -1)
	for y in world.MAP_H:
		for x in world.MAP_W:
			var c := Vector2i(x, y)
			if world._tile_at(c) == "," and world._enemy_at(c) < 0:
				grass_cell = c
				break
		if grass_cell.x >= 0:
			break
	check(grass_cell.x >= 0, "une case de hautes herbes est trouvée")
	if grass_cell.x >= 0:
		world.grid_pos = grass_cell
		world.hero.position = world._cell_center(grass_cell)
		world.encounter_steps = 99
		world.next_random_encounter = 0
		world._maybe_trigger_random_encounter()
		await process_frame
		await process_frame
		check(world.battle_active, "les hautes herbes déclenchent une rencontre aléatoire")
		check(world.battle != null, "le combat aléatoire est instancié")
		check(world.battle.encounter_ids.size() == 1, "la rencontre aléatoire a un ennemi")
		if world.battle_active and world.battle != null:
			# Simuler une victoire pour reprendre la carte.
			world._on_battle_closed("victory", -1)
			await process_frame
			await process_frame
		check(not world.battle_active, "la carte reprend après la rencontre aléatoire")

	# Gardien fixe.
	var wraith_index := -1
	for i in world.enemies.size():
		if world.enemies[i].enemy_id == "wraith":
			wraith_index = i
			break
	check(wraith_index >= 0, "le gardien Spectre est placé")
	if wraith_index >= 0:
		var wraith_cell: Vector2i = world.enemies[wraith_index].cell
		var adj := _find_walkable_adjacent(world, wraith_cell)
		check(adj.x >= 0, "une case adjacente au Spectre est libre")
		if adj.x >= 0:
			_move_hero_to(world, adj)
			var dir_to_wraith: Vector2i = wraith_cell - adj
			world.try_step(dir_to_wraith)
			await process_frame
			await process_frame
			check(world.battle_active, "toucher un gardien déclenche un combat")
			check(world.battle != null, "l'écran de combat est instancié")
			check(world.battle.return_to_map, "le combat est configuré pour revenir à la carte")
			# Clôture déterministe du combat pour valider la logique carte.
			world._on_battle_closed("victory", wraith_index)
			await process_frame
			await process_frame

	check(not world.battle_active, "la carte reprend après le combat")
	if wraith_index >= 0:
		check(not bool(world.enemies[wraith_index].alive), "le gardien vaincu disparaît de la carte")
	check(world.status_label.text == "GARDIENS 2 / 3", "le HUD se met à jour")

	# Sanctuaire fermé tant qu'il reste des gardiens.
	check(not world.shrine_open, "le sanctuaire reste fermé tant qu'il reste des gardiens")
	var shrine_cell := Vector2i(-1, -1)
	for y in world.MAP_H:
		for x in world.MAP_W:
			if world._tile_at(Vector2i(x, y)) == "S":
				shrine_cell = Vector2i(x, y)
				break
		if shrine_cell.x >= 0:
			break
	check(shrine_cell.x >= 0, "le sanctuaire est placé")
	if shrine_cell.x >= 0:
		check(world._is_blocked(shrine_cell), "les dalles du sanctuaire sont bloquées")

	# Vaincre les gardiens restants.
	for i in world.enemies.size():
		world.enemies[i]["alive"] = false
	world._refresh_status()
	await process_frame
	check(world.shrine_open, "le sanctuaire s'ouvre après les trois gardiens")
	check(world.status_label.text == "GARDIENS 0 / 3", "le HUD affiche 0 gardien")
	if shrine_cell.x >= 0:
		check(not world._is_blocked(shrine_cell), "les dalles du sanctuaire deviennent accessibles")

	# Fin.
	world.ending_shown = false
	world.ending_overlay.visible = false
	_move_hero_to(world, shrine_cell)
	world._maybe_show_ending()
	await process_frame
	check(world.ending_overlay.visible, "l'épilogue s'affiche dans le sanctuaire")
	check(world.ending_title.text == "L'AUBE SE LÈVE", "le titre de l'épilogue est correct")

	# Rejouer.
	world.ending_replay_button.pressed.emit()
	await process_frame
	await process_frame
	check(not world.ending_overlay.visible, "rejouer masque l'épilogue")
	check(not world.shrine_open, "rejouer referme le sanctuaire")
	check(world.grid_pos == world.spawn_pos, "rejouer replace Kael au départ")
	for entry in world.enemies:
		check(bool(entry.alive), "rejouer réveille " + str(entry.label))
	check(world.status_label.text == "GARDIENS 3 / 3", "rejouer réinitialise le HUD")

	world.queue_free()
	await process_frame


func _test_battle() -> void:
	var screen = load("res://scenes/Battle.tscn").instantiate()
	screen.start_immediately = true
	screen.encounter_ids = ["wraith"]
	root.add_child(screen)
	await process_frame
	await process_frame
	await create_timer(0.2).timeout

	if screen.get("model") == null:
		check(false, "l'écran de combat charge son script")
		screen.queue_free()
		await process_frame
		return

	check(screen.model.status == "playing", "le combat est en cours")
	check(screen.enemy_cards.size() == 1, "un seul gardien est affiché")
	check(screen.hero_cards.size() == 1, "un seul héros est affiché")

	var enemy = screen.model.enemies[0]
	var wraith_id: String = enemy.id if "id" in enemy else str(enemy.get("id", "wraith"))
	enemy.hp = 1
	screen._on_attack_pressed()
	await create_timer(0.1).timeout
	if screen.enemy_cards.has(wraith_id):
		screen.enemy_cards[wraith_id].pressed.emit()
	else:
		# fallback: premier bouton ennemi
		for k in screen.enemy_cards.keys():
			screen.enemy_cards[k].pressed.emit()
			break
	await create_timer(1.8).timeout
	check(screen.model.status == "victory", "la victoire est détectée par l'écran")
	check(screen.result_overlay.visible, "l'overlay de résultat s'affiche")
	check(screen.result_title.text == "VICTOIRE", "le titre de victoire est correct")
	check(screen.result_rewards.visible, "les récompenses sont affichées")
	check("REJOUER" in screen.result_button.text, "le bouton relance le combat")

	screen.result_button.pressed.emit()
	await create_timer(0.4).timeout
	check(not screen.result_overlay.visible, "l'overlay se ferme au rejeu")
	check(screen.model.status == "playing", "un nouveau combat démarre")
	check(screen.model.enemies[0].hp == 72, "les gardiens sont restaurés")
	check(screen.menu_state == "commands", "les commandes du nouveau combat sont prêtes")

	screen.queue_free()
	await process_frame
