extends "res://tests/lib/test_case.gd"
## État de partie : progression, objets, équipement, drapeaux, textes, sauvegarde.


func test_new_game_uses_start_config() -> void:
	var start: Dictionary = Content.config["start"]
	eq(Game.map_id, start["map"], "carte de départ")
	eq(Game.cell, Vector2i(int(start["cell"][0]), int(start["cell"][1])), "case de départ")
	eq(Game.gold, int(start["gold"]), "or de départ")
	eq(Game.hp, Game.max_hp(), "PV pleins")


func test_level_up_raises_stats_and_learns_skills() -> void:
	var hp_before := Game.max_hp()
	var growth := Game.gain_xp(Game.xp_needed() + Game.xp_needed(2) + 1)
	eq(int(growth["levels"]), 2, "deux niveaux gagnés")
	eq(Game.level, 3, "niveau 3")
	ok(Game.max_hp() > hp_before, "PV max augmentés")
	contains(growth["learned"], "second_wind", "technique apprise au niveau 3")
	eq(Game.hp, Game.max_hp(), "les PV gagnés sont rendus")


func test_items_and_equipment() -> void:
	Game.add_item("bronze_blade")
	var atk := Game.atk()
	ok(Game.is_upgrade("bronze_blade"), "amélioration détectée")
	ok(Game.equip("bronze_blade"), "équiper")
	eq(Game.atk(), atk + 3, "bonus d'attaque")
	ok(not Game.equip("tonic"), "un consommable ne s'équipe pas")
	ok(Game.remove_item("bronze_blade"), "retrait")
	eq(Game.equipped("weapon"), "", "retirer l'objet le déséquipe")
	Game.set_hp(5)
	var used := Game.use_item("tonic")
	ok(bool(used["ok"]), "tonique utilisé")
	ok(Game.hp > 5, "PV rendus")
	ok(not Game.use_item("dawn_vial")["ok"], "objet de combat refusé hors combat")


func test_gold_cannot_go_negative() -> void:
	ok(not Game.spend_gold(Game.gold + 1), "achat refusé")
	ok(Game.spend_gold(Game.gold), "tout dépenser")
	eq(Game.gold, 0, "or à zéro")


func test_flags_and_text_format() -> void:
	Game.set_flag("compteur", 2)
	Game.add_item("dawn_shard")
	eq(Game.format_text("{hero} a {item:dawn_shard} éclat, compteur {flag:compteur}"), "Kael a 1 éclat, compteur 2", "format")
	Game.set_flag("compteur", false)
	ok(not Game.flags.has("compteur"), "un drapeau faux est effacé")


func test_save_and_load_round_trip() -> void:
	Game.add_item("dawn_shard", 2)
	Game.set_flag("fracture_prairie")
	Game.gain_xp(50)
	Game.cell = Vector2i(20, 12)
	ok(Game.save_game(), "sauvegarde")
	var level := Game.level
	Game.new_game()
	ok(Game.has_save(), "la sauvegarde existe")
	ok(Game.load_game(), "chargement")
	eq(Game.level, level, "niveau rechargé")
	eq(Game.item_count("dawn_shard"), 2, "objets rechargés")
	ok(Game.flag("fracture_prairie"), "drapeaux rechargés")
	eq(Game.cell, Vector2i(20, 12), "position rechargée")


func test_apply_save_drops_unknown_content() -> void:
	var data: Dictionary = Game.to_save()
	data["items"] = {"objet_supprime": 3, "tonic": 2}
	data["map"] = "carte_supprimee"
	ok(Game.apply_save(data), "appliquée")
	eq(Game.item_count("objet_supprime"), 0, "objet inconnu ignoré")
	eq(Game.item_count("tonic"), 2, "objet connu gardé")
	eq(Game.map_id, Content.config["start"]["map"], "carte inconnue → carte de départ")
