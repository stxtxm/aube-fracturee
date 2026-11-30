extends SceneTree

# Parcours de jeu headless : déplacement, combat, épilogue, redémarrage.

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


func _run() -> void:
    var world = MainScene.instantiate()
    root.add_child(world)
    await process_frame
    await process_frame

    var start: Vector2i = world.hero_cell
    world.held_dir = Vector2i.DOWN
    await create_timer(0.45).timeout
    world.held_dir = Vector2i.ZERO
    check(world.hero_cell.y > start.y, "le héros avance en bas")
    var stopped: Vector2i = world.hero_cell
    await create_timer(0.35).timeout
    check(world.hero_cell == stopped, "le héros s'arrête au relâchement")

    # Progression : une victoire fait monter de niveau et restaure les PV.
    world.state = 1
    world._on_battle_finished({"won": true, "hp": 12, "xp": 10})
    check(world.wins == 1, "victoire enregistrée")
    check(world.level == 2, "montée de niveau après 10 XP")
    check(world.hp == world._max_hp(), "PV restaurés après la montée")

    # Défaite : retour au village avec les PV pleins.
    world.hero_cell = Vector2i(20, 20)
    world.hp = 5
    world.state = 1
    world._on_battle_finished({"won": false, "lost": true, "hp": 0})
    check(world.hero_cell == Vector2i(9, 9), "défaite : retour au départ")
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
    check(world.state == 0 and world.wins == 0, "partie réinitialisée")
    check(world.hero_cell == Vector2i(9, 9), "héros ramené au départ")

    world.queue_free()
    await process_frame

    if failures == 0:
        print("UI SMOKE: PASS (%d vérifications)" % checks)
    else:
        printerr("UI SMOKE: FAIL (%d échec(s) / %d vérifications)" % [failures, checks])
    quit(0 if failures == 0 else 1)
