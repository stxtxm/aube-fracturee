extends RefCounted
## Combat joué sans écran par un joueur « moyen » (timing imparfait) : sert à
## l'équilibrage et au parcours complet.

const HEALS := ["nano", "injecteur_plus", "injecteur"]
const STRIKES := ["rayon_aube", "rafale", "tir_charge"]


## Joue `model` jusqu'au bout avec les objets de `bag` (entamé au passage).
## 30 % parfait / 45 % bien / 25 % raté en attaque, 15 % / 35 % / 50 % en défense.
static func play(model, bag: Dictionary, seed_value: int) -> String:
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_value * 7919 + 13
	while model.is_over() == "" and model.turn < 60:
		var start: Dictionary = model.hero_turn_start()
		if model.is_over() != "":
			break
		if not start["stunned"]:
			_hero_act(model, bag, rng)
		if model.is_over() != "":
			break
		var plan: Dictionary = model.foe_plan()
		if plan["type"] != "move":
			continue
		var move: Dictionary = plan["move"]
		if not move.has("power"):
			model.foe_buff(move)
			continue
		for hit in int(move.get("hits", 1)):
			model.foe_hit(move, _roll(rng, 0.15, 0.35))
			if model.is_over() != "":
				break
	return model.is_over()


static func _hero_act(model, bag: Dictionary, rng: RandomNumberGenerator) -> void:
	var hero: Dictionary = model.hero
	if float(hero["hp"]) / float(hero["max_hp"]) < 0.35:
		for id in HEALS:
			if int(bag.get(id, 0)) > 0:
				bag[id] -= 1
				model.item(id)
				return
		if model.can_use_skill("regen"):
			model.skill("regen")
			return
	if not model.foe["charging"].is_empty():
		model.guard()
		return
	for id in STRIKES:
		if model.can_use_skill(id):
			model.skill(id, _roll(rng, 0.3, 0.45))
			return
	model.attack(_roll(rng, 0.3, 0.45))


static func _roll(rng: RandomNumberGenerator, perfect: float, good: float) -> String:
	var roll := rng.randf()
	if roll < perfect:
		return "perfect"
	if roll < perfect + good:
		return "good"
	return "miss"
