extends SceneTree

# Tests headless : modèle de combat, carte et construction des écrans.

const Model = preload("res://scripts/battle_model.gd")
const MapView = preload("res://scripts/map_view.gd")
const UpdateService = preload("res://scripts/update_service.gd")
const UpdatePanel = preload("res://scripts/update_panel.gd")
const BootScript = preload("res://scripts/boot.gd")
const SaveStore = preload("res://scripts/save_store.gd")
const MainScene = preload("res://scenes/Main.tscn")
const BootScene = preload("res://scenes/Boot.tscn")
const BattleScene = preload("res://scenes/Battle.tscn")

var failures := 0
var checks := 0


func _initialize() -> void:
    _run.call_deferred()


func _run() -> void:
    _test_battle_model()
    _test_save_store()
    _test_updater()
    await _test_world()
    await _test_battle_scene()
    if failures == 0:
        print("TESTS: PASS (%d vérifications)" % checks)
    else:
        printerr("TESTS: FAIL (%d échec(s) / %d vérifications)" % [failures, checks])
    quit(0 if failures == 0 else 1)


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


func _test_battle_model() -> void:
    var battle = Model.new({
        "hero_name": "Kael",
        "level": 2,
        "hp": 20,
        "max_hp": 42,
        "atk": 12,
        "defense": 3,
        "tier": 2,
        "foe_name": "Loup cendré",
        "foe_kind": "loup",
        "seed": 4242,
    })
    check(battle.foe_max_hp == 52, "les ennemis ont davantage de PV")
    check(battle.foe_atk == 10 and battle.foe_def == 3, "attaque et défense ennemies adaptées au palier")
    check(battle.heals_left == 2, "les combats donnent deux soins")
    check(battle.hero_hp == 20, "PV du héros repris de la carte")

    var before: int = battle.foe_hp
    var attack: Dictionary = battle.player_attack()
    check(battle.foe_hp < before, "une attaque retire des PV")
    check(int(attack.damage) >= 1, "les dégâts sont au moins de 1")
    check(bool(attack.dead) == (battle.foe_hp <= 0), "l'état mort suit les PV")

    var heal: Dictionary = battle.player_heal()
    check(bool(heal.ok), "le soin est utilisable")
    check(battle.heals_left == 1, "le soin est consommé")
    check(battle.hero_hp <= battle.hero_max_hp, "le soin ne dépasse pas les PV max")

    battle.heals_left = 0
    var empty_heal: Dictionary = battle.player_heal()
    check(not bool(empty_heal.ok), "plus de soin quand la réserve est vide")

    var hp_before: int = battle.hero_hp
    battle.foe_attack()
    check(battle.hero_hp < hp_before, "l'ennemi riposte")

    var weak = Model.new({"atk": 1, "tier": 3, "seed": 7})
    var weak_hit: Dictionary = weak.player_attack()
    check(int(weak_hit.damage) >= 1, "dégâts minimum garantis")
    var guard := 0
    while weak.foe_hp > 0 and guard < 60:
        weak.player_attack()
        guard += 1
    check(weak.foe_hp == 0, "l'ennemi peut être vaincu")

    var flee = Model.new({"seed": 99})
    var flee_result: Dictionary = flee.try_flee()
    check(flee_result.has("ok"), "la fuite renvoie un résultat")
    check(battle.xp_reward() == 10, "récompense d'XP ralentie selon le palier")
    var early_foe = Model.new({"tier": 1, "seed": 12})
    early_foe.player_attack()
    early_foe.player_attack()
    check(early_foe.foe_hp > 0 and early_foe.foe_atk == 8, "le premier monstre résiste aux premières attaques et riposte")


func _test_save_store() -> void:
    const path := "user://run-save-store-test.json"
    if FileAccess.file_exists(path):
        DirAccess.remove_absolute(ProjectSettings.globalize_path(path))
    var first := {
        "format_version": SaveStore.FORMAT_VERSION,
        "level": 1,
        "xp": 2,
        "wins": 1,
        "hp": 30,
        "hero_x": 9,
        "hero_y": 9,
        "signal_sent": false,
    }
    check(SaveStore.write_data(path, first), "la stèle écrit une sauvegarde")
    var replacement := first.duplicate()
    replacement["level"] = 2
    replacement["wins"] = 3
    replacement["gold"] = 42
    replacement["heals"] = 1
    replacement["equipment"] = ["bronze_blade"]
    check(SaveStore.write_data(path, replacement), "une sauvegarde remplace l'emplacement unique")
    var loaded := SaveStore.read_data(path)
    check(int(loaded.get("level", 0)) == 2 and int(loaded.get("wins", 0)) == 3, "la dernière sauvegarde est récupérée")
    check(int(loaded.get("gold", 0)) == 42 and loaded.get("heals", 0) == 1 and loaded.get("equipment", []).has("bronze_blade"), "or, soins et équipement sont enregistrés")
    var invalid := replacement.duplicate()
    invalid["format_version"] = 1.5
    check(not SaveStore.is_valid(invalid), "une version fractionnaire est rejetée")
    invalid = replacement.duplicate()
    invalid["heals"] = 3
    check(not SaveStore.is_valid(invalid), "une réserve de soins hors limites est rejetée")
    check(SaveStore.read_data("user://missing-save-test.json").is_empty(), "une partie sans sauvegarde démarre normalement")
    DirAccess.remove_absolute(ProjectSettings.globalize_path(path))


