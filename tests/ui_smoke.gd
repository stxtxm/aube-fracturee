extends SceneTree

var failures := 0
var checks := 0
var screen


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
    var packed = load("res://scenes/Main.tscn")
    screen = packed.instantiate()
    root.add_child(screen)
    await process_frame
    await process_frame
    await create_timer(0.2).timeout

    check(screen.intro_overlay.visible, "l'intro est affichée au lancement")
    check(screen.menu_state == "waiting", "le menu attend le début du combat")
    screen.intro_button.pressed.emit()
    await create_timer(0.15).timeout
    check(not screen.intro_overlay.visible, "l'intro se ferme au clic sur Jouer")
    check(screen.menu_state == "commands", "le menu de commandes apparaît")
    check(screen.model.current().id == "borin", "Borin est le premier à jouer")

    var viewport_rect: Rect2 = screen.get_viewport_rect()
    check(viewport_rect.encloses(screen.command_panel.get_global_rect()), "le panneau de commandes tient dans l'écran")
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
    await create_timer(3.6).timeout
    check(wraith.hp < hp_before, "la carte du spectre encaisse l'attaque")
    check(screen.model.current().id == "lyra", "l'IA ennemie a joué et le tour revient à Lyra")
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
    await create_timer(1.6).timeout
    check(screen.model.status == "victory", "la victoire est détectée par l'écran")
    check(screen.result_overlay.visible, "l'overlay de résultat s'affiche")
    check(screen.result_title.text == "VICTOIRE", "le titre de victoire est correct")
    check(screen.result_rewards.visible, "les récompenses sont affichées")

    screen.result_button.pressed.emit()
    await create_timer(0.4).timeout
    check(not screen.result_overlay.visible, "l'overlay se ferme au rejeu")
    check(screen.model.status == "playing", "un nouveau combat démarre")
    check(screen.model.enemies[0].hp == 72, "les gardiens sont restaurés")
    check(screen.menu_state == "commands", "les commandes du nouveau combat sont prêtes")

    screen.queue_free()
    await process_frame

    if failures == 0:
        print("UI TESTS: PASS (%d vérifications)" % checks)
    else:
        printerr("UI TESTS: FAIL (%d échec(s) / %d vérifications)" % [failures, checks])
    quit(0 if failures == 0 else 1)
