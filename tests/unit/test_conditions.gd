extends "res://tests/lib/test_case.gd"
## Mini-langage de conditions (engine/core/conditions.gd).

const Conditions = preload("res://engine/core/conditions.gd")


func test_literals_and_flags() -> void:
	ok(Conditions.check(null, Game), "null = vrai")
	ok(not Conditions.check(false, Game), "false = faux")
	ok(not Conditions.check("porte_ouverte", Game), "drapeau absent = faux")
	ok(Conditions.check("!porte_ouverte", Game), "négation d'un drapeau absent")
	Game.set_flag("porte_ouverte")
	ok(Conditions.check("porte_ouverte", Game), "drapeau posé")
	ok(not Conditions.check("!porte_ouverte", Game), "négation d'un drapeau posé")


func test_combinators() -> void:
	Game.set_flag("a")
	ok(Conditions.check(["a", "!b"], Game), "liste = ET")
	ok(not Conditions.check(["a", "b"], Game), "ET avec un faux")
	ok(Conditions.check({"any": ["b", "a"]}, Game), "any = OU")
	ok(Conditions.check({"not": "b"}, Game), "not")
	ok(Conditions.check({"all": ["a", {"not": "b"}]}, Game), "all imbriqué")


func test_numeric_comparisons() -> void:
	Game.set_flag("compteur", 3)
	ok(Conditions.check({"flag": "compteur", "gte": 3}, Game), "gte")
	ok(Conditions.check({"flag": "compteur", "eq": 3.0}, Game), "eq tolère int/float (JSON)")
	ok(not Conditions.check({"flag": "compteur", "lt": 3}, Game), "lt")
	ok(Conditions.check({"flag": "inconnu", "lt": 1}, Game), "drapeau absent vaut 0")
	Game.add_item("dawn_shard", 2)
	ok(Conditions.check({"item": "dawn_shard"}, Game), "objet possédé (≥ 1 par défaut)")
	ok(not Conditions.check({"item": "dawn_shard", "gte": 3}, Game), "quantité insuffisante")
	ok(Conditions.check({"level": 1}, Game), "niveau minimal")
	ok(not Conditions.check({"gold": 99999}, Game), "or insuffisant")


func test_lint_reports_bad_shapes() -> void:
	eq(Conditions.lint({"flag": "x", "gte": 2}).size(), 0, "condition valide")
	ok(Conditions.lint({"flags": "x"}).size() > 0, "clé inconnue signalée")
	ok(Conditions.lint({"flag": "x", "item": "y"}).size() > 0, "deux clés principales signalées")
	ok(Conditions.lint(42).size() > 0, "type invalide signalé")
