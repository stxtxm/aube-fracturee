extends SceneTree

# Parcours de jeu headless : tutoriel de survie, déplacement, combat et redémarrage.

const MainScene = preload("res://scenes/Main.tscn")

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


func _walk(world, direction: Vector2i, steps: int) -> void:
    for _step in steps:
        world._try_step(direction)
        await create_timer(world.STEP_DURATION + 0.05).timeout


func _play_intro(world) -> void:
    check(world.state == world.State.CINEMATIC, "la cinématique de réveil s’ouvre au lancement")
    check(world.hp == 24 and world._max_hp() == 36, "Kael commence blessé par le naufrage")
    world._build_touch_controls(true)
    world._set_cinematic(true)
    check(world.touch_layer != null and not world.touch_layer.visible, "les contrôles tactiles sont masqués pendant le réveil")
    check(world.touch_hint != null and world.touch_hint.text.contains("Touchez"), "le guide mobile annonce les contrôles tactiles")
    check(world.touch_layer.get_node_or_null("AnalogStick") == null, "le joystick a été retiré")
    world._try_step(Vector2i.LEFT)
    check(world.hero_cell == Vector2i(9, 9) and not world.moving, "Kael reste immobile pendant le réveil")
    var opening_tap := InputEventScreenTouch.new()
    opening_tap.pressed = true
    world.intro._input(opening_tap)
    await create_timer(0.45).timeout
    check(world.state == world.State.EXPLORE and world.intro.phase == world.intro.Phase.WOOD, "le réveil rend la main et demande de ramasser du bois")
    check(world.touch_layer.visible, "les contrôles tactiles reviennent après le réveil")

    await _walk(world, Vector2i.LEFT, 3)
    check(world.hero_cell == Vector2i(6, 9) and world.intro.phase == world.intro.Phase.CAMP, "le bois ramassé débloque le camp")
    check(world.toast.text.contains("Bois flotté récupéré"), "la récupération du bois est signalée")
    await _walk(world, Vector2i.RIGHT, 3)
    await _walk(world, Vector2i.DOWN, 2)
    check(world.hero_cell == Vector2i(9, 11) and world.state == world.State.CINEMATIC, "l’arrivée au camp lance la scène du premier feu")
    check(world.hp == world._max_hp(), "le premier feu rend tous ses PV à Kael")

    world.intro.advance()
    await create_timer(0.45).timeout
    check(world.state == world.State.EXPLORE and world.intro.phase == world.intro.Phase.COMPLETE, "le premier feu rend l’exploration libre")
    await _walk(world, Vector2i.UP, 1)
    world.hp = 5
    await _walk(world, Vector2i.DOWN, 1)
    check(world.hp == world._max_hp() and world.state == world.State.EXPLORE, "le feu soigne Kael sans rejouer la scène")


func _run() -> void:
    var world = MainScene.instantiate()
    root.add_child(world)
    await process_frame
    await process_frame
    await _play_intro(world)

    await _walk(world, Vector2i.UP, 2)
    var target: Vector2i = world.hero_cell + Vector2i.DOWN * 3
    check(world._request_path_to_cell(target), "un tap planifie un trajet sur la carte")
    await create_timer(world.STEP_DURATION * 4.0).timeout
    check(world.hero_cell == target, "le héros atteint la destination demandée")
    var stopped: Vector2i = world.hero_cell
    await create_timer(0.35).timeout
    check(world.hero_cell == stopped, "le héros s'arrête au relâchement")

    # Progression : une victoire fait monter de niveau et restaure les PV.
    world.state = 1
    world._on_battle_finished({"won": true, "hp": 12, "xp": 10})
    check(world.wins == 1, "victoire enregistrée")
    check(world.level == 2, "montée de niveau après 10 XP")
    check(world.hp == world._max_hp(), "PV restaurés après la montée")

    # Défaite : retour au camp avec les PV pleins.
    world.hero_cell = Vector2i(20, 20)
    world.hp = 5
    world.state = 1
    world._on_battle_finished({"won": false, "lost": true, "hp": 0})
    check(world.hero_cell == Vector2i(9, 11), "défaite : retour au camp")
    check(world.hp == world._max_hp(), "défaite : PV restaurés")

    world.wins = 0
    world.level = 1
    world.xp = 0
    world.xp_needed = 10
    world.hp = world._max_hp()

    world._start_battle()
    await process_frame
    check(world.state == 1, "état combat")
    check(world.battle != null, "écran de combat instancié")
    check(world.battle != null and world.battle.get_parent() is CanvasLayer, "combat dans un calque dédié")
    if world.battle != null:
        world.battle.model.foe_hp = 1
        world.battle._on_attack()
        await create_timer(2.6).timeout
    check(world.state == 0, "retour sur la carte après victoire")
    check(world.wins == 1, "victoire comptée")
    check(world.battle == null, "écran de combat libéré")

    world.wins = 6
    world._show_ending()
    check(world.state == 2, "épilogue affiché")
    check(world.ending != null, "panneau de fin présent")
    world._restart()
    check(world.state == world.State.CINEMATIC and world.wins == 0, "rejouer relance le tutoriel avec zéro victoire")
    check(world.hero_cell == Vector2i(9, 9), "héros ramené au départ")
    check(world.hp == 24, "Kael est de nouveau blessé au réveil")

    world.queue_free()
    await process_frame

    if failures == 0:
        print("UI SMOKE: PASS (%d vérifications)" % checks)
    else:
        printerr("UI SMOKE: FAIL (%d échec(s) / %d vérifications)" % [failures, checks])
    quit(0 if failures == 0 else 1)
