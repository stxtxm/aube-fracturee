extends SceneTree

# Parcours simple : une carte, rencontres aléatoires et objectif de six victoires.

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


func _finish_dialogue(intro) -> void:
    var steps := 0
    while intro._scene.visible and steps < 8:
        intro.advance()
        await create_timer(0.36).timeout
        steps += 1


func _run() -> void:
    var world = MainScene.instantiate()
    root.add_child(world)
    await process_frame
    await process_frame

    check(world.state == world.State.CINEMATIC, "l’introduction courte s’ouvre au naufrage")
    check(world.intro._line.text.contains("6 créatures"), "l’objectif est expliqué en une phrase")
    world._build_touch_controls(true)
    check(world.touch_hint.text.contains("Touchez"), "le déplacement tactile reste annoncé")
    check(world.touch_layer.get_node_or_null("AnalogStick") == null, "aucun joystick n’est réapparu")
    await _finish_dialogue(world.intro)
    check(world.state == world.State.EXPLORE, "le joueur reprend rapidement la main")
    check(world.intro.phase == world.intro.Phase.COMPLETE, "les rencontres aléatoires sont activées")
    check(world.intro._goal.text.contains("0/6"), "l’objectif affiche la progression")
    check(world.map_width == 48 and world.map_height == 36 and world.map_view.visible, "une seule carte reste active")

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

    var seed_value := 0
    while true:
        var probe := RandomNumberGenerator.new()
        probe.seed = seed_value
        if probe.randf() < world.ENCOUNTER_CHANCE:
            break
        seed_value += 1
    world.rng.seed = seed_value
    world.hero_cell = start_cell
    world.hero.position = world._cell_center(start_cell)
    world._try_step(direction)
    await create_timer(world.STEP_DURATION + 0.1).timeout
    check(world.hero_cell == grass_cell, "Kael peut entrer dans les herbes")
    check(world.state == world.State.BATTLE, "une rencontre aléatoire démarre dans les herbes")
    check(world.battle != null and ["Gobelin mousse", "Slime d'ambre"].has(world.battle.model.foe_name), "les rencontres du début sont des combats ordinaires")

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

    world.queue_free()
    await process_frame
    if failures == 0:
        print("UI SMOKE: PASS (%d vérifications)" % checks)
    else:
        printerr("UI SMOKE: FAIL (%d échec(s) / %d vérifications)" % [failures, checks])
    quit(0 if failures == 0 else 1)
