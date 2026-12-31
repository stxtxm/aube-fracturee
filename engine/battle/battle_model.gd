extends RefCounted
## Règles du combat, sans aucun rendu : déterministe avec une graine, donc
## testable et simulable (tests/unit/test_balance.gd joue des milliers de combats).
##
## Tour du héros : attack(timing) / skill(id, timing) / item(id) / guard() / flee()
## Tour de l'ennemi : foe_plan() puis, pour chaque coup, foe_hit(move, block_timing)
## timing / block_timing ∈ "perfect", "good", "miss" (voir judge()).

const TIMINGS := ["perfect", "good", "miss"]
const POISON_TURNS := 3
const HARDEN_TURNS := 2

var cfg: Dictionary = {}
var enemy: Dictionary = {}
var skills: Dictionary = {}
var items: Dictionary = {}
var rng := RandomNumberGenerator.new()
var hero: Dictionary = {}
var foe: Dictionary = {}
var phase := -1
var flee_attempts := 0
var turn := 0


## hero_stats : name, level, hp, max_hp, atk, def, max_ap, crit, skills (ids connus)
func _init(enemy_data: Dictionary, hero_stats: Dictionary, battle_cfg: Dictionary, skill_db: Dictionary = {}, item_db: Dictionary = {}, seed_value: int = -1) -> void:
	cfg = battle_cfg
	enemy = enemy_data
	skills = skill_db
	items = item_db
	if seed_value >= 0:
		rng.seed = seed_value
	else:
		rng.randomize()
	hero = hero_stats.duplicate(true)
	hero["ap"] = mini(int(cfg.get("start_ap", 1)), int(hero.get("max_ap", 5)))
	hero["poison"] = 0
	hero["stun"] = false
	hero["guard"] = false
	foe = {
		"name": str(enemy.get("name", "???")), "level": int(enemy.get("level", 1)),
		"hp": int(enemy.get("hp", 1)), "max_hp": int(enemy.get("hp", 1)),
		"atk": int(enemy.get("atk", 1)), "def": int(enemy.get("def", 0)),
		"stun": false, "guard": false, "harden": 0, "charging": {},
		"boss": bool(enemy.get("boss", false)), "type": str(enemy.get("type", "")),
	}


## Construit un combat à partir de l'état de la partie (autoloads Game/Content).
static func from_game(enemy_id: String, seed_value: int = -1):
	var stats := {
		"name": Game.hero_name(), "level": Game.level, "hp": Game.hp, "max_hp": Game.max_hp(),
		"atk": Game.atk(), "def": Game.defense(), "max_ap": Game.max_ap(), "crit": Game.crit_chance(),
		"skills": Game.known_skills(),
	}
	var script: GDScript = load("res://engine/battle/battle_model.gd")
	return script.new(Content.enemy(enemy_id), stats, Content.config.get("battle", {}), Content.skills, Content.items, seed_value)


## Juge un appui : écart (secondes) avec l'instant idéal → perfect / good / miss.
static func judge(offset: float, windows: Dictionary, assist: bool = false) -> String:
	var scale := 2.0 if assist else 1.0
	var distance := absf(offset)
	if distance <= float(windows.get("perfect", 0.09)) * scale:
		return "perfect"
	if distance <= float(windows.get("good", 0.2)) * scale:
		return "good"
	return "miss"


func is_over() -> String:
	if foe["hp"] <= 0:
		return "win"
	if hero["hp"] <= 0:
		return "lose"
	return ""


func hp_ratio() -> float:
	return float(foe["hp"]) / maxf(float(foe["max_hp"]), 1.0)


# --- Tour du héros -------------------------------------------------------

## Début du tour : poison, étourdissement. Renvoie {"poison": dégâts, "stunned": bool}.
func hero_turn_start() -> Dictionary:
	turn += 1
	hero["guard"] = false
	var result := {"poison": 0, "stunned": false}
	if hero["poison"] > 0:
		var damage := maxi(1, int(round(hero["max_hp"] * 0.07)))
		hero["hp"] = maxi(hero["hp"] - damage, 0)
		hero["poison"] -= 1
		result["poison"] = damage
	if hero["stun"]:
		hero["stun"] = false
		result["stunned"] = true
	return result


func attack(timing: String) -> Dictionary:
	var result := _strike(1.0, timing)
	result["type"] = "attack"
	return result


