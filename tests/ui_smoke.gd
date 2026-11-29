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


func _test_overworld() -> void:
    var world = load("res://scenes/Main.tscn").instantiate()
    root.add_child(world)
    await process_frame
    await process_frame
    await create_timer(0.2).timeout

    check(world.get("intro_overlay") != null, "la carte charge son script")
    if world.get("intro_overlay") == null:
        world.queue_free()
        await process_frame
        return

    check(world.intro_overlay.visible, "la carte s'ouvre sur le prologue")
    check(world.hero != null, "le héros est présent sur la carte")
    check(world.battle == null, "aucun combat au lancement")
    check(world.grid_pos == Vector2i(12, 22), "le héros démarre au bord du chemin")

    world.start_button.pressed.emit()
    await create_timer(0.5).timeout
    check(not world.intro_overlay.visible, "le prologue se referme sur Partir")

    check(world.update_button != null, "le bouton MAJ est présent")
    check(world.update_panel != null, "le panneau MAJ est instancié")
    check(not world.update_panel.is_open(), "le panneau MAJ est fermé au lancement")
    check("BUILD" in world.build_label.text, "le build installé est affiché")

    world.update_panel.show_available({
        "build": 99,
        "sha": "abcdef1",
        "message": "Test de mise à jour.",
        "engine": "4.7.2",
        "pck_url": "https://example.com/aube.pck",
        "pck_sha256": "abc",
        "pck_size": 6291456,
        "apk_url": "https://example.com/aube.apk",
    }, "INSTALLÉ · BUILD 0 · DEV", true)
    await process_frame
    check(world.update_panel.is_open(), "le panneau MAJ s'ouvre")
    check("99" in world.update_panel.title.text, "le build distant est affiché")
    var viewport_rect: Rect2 = world.get_viewport_rect()
    check(viewport_rect.encloses(world.update_panel.panel.get_global_rect()), "le panneau MAJ tient dans l'écran")
    world.update_panel.close_panel()
    await process_frame
    check(not world.update_panel.is_open(), "le panneau MAJ se ferme")

    var start: Vector2i = world.grid_pos
    world.try_step(Vector2i(0, -1))
    await create_timer(0.4).timeout
    check(world.grid_pos == start + Vector2i(0, -1), "le héros avance d'une case")
    check(world.hero.position == world._cell_center(world.grid_pos), "le sprite suit la case")

    # Contact avec le spectre posté en (24, 21).
    world.grid_pos = Vector2i(23, 21)
    world.hero.position = world._cell_center(world.grid_pos)
    world.try_step(Vector2i(1, 0))
    await create_timer(0.4).timeout
    check(world.battle != null, "toucher un gardien lance le combat")
    check(world.battle.model.party.size() == 1, "un seul personnage joue")
    check(world.battle.model.enemies.size() == 1, "un seul gardien en face")
    check(world.battle.model.enemies[0].id == "wraith", "le gardien touché est le spectre")
    check(not world.battle.intro_overlay.visible, "pas de prologue répété avant le combat")
    check(world.battle.menu_state == "commands", "le menu de combat est prêt")

    var enemy = world.battle.model.enemies[0]
    enemy.hp = 5
    world.battle._on_attack_pressed()
    await create_timer(0.1).timeout
    world.battle.enemy_cards[enemy].pressed.emit()

    var waited := 0.0
    while not world.battle.result_overlay.visible and waited < 10.0:
        await create_timer(0.2).timeout
        waited += 0.2
    check(world.battle.result_overlay.visible, "la victoire s'affiche")
    check("CARTE" in world.battle.result_button.text, "le bouton ramène à la carte")

    world.battle.result_button.pressed.emit()
    await create_timer(0.5).timeout
    check(world.battle == null, "le combat se referme sur la carte")
    check(not bool(world.enemies[0].alive), "le gardien vaincu disparaît de la carte")
    check(world.status_label.text == "GARDIENS 2 / 3", "le compteur de gardiens se met à jour")

    # Le sanctuaire reste fermé tant que les gardiens veillent.
    world.grid_pos = Vector2i(12, 6)
    world.hero.position = world._cell_center(world.grid_pos)
    world.try_step(Vector2i(0, -1))
    await create_timer(0.4).timeout
    check(world.grid_pos == Vector2i(12, 6), "le sanctuaire reste fermé avant la victoire")
    check(not world.shrine_open, "le cristal n'est pas encore ouvert")

    # Les trois gardiens tombés ouvrent le sanctuaire et l'épilogue.
    for entry in world.enemies:
        entry.alive = false
    world._refresh_status()
    await process_frame
    check(world.shrine_open, "le sanctuaire s'ouvre quand tous les gardiens tombent")
    world.try_step(Vector2i(0, -1))
    await create_timer(0.6).timeout
    check(world.ending_overlay.visible, "l'épilogue s'affiche au sanctuaire")
    check("AUBE" in world.ending_title.text, "le titre de l'épilogue est affiché")

    world.ending_replay_button.pressed.emit()
    await create_timer(0.3).timeout
    check(not world.ending_overlay.visible, "l'épilogue se referme sur Rejouer")
    check(world.grid_pos == Vector2i(12, 22), "le héros repart du chemin")
    check(not world.shrine_open, "le sanctuaire se referme pour la nouvelle partie")
    var restored := true
    for entry in world.enemies:
        restored = restored and bool(entry.alive)
    check(restored, "les trois gardiens reviennent")
    check(world.status_label.text == "GARDIENS 3 / 3", "le compteur repart à trois")

    world.queue_free()
    await process_frame