func _test_world() -> void:
    var world = MainScene.instantiate()
    world.save_path = "user://run-world-save-test.json"
    root.add_child(world)
    await process_frame
    await process_frame
    check(world.intro._pages.size() >= 3, "l'intro découpe l'apprentissage en trois pages")
    check(world.intro._pages[1]["line"].contains("stèle"), "la stèle et la sauvegarde sont expliquées")
    check(world.intro._pages[2]["line"].contains("herbes hautes"), "les hautes herbes sont indiquées")
    await _finish_dialogue(world.intro)

    check(world.grass_guide != null and world.grass_guide.visible, "un repère doré guide vers les hautes herbes")
    check(world._guide_has_target, "le repère a une cible accessible")
    var guide_target: Dictionary = world._nearest_tall_grass()
    check(not guide_target.is_empty() and world._is_tall_grass(guide_target["cell"]), "le repère pointe une case d'herbes hautes")
    check(not world._first_encounter_done, "le premier combat reste à déclencher")

    check(world.map_width == 48 and world.map_height == 36, "carte 48x36")
    check(world.hero != null, "héros présent")
    check(world.hp == world._max_hp(), "la barre de vie démarre pleine")
    check(world.ENCOUNTER_CHANCE == 0.12, "fréquence des rencontres aléatoires réduite")
    check(world.xp_needed == 24 and world._xp_required_for_level(2) == 42, "la courbe d'expérience ralentit les niveaux")
    check(world.hp_bar != null, "HUD présent")
    check(world.tile_at(Vector2i(0, 0)) == MapView.Tile.WATER, "océan en bordure de carte")
    check(world.tile_at(Vector2i(9, 9)) == MapView.Tile.PATH, "départ sur le chemin")
    check(not world._is_walkable(world.SHOP_CELL), "l'étal bloque une case de déplacement")
    check(world._is_walkable(Vector2i(9, 10)), "chemin praticable")
    check(not world._is_walkable(Vector2i(0, 10)), "océan infranchissable")

    var tall := 0
    var ocean_border := true
    for y in world.map_height:
        for x in world.map_width:
            var tile: int = world.tile_at(Vector2i(x, y))
            if tile == MapView.Tile.TALL:
                tall += 1
            if x == 0 or y == 0 or x == world.map_width - 1 or y == world.map_height - 1:
                ocean_border = ocean_border and tile == MapView.Tile.WATER
    check(tall >= 80, "assez d'herbes hautes (%d)" % tall)
    check(ocean_border, "l'océan entoure l'île")
    check(world.tile_at(Vector2i(38, 8)) == MapView.Tile.WATER, "bassin à l'intérieur de l'île")

    world.hero_cell = Vector2i(2, 5)
    world.hero.position = world._cell_center(world.hero_cell)
    world._try_step(Vector2i.LEFT)
    check(world.hero_cell == Vector2i(2, 5), "impossible de traverser l'océan")
    for i in 6:
        world._try_step(Vector2i.LEFT)
        await create_timer(0.17).timeout
    var hero_pos: Vector2 = world.hero.position
    var center: Vector2 = world._cell_center(world.hero_cell)
    var drift: float = hero_pos.distance_to(center)
    check(drift < 1.0, "le héros reste aligné après un mur (%.2f px)" % drift)

    world.hero_cell = Vector2i(9, 8)
    world.hero.position = world._cell_center(world.hero_cell)
    world._try_step(Vector2i.DOWN)
    check(world.hero_cell == Vector2i(9, 9), "un pas met à jour la case")
    await create_timer(0.25).timeout
    check(not world.moving, "le pas se termine")

    # Tap-to-move follows walkable cells without drawing the route on the map.
    world._build_touch_controls(true)
    check(world.touch_hint != null and world.touch_hint.text.contains("Touchez"), "aide tactile au déplacement affichée")
    check(world.touch_layer.get_node_or_null("AnalogStick") == null, "aucun joystick n'est affiché")
    var detour_target := Vector2i(22, 9)
    check(world._request_path_to_cell(detour_target), "le chemin contourne les obstacles")
    check(world._tap_path.size() > absi(detour_target.x - world.hero_cell.x), "l'itinéraire évite le mur au lieu de le traverser")
    world._clear_tap_navigation()
    var tap_target := Vector2i(6, 9)
    var screen_target: Vector2 = world.get_global_transform_with_canvas() * world._cell_center(tap_target)
    var screen_tap := InputEventScreenTouch.new()
    screen_tap.pressed = true
    screen_tap.position = screen_target
    world._unhandled_input(screen_tap)
    check(world._tap_navigation_active, "un toucher définit une destination")
    check(world._tap_path.size() == 3 and not world._tap_path.has(world.SHOP_CELL), "le cheminement tactile reste direct autour de l'étal")
    check(world.get_node_or_null("TapPath") == null, "aucune ligne de trajet affichée sur la carte")
    check(world._tap_target_marker.visible, "marqueur de destination visible")
    await create_timer(world.STEP_DURATION * 10.0).timeout
    check(world.hero_cell == tap_target and not world._tap_navigation_active, "Kael suit le chemin jusqu'à la destination puis s'arrête")
    check(not world._request_path_to_cell(Vector2i(0, 10)), "une destination dans l'eau est refusée")
    check(not world._tap_target_marker.visible, "destination invalide annule l'itinéraire")

    # Couches TileMapLayer et sprite héros 8 frames
    check(world.map_view.get_node_or_null("GroundLayer") is TileMapLayer, "GroundLayer TileMapLayer présent")
    check(world.map_view.get_node_or_null("WaterLayer") is TileMapLayer, "WaterLayer TileMapLayer présent")
    check(world.map_view.get_node_or_null("TreeTopLayer") is TileMapLayer, "TreeTopLayer TileMapLayer présent")
    check(not world.map_view.get_node("GroundLayer").collision_enabled, "collision TileMapLayer désactivée pour perf")
    check(world.hero.sprite.hframes == 8 and world.hero.sprite.vframes == 4, "spritesheet héros 8x4 chargée")
    check(world._biome_at(Vector2i(38, 8)) == "shore", "biome rivage détecté près de l'eau")
    check(world._biome_at(Vector2i(9, 9)) == "meadow", "biome prairie détecté au départ")
    check(world.update_service != null and world.update_service.http.use_threads, "HTTPRequest updater multithreadé")
    check(world.version_label != null, "badge de version présent dans le HUD")

    world.queue_free()
    await process_frame

    # Une défaite sans sauvegarde ne doit plus infliger de rejouer toute l'intro.
    const fresh_path := "user://run-world-nosave-test.json"
    if FileAccess.file_exists(fresh_path):
        DirAccess.remove_absolute(ProjectSettings.globalize_path(fresh_path))
    var fresh = MainScene.instantiate()
    fresh.save_path = fresh_path
    root.add_child(fresh)
    await process_frame
    await process_frame
    await _finish_dialogue(fresh.intro)
    fresh.state = fresh.State.BATTLE
    fresh._on_battle_finished({"won": false, "lost": true, "hp": 0})
    check(fresh.state == fresh.State.EXPLORE, "une défaite sans sauvegarde rend immédiatement la main")
    check(fresh.intro.phase == fresh.intro.Phase.COMPLETE and not fresh.intro._scene.visible, "une défaite sans sauvegarde ne rejoue pas l'intro")
    check(fresh.hero_cell == fresh.START_CELL and fresh.hp == fresh._max_hp(), "une défaite sans sauvegarde ramène Kael au rivage")
    check(not fresh._first_encounter_done, "le combat tutoriel est de nouveau proposé après une remise à zéro")
    fresh.queue_free()
    await process_frame
    if FileAccess.file_exists(fresh_path):
        DirAccess.remove_absolute(ProjectSettings.globalize_path(fresh_path))


