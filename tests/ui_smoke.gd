extends SceneTree

# Parcours narratif complet : entrée, donjon, boss, saut temporel et auberge.

const MainScene = preload("res://scenes/Main.tscn")
const StoryMapView = preload("res://scripts/story_map_view.gd")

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
    while intro._scene.visible and steps < 20:
        intro.advance()
        await create_timer(0.36).timeout
        steps += 1


func _walk_to(world, target: Vector2i, enters_dungeon: bool = false) -> void:
    if not world._request_path_to_cell(target):
        check(false, "destination atteignable : %s" % target)
        return
    var step_count: int = world._tap_path.size()
    await create_timer(world.STEP_DURATION * float(step_count + 2) + 0.35).timeout
    if enters_dungeon:
        check(world.active_region == world.Region.DUNGEON, "Kael entre dans le donjon depuis %s" % target)
    else:
        check(world.hero_cell == target, "Kael atteint %s" % target)


func _run() -> void:
    var world = MainScene.instantiate()
    root.add_child(world)
    await process_frame
    await process_frame

    check(world.state == world.State.CINEMATIC, "la scène d’ouverture lance l’introduction")
    check(world.hp == 24 and world._max_hp() == 36, "Kael se réveille blessé après le naufrage")
    world._build_touch_controls(true)
    check(world.touch_hint.text.contains("Touchez"), "le guide mobile annonce le déplacement tactile")
    await _finish_dialogue(world.intro)
    check(world.state == world.State.EXPLORE, "les dialogues d’ouverture rendent la main")
    check(world.intro.phase == world.intro.Phase.FIND_DUNGEON, "l’objectif devient retrouver l’Observatoire")
    check(world.intro._goal.text.contains("Observatoire"), "l’objectif du donjon est affiché")

    await _walk_to(world, world.intro.DUNGEON_ENTRANCE_CELL, true)
    check(world.active_region == world.Region.DUNGEON, "l’entrée mène à une vraie carte de donjon")
    check(world.state == world.State.CINEMATIC, "l’arrivée au donjon déclenche une scène")
    check(world.intro.phase == world.intro.Phase.DUNGEON_INTRO, "le dialogue situe le donjon et son fragment")
    await _finish_dialogue(world.intro)
    check(world.state == world.State.EXPLORE, "Kael peut explorer le donjon")
    check(not world._is_walkable(StoryMapView.BOSS_GATE_CELL), "la grille bloque le boss avant le fragment")

    world.hp = 5
    await _walk_to(world, StoryMapView.RELIC_CELL)
    check(world.intro.relic_found, "le fragment du sceau est découvert")
    check(world._is_walkable(StoryMapView.BOSS_GATE_CELL), "le fragment ouvre la grille du boss")
    check(world.hp == world._max_hp(), "la réserve du fragment prépare Kael au combat")
    await _finish_dialogue(world.intro)

    await _walk_to(world, StoryMapView.BOSS_CELL)
    check(world.state == world.State.CINEMATIC, "une scène précède le combat de boss")
    check(world.intro.phase == world.intro.Phase.BOSS_INTRO, "le Veilleur dialogue avant le combat")
    await _finish_dialogue(world.intro)
    check(world.state == world.State.BATTLE, "le dialogue lance le combat du boss")
    check(world.battle.model.foe_name == "Le Veilleur de la Faille", "le premier boss est identifié")
    check(world.battle.model.foe_hp == 44, "le boss a des caractéristiques dédiées")
    check(world.battle._flee_button.disabled, "la fuite est impossible contre le boss")
    world._on_battle_finished({"won": false, "lost": true, "hp": 0})
    check(world.state == world.State.EXPLORE, "une défaite contre le boss laisse réessayer")
    check(world.hero_cell == StoryMapView.DUNGEON_START_CELL, "une défaite ramène au seuil du donjon")
    await _walk_to(world, StoryMapView.BOSS_CELL)
    await _finish_dialogue(world.intro)
    check(world.state == world.State.BATTLE, "le Veilleur peut être affronté à nouveau")
    world.battle.model.foe_hp = 1
    world.battle._on_attack()
    await create_timer(2.6).timeout
    check(world.state == world.State.CINEMATIC, "la victoire lance la scène d’explosion")
    check(world.intro.phase == world.intro.Phase.BOSS_AFTERMATH, "le dialogue d’après-boss est affiché")

    await _finish_dialogue(world.intro)
    check(world.active_region == world.Region.RUINED_INN, "l’explosion téléporte Kael dans le monde futur")
    check(world.hero_cell == StoryMapView.INN_START_CELL, "Kael se réveille dans une chambre d’auberge")
    check(world.intro.phase == world.intro.Phase.COMPLETE, "la scène de réveil finit avec un nouvel objectif")
    check(world.state == world.State.EXPLORE, "Kael peut explorer les ruines après le réveil")
    check(world.intro._goal.text.contains("aubergiste"), "l’aubergiste devient le nouvel objectif")

    await _walk_to(world, StoryMapView.INNKEEPER_CELL)
    check(world.state == world.State.CINEMATIC, "rencontrer l’aubergiste déclenche un dialogue")
    await _finish_dialogue(world.intro)
    check(world.intro.innkeeper_spoken, "l’aubergiste révèle le saut de sept ans et la dévastation")
    check(world.intro._goal.text.contains("Nora"), "la quête de retrouver Nora continue après l’intro")

    var wins_before: int = world.wins
    var level_before: int = world.level
    world.state = world.State.BATTLE
    world._on_battle_finished({"won": true, "hp": 12, "xp": 10})
    check(world.wins == wins_before + 1 and world.level > level_before, "les combats ordinaires gardent leur progression")
    check(world.hp == world._max_hp(), "la montée de niveau restaure les PV")
    world.hero_cell = Vector2i(20, 10)
    world.hp = 5
    world.state = world.State.BATTLE
    world._on_battle_finished({"won": false, "lost": true, "hp": 0})
    check(world.hero_cell == StoryMapView.INN_START_CELL, "une défaite ramène Kael à l’auberge")
    check(world.hp == world._max_hp(), "une défaite restaure les PV")

    world._start_battle()
    await process_frame
    check(world.state == world.State.BATTLE and world.battle != null, "les combats restent disponibles après l’intro")
    if world.battle != null:
        world.battle.model.foe_hp = 1
        world.battle._on_attack()
        await create_timer(2.6).timeout
    check(world.state == world.State.EXPLORE, "un combat ordinaire se termine sans rejouer l’épilogue")
    check(world.battle == null, "l’écran de combat est libéré")

    world.queue_free()
    await process_frame
    if failures == 0:
        print("UI SMOKE: PASS (%d vérifications)" % checks)
    else:
        printerr("UI SMOKE: FAIL (%d échec(s) / %d vérifications)" % [failures, checks])
    quit(0 if failures == 0 else 1)