func _test_battle() -> void:
    var screen = load("res://scenes/Battle.tscn").instantiate()
    root.add_child(screen)
    await process_frame
    await process_frame
    await create_timer(0.2).timeout

    check(screen.intro_overlay.visible, "l'intro est affichée au lancement")
    check(screen.menu_state == "waiting", "le menu attend le début du combat")
    screen.intro_button.pressed.emit()
    await create_timer(0.15).timeout
    check(not screen.intro_overlay.visible, "l'intro se ferme au clic")
    check(screen.menu_state == "commands", "le menu de commandes apparaît")
    check(screen.model.party.size() == 1, "un seul héros dans l'équipe")
    check(screen.model.current().id == "kael", "Kael est le premier à jouer")

    var viewport_rect: Rect2 = screen.get_viewport_rect()
    check(
        viewport_rect.encloses(screen.command_panel.get_global_rect()),
        "le panneau de commandes tient dans l'écran"
    )
    for unit in screen.model.party:
        check(viewport_rect.encloses(screen.hero_cards[unit].get_global_rect()), "carte héros dans l'écran")
    for unit in screen.model.enemies:
        check(viewport_rect.encloses(screen.enemy_cards[unit].get_global_rect()), "carte gardien dans l'écran")

    var wraith = screen.model.enemies[0]
    var hp_before: int = wraith.hp
    screen._on_attack_pressed()
    await create_timer(0.1).timeout
    check(screen.menu_state == "target_enemy", "l'attaque ouvre le ciblage")
    screen.enemy_cards[wraith].pressed.emit()

    var waited := 0.0
    while waited < 25.0:
        var actor = screen.model.current()
        if actor != null and actor.id == "kael" and screen.menu_state == "commands":
            break
        await create_timer(0.25).timeout
        waited += 0.25
    check(wraith.hp < hp_before, "la carte du spectre encaisse l'attaque")
    check(screen.model.current().id == "kael", "le tour revient à Kael après l'IA")
    check(screen.menu_state == "commands", "les commandes sont revenues")

    screen._open_help()
    await create_timer(0.15).timeout
    check(screen.help_overlay.visible, "l'aide s'ouvre")
    screen._close_help()
    await create_timer(0.15).timeout
    check(not screen.help_overlay.visible, "l'aide se ferme")
    check(screen.menu_state == "commands", "les commandes reviennent après l'aide")

    for enemy in screen.model.enemies:
        enemy.hp = 0
    wraith.hp = 1
    screen._on_attack_pressed()
    await create_timer(0.1).timeout
    screen.enemy_cards[wraith].pressed.emit()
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
