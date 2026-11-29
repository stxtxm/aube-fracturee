extends SceneTree

const BattleModel = preload("res://scripts/battle_model.gd")
const UpdateService = preload("res://scripts/update_service.gd")

var failures := 0
var checks := 0


class FakeRng extends RefCounted:
    var floats: Array
    var ints: Array

    func _init(float_values: Array = [], int_values: Array = []) -> void:
        floats = float_values.duplicate()
        ints = int_values.duplicate()

    func randf() -> float:
        if floats.is_empty():
            return 0.5
        return float(floats.pop_front())

    func randf_range(_from: float, _to: float) -> float:
        return 1.0

    func randi_range(from: int, _to: int) -> int:
        if ints.is_empty():
            return from
        return int(ints.pop_front())


func _initialize() -> void:
    _test_initial_state()
    _test_encounter_selection()
    _test_attack_and_turn_advance()
    _test_damage_floor_guard_and_crit()
    _test_defend()
    _test_heal_skill()
    _test_aoe_skill()
    _test_item()
    _test_insufficient_mp()
    _test_victory()
    _test_defeat()
    _test_enemy_action()
    _test_flee()
    _test_dead_unit_skipped()
    _test_round_rollover()
    _test_update_checker()
    _test_android_export_preset()

    if failures == 0:
        print("MODEL TESTS: PASS (%d vérifications)" % checks)
    else:
        printerr("MODEL TESTS: FAIL (%d échec(s) / %d vérifications)" % [failures, checks])
    quit(0 if failures == 0 else 1)


func _make_model(float_values: Array = [], int_values: Array = []):
    return BattleModel.new(1, FakeRng.new(float_values, int_values))


func check(condition: bool, label: String) -> void:
    checks += 1
    if condition:
        print("  ok  ", label)
    else:
        failures += 1
        printerr("  FAIL ", label)


func _test_initial_state() -> void:
    var model = _make_model()
    check(model.party.size() == 1, "un seul héros dans l'équipe")
    check(model.party[0].id == "kael", "Kael est le personnage joué")
    check(model.enemies.size() == 3, "trois gardiens en face")
    check(model.status == "playing", "le combat démarre")
    check(model.current().id == "kael", "Kael agit en premier (vitesse 15)")
    check(model.order[0].speed >= model.order[1].speed, "ordre décroissant par vitesse")
    check(model.inventory[0].count == 3, "trois potions au départ")


func _test_encounter_selection() -> void:
    var solo = BattleModel.new(1, FakeRng.new(), ["wraith"])
    check(solo.enemies.size() == 1, "une embuscade ne garde qu'un ennemi")
    check(solo.enemies[0].id == "wraith", "l'ennemi demandé est le spectre")

    var full = BattleModel.new(1, FakeRng.new())
    check(full.enemies.size() == 3, "sans filtre, les trois gardiens sont présents")


func _test_attack_and_turn_advance() -> void:
    var model = _make_model([0.9])
    var actor = model.current()
    var target = model.enemies[0]
    var before = target.hp
    var result = model.player_attack(target)
    check(result.ok, "attaque acceptée")
    check(target.hp < before, "la cible perd des PV")
    check(int(result.hits[0].amount) >= 10, "dégâts cohérents")
    check(model.current() != actor, "le tour passe à l'unité suivante")


func _test_damage_floor_guard_and_crit() -> void:
    var model = _make_model([0.9])
    var kael = model.party[0]
    var wraith = model.enemies[0]
    var normal = model._compute_damage(kael, wraith, 1.0).amount
    wraith.guarding = true
    var guarded = model._compute_damage(kael, wraith, 1.0).amount
    check(guarded < normal, "la garde réduit les dégâts")
    wraith.guarding = false
    var tiny = model._compute_damage(kael, wraith, 0.0).amount
    check(tiny == 1, "les dégâts ne descendent jamais sous 1")

    var crit_model = _make_model([0.0])
    var crit = crit_model._compute_damage(kael, wraith, 1.0)
    check(crit.crit, "un jet bas déclenche un critique")
    check(crit.amount > normal, "le critique inflige plus de dégâts")