func can_use_skill(id: String) -> bool:
	return hero.get("skills", []).has(id) and int(skills.get(id, {}).get("ap", 99)) <= int(hero["ap"])


func skill(id: String, timing: String = "good") -> Dictionary:
	var data: Dictionary = skills.get(id, {})
	if not can_use_skill(id):
		return {"type": "skill", "ok": false}
	hero["ap"] -= int(data.get("ap", 0))
	var result := {}
	if data.has("power"):
		var quality := timing if bool(data.get("timed", false)) else "good"
		var strong: bool = data.has("strong") and data["strong"] == foe["type"]
		result = _strike(float(data["power"]), quality, false, strong)
		result["shots"] = [result["damage"]]
		for i in range(1, int(data.get("hits", 1))):
			if foe["hp"] <= 0:
				break
			var next := _strike(float(data["power"]), quality, false, strong)
			next["shots"] = result["shots"] + [next["damage"]]
			next["damage"] += result["damage"]
			next["crit"] = next["crit"] or result["crit"]
			if next["phase"].is_empty():
				next["phase"] = result["phase"]
			result = next
		if str(data.get("effect", "")) == "stun" and foe["hp"] > 0:
			var chance := float(data.get("chance", 1.0)) * (0.5 if foe["boss"] else 1.0)
			if rng.randf() < chance:
				foe["stun"] = true
				result["stunned"] = true
	if data.has("heal_pct"):
		var before: int = hero["hp"]
		hero["hp"] = mini(hero["max_hp"], hero["hp"] + int(round(hero["max_hp"] * float(data["heal_pct"]))))
		result["heal"] = hero["hp"] - before
		if str(data.get("cure", "")) == "poison" and hero["poison"] > 0:
			hero["poison"] = 0
			result["cured"] = true
	result["type"] = "skill"
	result["skill"] = id
	result["ok"] = true
	return result


func can_use_item(id: String, inventory: Dictionary) -> bool:
	var data: Dictionary = items.get(id, {})
	return data.get("kind") == "consumable" and int(inventory.get(id, 0)) > 0


## Applique l'effet d'un objet (le retrait de l'inventaire est fait par l'appelant).
func item(id: String) -> Dictionary:
	var data: Dictionary = items.get(id, {})
	var result := {"type": "item", "item": id, "ok": true}
	if data.has("heal"):
		var before: int = hero["hp"]
		hero["hp"] = mini(hero["max_hp"], hero["hp"] + int(data["heal"]))
		result["heal"] = hero["hp"] - before
	if str(data.get("cure", "")) == "poison":
		result["cured"] = hero["poison"] > 0
		hero["poison"] = 0
	if data.has("ap"):
		var before_ap: int = hero["ap"]
		hero["ap"] = mini(hero["max_ap"], hero["ap"] + int(data["ap"]))
		result["ap_gain"] = hero["ap"] - before_ap
	return result


func guard() -> Dictionary:
	hero["guard"] = true
	var gain := _gain_ap(1)
	return {"type": "guard", "ap_gain": gain}


func flee(allowed: bool = true) -> Dictionary:
	if not allowed or foe["boss"]:
		return {"type": "flee", "ok": false, "blocked": true}
	var chance := float(cfg.get("flee_chance", 0.6)) + 0.15 * flee_attempts
	flee_attempts += 1
	return {"type": "flee", "ok": rng.randf() < chance}


func _strike(power: float, timing: String, gains_ap: bool = true, strong: bool = false) -> Dictionary:
	var mult := float(cfg.get("attack_mult", {}).get(timing, 1.0))
	var defense := float(foe["def"]) * (1.6 if foe["harden"] > 0 else 1.0)
	var crit := rng.randf() < float(hero.get("crit", 0.0))
	var damage := float(hero["atk"]) * power * mult - defense * 0.6
	damage *= rng.randf_range(0.92, 1.08)
	if crit:
		damage *= float(cfg.get("crit_mult", 1.6))
	if strong:
		damage *= float(cfg.get("strong_mult", 1.4))
	var guarded: bool = foe["guard"]
	if guarded:
		damage *= 0.5
		foe["guard"] = false
	var amount := maxi(1, int(round(damage)))
	foe["hp"] = maxi(foe["hp"] - amount, 0)
	var gain := 0
	if gains_ap:
		gain = _gain_ap({"perfect": 2, "good": 1}.get(timing, 0))
	return {"damage": amount, "crit": crit, "strong": strong, "timing": timing, "guarded": guarded, "ap_gain": gain, "killed": foe["hp"] <= 0, "phase": _check_phase()}


