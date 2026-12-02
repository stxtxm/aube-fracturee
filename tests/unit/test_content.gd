extends "res://tests/lib/test_case.gd"
## Tout le contenu de data/ doit être valide (références, formes, sprites, sons).

const ContentValidator = preload("res://engine/core/content_validator.gd")
const ScriptSchema = preload("res://engine/script/script_schema.gd")


func test_content_has_no_errors() -> void:
	Content.reload()
	if not Content.errors.is_empty():
		for error in Content.errors:
			fail(str(error))
	eq(Content.errors.size(), 0, "contenu valide")


func test_validator_catches_broken_references() -> void:
	var original: Dictionary = Content.maps["island"].duplicate(true)
	Content.maps["island"]["entities"].append({"id": "orso", "kind": "chest", "cell": [999, 0], "item": "inexistant"})
	var errors: Array = ContentValidator.validate(Content)
	Content.maps["island"] = original
	var text := "\n".join(errors)
	contains(text, "id dupliqué", "doublon d'id")
	contains(text, "hors de la carte", "case hors limites")
	contains(text, "inexistant", "objet inconnu")


func test_script_lint() -> void:
	eq(ScriptSchema.lint_commands([{"cmd": "say", "text": "Bonjour"}], "t").size(), 0, "say valide")
	ok(ScriptSchema.lint_commands([{"cmd": "dire", "text": "x"}], "t").size() > 0, "commande inconnue")
	ok(ScriptSchema.lint_commands([{"cmd": "say"}], "t").size() > 0, "clé obligatoire manquante")
	ok(ScriptSchema.lint_commands([{"cmd": "say", "text": "x", "vitesse": 2}], "t").size() > 0, "clé inconnue")
	var nested := [{"cmd": "if", "cond": "a", "then": [{"cmd": "emote", "actor": "player", "icon": "danse"}]}]
	ok(ScriptSchema.lint_commands(nested, "t").size() > 0, "erreur dans un bloc imbriqué")


func test_every_objective_target_resolves() -> void:
	for objective in Content.config["objectives"]:
		var target: Variant = objective.get("target")
		if typeof(target) == TYPE_STRING:
			target = [target]
		if typeof(target) == TYPE_ARRAY and not target.is_empty() and typeof(target[0]) == TYPE_STRING:
			for id in target:
				var found := false
				for entity in Content.maps["island"]["entities"]:
					found = found or entity["id"] == id
				ok(found, "cible d'objectif « %s » présente sur la carte" % id)