func _test_defend() -> void:
    var model = _make_model()
    var actor = model.current()
    actor.mp = 10
    var result = model.player_defend()
    check(result.ok, "défense acceptée")
    check(actor.guarding, "le héros est en garde")
    check(actor.mp == 15, "la garde rend 5 MP")
    check(model.current() != actor, "la défense consomme le tour")


func _test_heal_skill() -> void:
    var model = _make_model()
    var kael = model.current()
    kael.skills.append({
        "id": "heal_test",
        "name": "Soin",
        "cost": 10,
        "heal": 58,
        "target": "ally",
        "kind": "heal",
        "desc": "Soin de test."
    })
    var index: int = kael.skills.size() - 1
    kael.hp = 40
    var mp_before: int = kael.mp
    var result = model.player_skill(index, kael)
    check(result.ok, "soin accepté")
    check(kael.hp == 98, "le soin rend 58 PV")
    check(kael.mp == mp_before - 10, "le soin coûte 10 MP")

    model.turn_index = model.order.find(kael)
    kael.hp = kael.max_hp
    var again = model.player_skill(index, kael)
    check(not again.ok, "on ne soigne pas au-delà des PV max")


func _test_aoe_skill() -> void:
    var model = _make_model()
    var kael = model.current()
    kael.skills.append({
        "id": "rain_test",
        "name": "Pluie de flèches",
        "cost": 12,
        "power": 1.0,
        "target": "all_enemies",
        "kind": "damage",
        "desc": "Zone de test."
    })
    var before := []
    for enemy in model.enemies:
        before.append(enemy.hp)
    var result = model.player_skill(kael.skills.size() - 1, null)
    check(result.ok, "compétence de zone acceptée")
    var touched := 0
    for i in model.enemies.size():
        if model.enemies[i].hp < before[i]:
            touched += 1
    check(touched == 3, "les trois gardiens sont touchés")
    check(kael.mp == 18, "la pluie de flèches coûte 12 MP")


func _test_item() -> void:
    var model = _make_model()
    var kael = model.party[0]
    kael.hp = 40
    var result = model.player_item(0, kael)
    check(result.ok, "potion acceptée")
    check(kael.hp == 95, "la potion rend 55 PV")
    check(model.inventory[0].count == 2, "la potion est consommée")


func _test_insufficient_mp() -> void:
    var model = _make_model()
    var actor = model.current()
    actor.mp = 0
    var result = model.player_skill(0, model.enemies[0])
    check(not result.ok, "MP insuffisants refusés")
    check(model.current() == actor, "un refus ne consomme pas le tour")


func _test_victory() -> void:
    var model = _make_model([0.9])
    for enemy in model.enemies:
        enemy.hp = 0
    var last = model.enemies[0]
    last.hp = 3
    var result = model.player_attack(last)
    check(result.status == "victory", "le dernier gardien vaincu déclenche la victoire")
    check(model.status == "victory", "l'état du modèle passe à victoire")


func _test_defeat() -> void:
    var model = _make_model()
    for hero in model.party:
        hero.hp = 0
    model._check_end()
    check(model.status == "defeat", "le héros à terre déclenche la défaite")


func _test_enemy_action() -> void:
    var model = _make_model([0.9], [1])
    model.turn_index = 1
    var wolf = model.current()
    check(wolf.id == "wolf", "le loup d'ombre agit")
    var kael = model.party[0]
    var before = kael.hp
    var result = model.enemy_action()
    check(result.ok, "l'IA joue son tour")
    check(kael.hp < before, "l'IA blesse la cible choisie")
    check(model.current().id == "wraith", "le tour avance dans l'ordre")


func _test_flee() -> void:
    var lucky = _make_model([0.0])
    var fled = lucky.player_flee()
    check(fled.status == "fled", "un jet bas permet la fuite")
    check(lucky.status == "fled", "la fuite met fin au combat")

    var unlucky = _make_model([0.99])
    var failed = unlucky.player_flee()
    check(failed.kind == "flee_fail", "un jet haut fait échouer la fuite")
    check(unlucky.status == "playing", "la fuite ratée laisse le combat en cours")


func _test_dead_unit_skipped() -> void:
    var model = _make_model()
    model.order[1].hp = 0
    model.player_defend()
    check(model.current().id == "wraith", "l'unité morte est sautée dans l'ordre")


