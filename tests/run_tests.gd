extends SceneTree

# Tests headless : modèle de combat, carte et construction des écrans.

const Model = preload("res://scripts/battle_model.gd")
const MapView = preload("res://scripts/map_view.gd")
const UpdateService = preload("res://scripts/update_service.gd")
const UpdatePanel = preload("res://scripts/update_panel.gd")
const BootScript = preload("res://scripts/boot.gd")
const MainScene = preload("res://scenes/Main.tscn")
const BootScene = preload("res://scenes/Boot.tscn")
const BattleScene = preload("res://scenes/Battle.tscn")

var failures := 0
var checks := 0


func _initialize() -> void:
    _run.call_deferred()


func _run() -> void:
    _test_battle_model()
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
    check(battle.foe_max_hp == 38, "PV max de l'ennemi selon le palier")
    check(battle.hero_hp == 20, "PV du héros repris de la carte")

    var before: int = battle.foe_hp
    var attack: Dictionary = battle.player_attack()
    check(battle.foe_hp < before, "une attaque retire des PV")
    check(int(attack.damage) >= 1, "les dégâts sont au moins de 1")
    check(bool(attack.dead) == (battle.foe_hp <= 0), "l'état mort suit les PV")

    var heal: Dictionary = battle.player_heal()
    check(bool(heal.ok), "le soin est utilisable")
    check(battle.heals_left == 2, "le soin est consommé")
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
    check(battle.xp_reward() == 14, "récompense d'XP selon le palier")


func _test_world() -> void:
    var world = MainScene.instantiate()
    root.add_child(world)
    await process_frame
    await process_frame
    world.intro.advance()
    await create_timer(0.42).timeout

    check(world.map_width == 48 and world.map_height == 36, "carte 48x36")
    check(world.hero != null, "héros présent")
    check(world.hp_bar != null, "HUD présent")
    check(world.tile_at(Vector2i(0, 0)) == MapView.Tile.WATER, "océan en bordure de carte")
    check(world.tile_at(Vector2i(9, 9)) == MapView.Tile.PATH, "départ sur le chemin")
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

    # Updated for joystick: test touch controls are available
    world._build_touch_controls(true)
    check(world.joystick != null, "joystick tactile créé")
    check(world.joystick.base_radius > 0, "joystick a une base visible")
    check(world.joystick.has_signal("direction_changed"), "joystick expose direction_changed")

    world._on_joystick_direction_changed(Vector2i.LEFT)
    check(world.held_dir == Vector2i.LEFT, "direction joystick prise en compte")
    check(world.facing == Vector2i.LEFT, "facing mis à jour depuis le joystick")
    world._on_joystick_direction_changed(Vector2i.ZERO)
    check(world.held_dir == Vector2i.ZERO, "relâchement joystick réinitialisé")

    # Précision du joystick : deadzone, hystérésis angulaire et axe secondaire
    world.joystick.size = Vector2(176, 176)
    var jcenter: Vector2 = world.joystick._center()
    world.joystick._update_from_local(jcenter + Vector2(6, 0))
    check(world.joystick.direction == Vector2i.ZERO and world.joystick.strength == 0.0, "zone morte joystick respectée")
    world.joystick._update_from_local(jcenter + Vector2(45, 0))
    check(world.joystick.direction == Vector2i.RIGHT and world.joystick.strength > 0.5, "joystick pousse à droite")
    world.joystick._update_from_local(jcenter + Vector2(40, 42))
    check(world.joystick.direction == Vector2i.RIGHT, "hystérésis angulaire évite le zig-zag diagonal")
    world.joystick._update_from_local(jcenter + Vector2(18, 52))
    check(world.joystick.direction == Vector2i.DOWN, "virage net quand l'axe perpendiculaire domine")
    world.joystick._update_from_local(jcenter + Vector2(44, 24))
    world.joystick._update_from_local(jcenter + Vector2(44, 24))
    check(world.joystick.secondary_direction == Vector2i.DOWN or world.joystick.direction == Vector2i.DOWN, "axe secondaire détecté pour assistance de virage")
    world.joystick._release()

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


func _test_updater() -> void:
    check(str(ProjectSettings.get_setting("application/run/main_scene", "")) == "res://scenes/Boot.tscn", "Boot.tscn défini comme scène principale")
    check(BootScript.MAIN_SCENE_PATH == "res://scenes/Main.tscn", "Boot charge directement le jeu et son intro de naufrage")
    check(BootScene != null, "Boot.tscn préchargeable sans erreur")
    var boot := root.get_node_or_null("UpdateBootstrap")
    check(boot != null and boot.has_method("ensure_pack_applied"), "autoload UpdateBootstrap prêt")
    var parsed := UpdateService.parse_manifest('{"build": 42, "version": "0.8.1", "engine": "4.7.2", "pck_url": "https://example.com/a.pck", "pck_size": 100}')
    check(int(parsed.get("build", 0)) == 42 and str(parsed.get("version", "")) == "0.8.1", "manifeste MAJ parsé")
    check(UpdateService.is_newer(42, 41) and not UpdateService.is_newer(42, 42), "comparaison build MAJ")
    check(not UpdateService.pck_compatible_for_platform(parsed, true), "Android exige l'APK complet pour appliquer tous les changements")
    check(UpdateService.pck_compatible_for_platform(parsed, false), "les autres plateformes gardent la mise à jour PCK")
    var panel := UpdatePanel.new()
    root.add_child(panel)
    panel.show_available(parsed, "Build 41", false)
    check(panel.primary_button.visible and panel.primary_button.text == "TÉLÉCHARGER L'APK", "bouton APK affiché si PCK incompatible")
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
    check(battle._foe_bar.max_value == 47.0, "barre de PV ennemie configurée")
    check(battle._hero_bar.value == 40.0, "barre de PV du héros configurée")
    check(not battle._attack_button.disabled, "boutons actifs au départ")
    check(battle._message.text.length() > 0, "message d'introduction")
    check(battle._hero_sprite != null and battle._hero_sprite.texture != null, "sprite combat héros chargé")
    check(battle._foe_sprite != null and battle._foe_sprite.texture != null, "sprite combat ennemi chargé")
    battle.setup({"biome": "shore", "foe_kind": "golem", "foe_name": "Golem sylvestre", "tier": 3, "seed": 5})
    check(battle._bg_rect.texture != null and battle._foe_sprite.texture != null, "décor rivage et sprite golem chargés")
    battle.queue_free()
    await process_frame