func _gain_ap(amount: int) -> int:
	var before: int = hero["ap"]
	hero["ap"] = clampi(hero["ap"] + amount, 0, int(hero["max_ap"]))
	return hero["ap"] - before


## Passe à la phase suivante si les PV de l'ennemi sont sous un seuil. Renvoie la phase ou {}.
func _check_phase() -> Dictionary:
	var phases: Array = enemy.get("phases", [])
	for i in range(phases.size() - 1, phase, -1):
		if foe["hp"] > 0 and hp_ratio() < float(phases[i].get("hp_below", 0.0)):
			phase = i
			foe["charging"] = {}
			return phases[i]
	return {}


# --- Tour de l'ennemi ----------------------------------------------------

func current_moves() -> Array:
	if phase >= 0:
		return enemy["phases"][phase].get("moves", [])
	return enemy.get("moves", [])


## Décide de l'action : {"type": "stunned"} / {"type": "telegraph", "move"} /
## {"type": "move", "move", "charged": bool}
func foe_plan() -> Dictionary:
	if foe["harden"] > 0:
		foe["harden"] -= 1
	if foe["stun"]:
		foe["stun"] = false
		return {"type": "stunned"}
	if not foe["charging"].is_empty():
		var charged: Dictionary = foe["charging"]
		foe["charging"] = {}
		return {"type": "move", "move": charged, "charged": true}
	var move := _pick_move()
	if move.has("telegraph"):
		foe["charging"] = move
		return {"type": "telegraph", "move": move}
	return {"type": "move", "move": move, "charged": false}


func _pick_move() -> Dictionary:
	var moves := current_moves()
	var total := 0.0
	for move in moves:
		total += float(move.get("weight", 1))
	var roll := rng.randf() * total
	for move in moves:
		roll -= float(move.get("weight", 1))
		if roll <= 0.0:
			return move
	return moves[-1]


## Effet sans dégâts (garde, blindage) : à appeler quand move n'a pas de « power ».
func foe_buff(move: Dictionary) -> Dictionary:
	match str(move.get("effect", "")):
		"guard":
			foe["guard"] = true
		"harden":
			foe["harden"] = HARDEN_TURNS
		"heal":
			var before: int = foe["hp"]
			foe["hp"] = mini(foe["max_hp"], foe["hp"] + int(round(foe["max_hp"] * 0.15)))
			return {"effect": "heal", "heal": foe["hp"] - before}
	return {"effect": str(move.get("effect", ""))}


## Un coup de l'ennemi, après la réaction du joueur (block = perfect/good/miss).
func foe_hit(move: Dictionary, block: String) -> Dictionary:
	var mult := float(cfg.get("block_mult", {}).get(block, 1.0))
	if hero["guard"]:
		mult *= float(cfg.get("guard_mult", 0.5))
	var raw := float(foe["atk"]) * float(move.get("power", 1.0)) - float(hero["def"]) * 0.6
	raw *= rng.randf_range(0.92, 1.08)
	var amount := maxi(1, int(round(raw * mult)))
	hero["hp"] = maxi(hero["hp"] - amount, 0)
	var result := {"damage": amount, "block": block, "dead": hero["hp"] <= 0, "ap_gain": 0}
	if block == "perfect":
		result["ap_gain"] = _gain_ap(1)
	var effect := str(move.get("effect", ""))
	# Une parade parfaite annule aussi les altérations.
	if hero["hp"] > 0 and block != "perfect" and effect in ["poison", "stun"]:
		if rng.randf() < float(move.get("chance", 1.0)):
			if effect == "poison":
				hero["poison"] = POISON_TURNS
			else:
				hero["stun"] = true
			result["status"] = effect
	if effect == "drain":
		var before: int = foe["hp"]
		foe["hp"] = mini(foe["max_hp"], foe["hp"] + int(round(amount * 0.5)))
		result["drained"] = foe["hp"] - before
	return result


func rewards() -> Dictionary:
	var drops: Array = []
	for drop in enemy.get("drops", []):
		if rng.randf() < float(drop.get("chance", 0.0)):
			drops.append(str(drop["item"]))
	return {"xp": int(enemy.get("xp", 0)), "gold": int(enemy.get("gold", 0)), "drops": drops}
