extends "res://tests/lib/test_case.gd"
## État de partie : progression, objets, équipement, drapeaux, textes, sauvegarde.


func test_new_game_uses_start_config() -> void:
	var start: Dictionary = Content.config["start"]
	eq(Game.map_id, start["map"], "carte de départ")
	eq(Game.cell, Vector2i(int(start["cell"][0]), int(start["cell"][1])), "case de départ")
	eq(Game.gold, int(start["gold"]), "crédits de départ")
	eq(Game.hp, Game.max_hp(), "PV pleins")


func test_level_up_raises_stats_and_learns_skills() -> void:
	var hp_before := Game.max_hp()
	var growth := Game.gain_xp(Game.xp_needed() + Game.xp_needed(2) + 1)
	eq(int(growth["levels"]), 2, "deux niveaux gagnés")
	eq(Game.level, 3, "niveau 3")
	ok(Game.max_hp() > hp_before, "PV max augmentés")
	contains(growth["learned"], "iem", "technique apprise au niveau 3")
	eq(Game.hp, Game.max_hp(), "les PV gagnés sont rendus")


func test_items_and_equipment() -> void:
	Game.add_item("pistolet")
	var atk := Game.atk()
	ok(Game.is_upgrade("pistolet"), "amélioration détectée")
	ok(Game.equip("pistolet"), "équiper")
	eq(Game.atk(), atk + 6, "bonus d'attaque")
	ok(not Game.equip("injecteur"), "un consommable ne s'équipe pas")
	ok(Game.remove_item("pistolet"), "retrait")
	eq(Game.equipped("weapon"), "", "retirer l'objet le déséquipe")
	Game.set_hp(5)
	var used := Game.use_item("injecteur")
	ok(bool(used["ok"]), "injecteur utilisé")
	ok(Game.hp > 5, "PV rendus")
	ok(not Game.use_item("cellule")["ok"], "objet de combat refusé hors combat")


func test_acquire_wears_only_upgrades() -> void:
	ok(Game.acquire("pistolet"), "une meilleure arme est équipée d'office")
	ok(not Game.acquire("decoupeur"), "une moins bonne reste dans le sac")
	eq(Game.equipped("weapon"), "pistolet", "l'arme en main ne change pas")
	ok(not Game.acquire("injecteur"), "un consommable ne s'équipe pas")


func test_quest_tracking() -> void:
	eq(str(Game.tracked_quest()["id"]), "principale", "la quête principale par défaut")
	eq(str(Game.quest_step(Game.tracked_quest())["id"]), "colis", "première étape")
	Game.set_flag("colis_ouvert")
	eq(str(Game.quest_step(Game.tracked_quest())["id"]), "orso", "l'étape suit les drapeaux")
	Game.set_flag("collecteur_vaincu")
	eq(str(Game.quest_step(Game.tracked_quest())["id"]), "mira", "les étapes sautées ne retiennent pas le joueur")
	Game.set_flag("collecteur_vaincu", false)
	eq(Game.quests().size(), 1, "les autres quêtes restent cachées")
	Game.set_flag("bloc12_quete")
	Game.set_flag("suivi", "bloc12")
	eq(str(Game.tracked_quest()["id"]), "bloc12", "quête choisie dans le journal")
	Game.set_flag("bloc12_allume")
	eq(str(Game.tracked_quest()["id"]), "principale", "terminée, le guidage revient à la principale")
	eq(Game.quests(true).size(), 1, "et elle est rangée dans les terminées")


func test_gold_cannot_go_negative() -> void:
	ok(not Game.spend_gold(Game.gold + 1), "achat refusé")
	ok(Game.spend_gold(Game.gold), "tout dépenser")
	eq(Game.gold, 0, "crédits à zéro")


func test_flags_and_text_format() -> void:
	Game.set_flag("compteur", 2)
	Game.add_item("fusible")
	eq(Game.format_text("{hero} a {item:fusible} fusible, compteur {flag:compteur}"), "Kael a 1 fusible, compteur 2", "format")
	Game.set_flag("compteur", false)
	ok(not Game.flags.has("compteur"), "un drapeau faux est effacé")


func test_save_and_load_round_trip() -> void:
	Game.add_item("fusible", 2)
	Game.set_flag("colis_ouvert")
	Game.set_flag("photon", 2)
	Game.gain_xp(50)
	Game.cell = Vector2i(20, 12)
	ok(Game.save_game(), "sauvegarde")
	var level := Game.level
	Game.new_game()
	ok(Game.has_save(), "la sauvegarde existe")
	ok(Game.load_game(), "chargement")
	eq(Game.level, level, "niveau rechargé")
	eq(Game.item_count("fusible"), 2, "objets rechargés")
	ok(Game.flag("colis_ouvert"), "drapeaux rechargés")
	eq(Game.format_text("{flag:photon}/5"), "2/5", "compteurs sans virgule")
	eq(Game.cell, Vector2i(20, 12), "position rechargée")


func test_apply_save_drops_unknown_content() -> void:
	var data: Dictionary = Game.to_save()
	data["items"] = {"objet_supprime": 3, "injecteur": 2}
	data["map"] = "carte_supprimee"
	ok(Game.apply_save(data), "appliquée")
	eq(Game.item_count("objet_supprime"), 0, "objet inconnu ignoré")
	eq(Game.item_count("injecteur"), 2, "objet connu gardé")
	eq(Game.map_id, Content.config["start"]["rescue"], "carte inconnue → quartier de secours")