func _test_updater() -> void:
    check(str(ProjectSettings.get_setting("application/run/main_scene", "")) == "res://scenes/Boot.tscn", "Boot.tscn défini comme scène principale")
    check(BootScript.MAIN_SCENE_PATH == "res://scenes/Main.tscn", "Boot charge directement le jeu et son intro de naufrage")
    check(BootScene != null, "Boot.tscn préchargeable sans erreur")
    var boot := root.get_node_or_null("UpdateBootstrap")
    check(boot != null and boot.has_method("ensure_pack_applied"), "autoload UpdateBootstrap prêt")
    var parsed := UpdateService.parse_manifest('{"build": 42, "version": "0.8.1", "engine": "4.7.2", "apk_url": "https://github.com/stxtxm/aube-fracturee/releases/latest/download/aube-fracturee.apk", "apk_size": 123, "apk_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "pck_url": "https://example.com/a.pck", "pck_size": 100}')
    check(int(parsed.get("build", 0)) == 42 and str(parsed.get("version", "")) == "0.8.1", "manifeste MAJ parsé")
    check(str(parsed.get("apk_sha256", "")).length() == 64, "empreinte APK lue depuis le manifeste")
    check(UpdateService._is_sha256(str(parsed.get("apk_sha256", ""))) and not UpdateService._is_sha256("not-a-hash"), "empreinte APK validée avant installation")
    check(UpdateService.is_newer(42, 41) and not UpdateService.is_newer(42, 42), "comparaison build MAJ")
    check(not UpdateService.pck_compatible_for_platform(parsed, true), "Android exige l'APK complet pour appliquer tous les changements")
    check(UpdateService.pck_compatible_for_platform(parsed, false), "les autres plateformes gardent la mise à jour PCK")
    var apk_service := UpdateService.new()
    var rejected_urls: Array[String] = []
    apk_service.download_finished.connect(func(ok: bool, message: String) -> void:
        if not ok:
            rejected_urls.append(message)
    )
    var untrusted_apk := parsed.duplicate(true)
    untrusted_apk["apk_url"] = "https://example.com/untrusted.apk"
    apk_service.download_apk(untrusted_apk)
    check(not rejected_urls.is_empty(), "téléchargement APK refusé hors du dépôt officiel")
    apk_service.free()
    var panel := UpdatePanel.new()
    root.add_child(panel)
    panel.show_available(parsed, "Build 41", false)
    check(panel.primary_button.visible == OS.has_feature("android"), "bouton APK affiché seulement sur Android")
    panel.show_apk_downloading(parsed)
    check(panel.state == "apk_downloading" and panel.progress.visible, "progression du téléchargement APK affichée")
    panel.show_apk_install_status("APK vérifié.")
    check(panel.state == "apk_ready" and panel.primary_button.text == "INSTALLER L'APK", "installation déclenchée depuis le panneau")
    panel.queue_free()