func _test_round_rollover() -> void:
    var model = _make_model()
    model.turn_index = model.order.size() - 1
    model._advance()
    check(model.round_number == 2, "un nouveau tour de table démarre")
    check(model.turn_index == 0, "l'ordre repart de la première unité")


func _test_update_checker() -> void:
    var info := UpdateService.read_build_info()
    check(info.has("build"), "build_info.json est lisible")
    check(int(info.get("build", -1)) >= 0, "le build local est valide")

    check(UpdateService.is_newer(5, 4), "un build supérieur est une mise à jour")
    check(not UpdateService.is_newer(4, 4), "un build identique n'est pas une mise à jour")
    check(not UpdateService.is_newer(3, 4), "un build inférieur n'est pas une mise à jour")

    var engine_info := Engine.get_version_info()
    var local_engine := "%d.%d.%d" % [
        int(engine_info.major),
        int(engine_info.minor),
        int(engine_info.patch),
    ]
    var source := {
        "build": 12,
        "sha": "abc1234",
        "message": "Test",
        "engine": local_engine,
        "pck_url": "https://example.com/a.pck",
        "pck_size": 2048,
        "pck_sha256": "deadbeef",
        "apk_url": "https://example.com/a.apk",
    }
    var remote := UpdateService.parse_manifest(JSON.stringify(source))
    check(int(remote.get("build", 0)) == 12, "le manifeste publie le bon build")
    check(str(remote.get("sha", "")) == "abc1234", "le manifeste publie le SHA")
    check(int(remote.get("pck_size", 0)) == 2048, "la taille du pack est lue")
    check(UpdateService.pck_compatible(remote), "le pack du manifeste est compatible")
    check(
        not UpdateService.pck_compatible({"pck_url": "", "engine": local_engine}),
        "un pack sans URL est refusé"
    )
    check(UpdateService.parse_manifest("pas du json").is_empty(), "un manifeste invalide est rejeté")
    check(UpdateService.parse_manifest("{\"build\":0}").is_empty(), "un build nul est rejeté")
    check(UpdateService.parse_manifest("{\"build\":\"12\"}").is_empty(), "un build non numérique est rejeté")
    check(UpdateService.engine_matches(local_engine), "le moteur local est reconnu")
    check(not UpdateService.engine_matches("1.0.0"), "un autre moteur est refusé")

    var hash_path := "user://update_hash_test.txt"
    var file := FileAccess.open(hash_path, FileAccess.WRITE)
    check(file != null, "le fichier de test est créé")
    if file != null:
        file.store_string("abc")
        file.close()
        check(
            UpdateService.file_sha256(hash_path) == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
            "l'empreinte SHA-256 est correcte"
        )
    if FileAccess.file_exists(hash_path):
        DirAccess.remove_absolute(ProjectSettings.globalize_path(hash_path))


func _test_android_export_preset() -> void:
    var path := "res://export_presets.cfg"
    check(FileAccess.file_exists(path), "export_presets.cfg est présent")
    var file := FileAccess.open(path, FileAccess.READ)
    check(file != null, "export_presets.cfg est lisible")
    if file == null:
        return
    var text := file.get_as_text()
    file.close()

    check(text.find('package/unique_name="com.stxtxm.aubefracturee"') != -1, "le nom de paquet Android est correct")
    check(text.find("architectures/arm64-v8a=true") != -1, "l'ABI arm64-v8a est activée pour Pixel 9a")
    check(text.find("architectures/armeabi-v7a=true") != -1, "l'ABI armeabi-v7a est activée")
    check(text.find("package/signed=true") != -1, "l'APK est signé")
    check(text.find("gradle_build/use_gradle_build=false") != -1, "l'export Android n'utilise pas Gradle (config actuelle)")
    check(text.find('gradle_build/min_sdk=""') != -1, "min_sdk vide sans build Gradle (contrainte Godot 4.7)")
    check(text.find('gradle_build/target_sdk=""') != -1, "target_sdk vide sans build Gradle (contrainte Godot 4.7)")
    check(text.find('keystore/debug="debug.keystore"') != -1, "la clé debug stable est configurée")
