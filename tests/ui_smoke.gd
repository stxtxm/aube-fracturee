extends SceneTree

# Parcours simple : une carte, rencontres aléatoires et objectif de six victoires.

const MainScene = preload("res://scenes/Main.tscn")
const SaveStore = preload("res://scripts/save_store.gd")
const MapView = preload("res://scripts/map_view.gd")
const SAVE_TEST_PATH := "user://ui-smoke-save-test.json"

var failures := 0
var checks := 0


func _initialize() -> void:
    _run.call_deferred()


func check(condition: bool, label: String) -> void:
    checks += 1
    if condition:
        print("  ok   ", label)
        return
    failures += 1
    printerr("  FAIL " + label)


func _finish_dialogue(intro) -> void:
    var steps := 0
    while intro._scene.visible and steps < 8:
        intro.advance()
        await create_timer(0.36).timeout
        steps += 1


func _run() -> void:
    if FileAccess.file_exists(SAVE_TEST_PATH):
        DirAccess.remove_absolute(ProjectSettings.globalize_path(SAVE_TEST_PATH))
    var world = MainScene.instantiate()
    world.save_path = SAVE_TEST_PATH
    root.add_child(world)
    await process_frame
    await process_frame

    check(world.state == world.State.CINEMATIC, "l’introduction courte s’ouvre au naufrage")
    check(world.intro._line.text.contains("6 créatures"), "l’objectif est expliqué en une phrase")
    check(world.intro._pages.size() >= 3, "l’intro guide aussi la stèle, l’échoppe et les herbes hautes")
    check(world.hp == world._max_hp() and world.hp_bar.value == world.hp, "Kael commence avec la barre de vie pleine")
    check(world.ENCOUNTER_CHANCE == 0.12, "les rencontres sont moins fréquentes")
    check(world.save_stele != null and world._near_save_stele(), "une stèle est placée près du départ")
    check(not world._is_walkable(world.STELE_CELL), "la stèle occupe une case physique infranchissable")
    check(world.shopkeeper != null and world.shopkeeper.z_index == 4 and not world._is_walkable(world.SHOP_CELL), "l'échoppe d'origine occupe une clairière près du départ")
    check(world._near_shop() and world.tile_at(world.SHOP_CELL) != MapView.Tile.TREE, "le shop reste accessible sans être posé sur un arbre")
    check(world.hero.sprite.scale.x >= 1.05, "Kael est légèrement agrandi pour mieux se lire")
    check(not world.save_button.visible, "la sauvegarde attend la fin de l'introduction")
    world._build_touch_controls(true)
    check(world.touch_hint.text.contains("Touchez"), "le déplacement tactile reste annoncé")
    check(world.touch_layer.get_node_or_null("AnalogStick") == null, "aucun joystick n’est réapparu")
    await _finish_dialogue(world.intro)
    await process_frame
    check(world.state == world.State.EXPLORE, "le joueur reprend rapidement la main")
    check(world.intro.phase == world.intro.Phase.COMPLETE, "les rencontres aléatoires sont activées")
    check(world.intro._goal.text.contains("0/6"), "l’objectif affiche la progression")
    check(world.grass_guide != null and world.grass_guide.visible and world._guide_has_target, "un losange doré indique les hautes herbes")
    check(world.map_width == 48 and world.map_height == 36 and world.map_view.visible, "une seule carte reste active")
    check(world.save_button.visible, "le bouton de sauvegarde apparaît près de la stèle")
    check(world.shop_button.visible, "le bouton SHOP apparaît près de l'étal")
    var before_stele_bump: Vector2i = world.hero_cell
    world._try_step(Vector2i.RIGHT)
    check(world.hero_cell == before_stele_bump, "Kael bute contre la stèle au lieu de la traverser")
    check(not world._find_walk_path(world.START_CELL, Vector2i(11, 9)).has(world.STELE_CELL), "le chemin tactile contourne la stèle")
    world.hp = 8
    world.heals = 0
    world.save_button.emit_signal("pressed")
    var rested_save := SaveStore.read_data(SAVE_TEST_PATH)
    check(world.hp == world._max_hp() and world.heals == world.HEALS_PER_REST, "la stèle restaure PV et soins")
    check(int(rested_save.get("hp", 0)) == world._max_hp() and int(rested_save.get("heals", 0)) == world.HEALS_PER_REST, "la sauvegarde conserve les ressources restaurées")
    check(world.hero._rest_ring != null, "une animation de repos se déclenche à la stèle")
    check(rested_save.has("equipment"), "la sauvegarde conserve le format d'inventaire")

    world.xp = world.XP_BASE - 1
    world.xp_needed = world.XP_BASE
    world.hp = 8
    world.state = world.State.BATTLE
    world._on_battle_finished({"won": true, "hp": 8, "xp": 8, "heals": 1})
    check(world.level == 2 and world.xp_needed == 42, "un niveau demande davantage d'expérience")
    check(world.hp == 14 and world.hp < world._max_hp(), "un niveau ne restaure plus toute la vie")
    check(world.heals == 1, "les soins consommés sont conservés entre les combats")
    check(world.gold == 27, "la première victoire verse une prime de 15 G")
    check(not world.grass_guide.visible, "le repère disparaît après la première victoire")

    world.state = world.State.BATTLE
    world._on_battle_finished({"won": true, "hp": world.hp, "xp": 0})
    check(world.gold == 39 and world.wins == 2, "les victoires rapportent de l'or")
    world.shop_button.emit_signal("pressed")
    check(world.shop_panel.is_open(), "la marchande ouvre son étal")
    world.shop_panel.item_buttons["bronze_blade"].emit_signal("pressed")
    check(world.gold == 15 and world.equipment.has("bronze_blade"), "l'achat équipe une arme contre de l'or")
    check(world._atk() == 16, "l'arme augmente l'attaque du héros")
    world.shop_panel.close_shop()

    world.state = world.State.BATTLE
    world._on_battle_finished({"won": false, "lost": true, "hp": 0})
    check(world.state == world.State.EXPLORE, "une défaite restaure la dernière sauvegarde")
    check(world.gold == 0 and world.equipment.is_empty() and world.wins == 0, "la défaite annule l'or, l'équipement et les victoires non sauvegardés")
    check(world.level == 1 and world.hp == world._max_hp() and world.heals == world.HEALS_PER_REST, "la progression et les soins reviennent à l'état sauvegardé")

    var grass_cell := Vector2i.ZERO
    var start_cell := Vector2i.ZERO
    var direction := Vector2i.ZERO
    for y in world.map_height:
        for x in world.map_width:
            var candidate := Vector2i(x, y)
            if not world._is_tall_grass(candidate):
                continue
            for step_dir: Vector2i in [Vector2i.UP, Vector2i.RIGHT, Vector2i.DOWN, Vector2i.LEFT]:
                var previous: Vector2i = candidate - step_dir
                if world._is_walkable(previous):
                    grass_cell = candidate
                    start_cell = previous
                    direction = step_dir
                    break
            if grass_cell != Vector2i.ZERO:
                break
        if grass_cell != Vector2i.ZERO:
            break
    check(grass_cell != Vector2i.ZERO, "la carte contient des herbes accessibles")

    # On choisit une graine qui ne déclenche PAS de rencontre aléatoire :
    # la toute première entrée dans les herbes doit malgré tout lancer le tutoriel.
    var seed_value := 0
    while true:
        var probe := RandomNumberGenerator.new()
        probe.seed = seed_value
        if probe.randf() >= world.ENCOUNTER_CHANCE:
            break
        seed_value += 1
    world.rng.seed = seed_value
    world.hero_cell = start_cell
    world.hero.position = world._cell_center(start_cell)
    world._try_step(direction)
    await create_timer(world.STEP_DURATION + 0.1).timeout
    check(world.hero_cell == grass_cell, "Kael peut entrer dans les herbes")
    check(world.state == world.State.BATTLE, "la première entrée dans les herbes déclenche toujours un combat")
    check(world._first_encounter_done, "le combat tutoriel est marqué comme joué")
    check(world.battle != null and world.battle.model.foe_name == "Gobelin mousse", "le premier combat est un gobelin tutoriel")
    check(world.battle.model.foe_max_hp == world.FIRST_FOE_HP, "le premier ennemi est plus court à vaincre")
    check(world.battle._tutorial and world.battle._message.text.contains("Attaque"), "le premier combat explique les actions")
    check(world.battle.model.heals_left == world.heals, "le combat reprend la réserve de soins du héros")

    world._on_battle_finished({"won": false, "lost": true, "hp": 0})
    check(world.hero_cell == world.START_CELL and world.hp == world._max_hp(), "une défaite ramène Kael au départ")
    check(world.state == world.State.EXPLORE, "l’exploration reprend après une défaite")

    for victory in 5:
        world.state = world.State.BATTLE
        world._on_battle_finished({"won": true, "hp": world._max_hp(), "xp": 0})
        check(world.wins == victory + 1, "victoire %d/6 comptée" % (victory + 1))
    check(world.state == world.State.EXPLORE and world.intro._goal.text.contains("5/6"), "l’objectif reste simple avant la sixième victoire")

    world.state = world.State.BATTLE
    world._on_battle_finished({"won": true, "hp": world._max_hp(), "xp": 0})
    check(world.state == world.State.CINEMATIC, "la sixième victoire termine l’objectif")
    check(world.intro.phase == world.intro.Phase.SIGNAL, "une courte scène confirme le signal envoyé")
    await _finish_dialogue(world.intro)
    check(world.state == world.State.EXPLORE and world.intro.signal_sent, "l’île reste explorable après le signal")
    check(world.intro._goal.text.contains("terminé"), "l’objectif est marqué comme terminé")

    world.hero_cell = world.START_CELL
    world.hero.position = world._cell_center(world.START_CELL)
    world.moving = false
    world.level = 2
    world.xp = 3
    world.wins = 4
    world.hp = 41
    world.gold = 55
    world.equipment.append("bronze_blade")
    world._update_hud(false)
    world.save_button.emit_signal("pressed")
    var first_save := SaveStore.read_data(SAVE_TEST_PATH)
    check(int(first_save.get("level", 0)) == 2 and int(first_save.get("wins", 0)) == 4 and int(first_save.get("gold", 0)) == 55 and int(first_save.get("hp", 0)) == world._max_hp(), "la stèle sauvegarde progression, or et soins")
    world.level = 3
    world.xp = 5
    world.wins = 5
    world.hp = 47
    world.gold = 13
    world.equipment.clear()
    world.equipment.append_array(["warden_coat", "heart_charm"])
    world.save_button.emit_signal("pressed")
    var overwritten_save := SaveStore.read_data(SAVE_TEST_PATH)
    check(int(overwritten_save.get("level", 0)) == 3 and int(overwritten_save.get("wins", 0)) == 5 and int(overwritten_save.get("gold", 0)) == 13 and int(overwritten_save.get("hp", 0)) == world._max_hp(), "la nouvelle sauvegarde remplace l'unique fichier")

    var loaded_world = MainScene.instantiate()
    loaded_world.save_path = SAVE_TEST_PATH
    root.add_child(loaded_world)
    await process_frame
    await process_frame
    check(loaded_world.state == loaded_world.State.EXPLORE, "une partie sauvegardée reprend sans rejouer l'intro")
    check(loaded_world.level == 3 and loaded_world.wins == 5 and loaded_world.hp == loaded_world._max_hp() and loaded_world.gold == 13, "progression, PV et or sont restaurés")
    check(loaded_world.equipment.has("warden_coat") and loaded_world._defense() == 9, "l'équipement et ses bonus sont restaurés")
    check(loaded_world.hero_cell == world.START_CELL and loaded_world.intro.signal_sent, "position et signal sont restaurés")

    loaded_world.queue_free()
    world.queue_free()
    await process_frame
    if FileAccess.file_exists(SAVE_TEST_PATH):
        DirAccess.remove_absolute(ProjectSettings.globalize_path(SAVE_TEST_PATH))
    if failures == 0:
        print("UI SMOKE: PASS (%d vérifications)" % checks)
    else:
        printerr("UI SMOKE: FAIL (%d échec(s) / %d vérifications)" % [failures, checks])
    quit(0 if failures == 0 else 1)