func _test_battle_scene() -> void:
    var battle = BattleScene.instantiate()
    root.add_child(battle)
    await process_frame
    battle.setup({
        "level": 3,
        "hp": 40,
        "max_hp": 48,
        "atk": 15,
        "defense": 5,
        "tier": 3,
        "foe_name": "Spectre d'aube",
        "foe_kind": "spectre",
        "seed": 123,
    })
    await process_frame
    check(battle.model != null, "modèle de combat créé")
    check(battle._foe_name.text == "Spectre d'aube", "nom de l'ennemi affiché")
    check(battle._foe_bar.max_value == 60.0, "barre de PV ennemie configurée")
    check(battle._hero_bar.value == 40.0, "barre de PV du héros configurée")
    check(not battle._attack_button.disabled, "boutons actifs au départ")
    check(battle._message.text.length() > 0, "message d'introduction")
    check(battle._hero_sprite != null and battle._hero_sprite.texture != null, "sprite combat héros chargé")
    check(battle._foe_sprite != null and battle._foe_sprite.texture != null, "sprite combat ennemi chargé")
    battle.model.heals_left = 0
    battle._set_buttons(true)
    check(battle._heal_button.disabled, "le soin est désactivé quand la réserve est vide")
    battle.model.heals_left = 2
    battle.model.hero_hp = battle.model.hero_max_hp
    battle._set_buttons(true)
    check(battle._heal_button.disabled, "le soin est désactivé à PV pleins")
    battle.model.hero_hp = battle.model.hero_max_hp - 5
    battle._set_buttons(true)
    check(not battle._heal_button.disabled, "le soin redevient disponible après des dégâts")
    battle.setup({"biome": "shore", "foe_kind": "golem", "foe_name": "Golem sylvestre", "tier": 3, "seed": 5})
    check(battle._bg_rect.texture != null and battle._foe_sprite.texture != null, "décor rivage et sprite golem chargés")
    battle.setup({
        "biome": "meadow",
        "foe_kind": "gobelin",
        "foe_name": "Gobelin mousse",
        "tier": 1,
        "foe_max_hp": 36,
        "tutorial": true,
        "seed": 8,
    })
    check(battle._tutorial and battle._message.text.contains("Attaque"), "le premier combat affiche un conseil")
    check(battle.model.foe_max_hp == 36, "le premier ennemi est plus rapide à vaincre")
    battle.queue_free()
    await process_frame
