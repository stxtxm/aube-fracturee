extends RefCounted

const BattleUnit = preload("res://scripts/battle_unit.gd")

# Un seul personnage jouable pour le moment.
const PARTY_IDS = ["kael"]

const HERO_DATA = [
    {
        "id": "kael",
        "name": "Kael",
        "short_name": "Kael",
        "role": "Chevalier",
        "portrait": "res://art/hero_kael.jpg",
        "max_hp": 150,
        "max_mp": 30,
        "atk": 22,
        "defense": 16,
        "speed": 15,
        "skills": [
            {
                "id": "frost",
                "name": "Lame de givre",
                "cost": 10,
                "power": 1.8,
                "target": "enemy",
                "kind": "damage",
                "desc": "Une frappe glacée sur un gardien."
            }
        ]
    },
    {
        "id": "lyra",
        "name": "Lyra",
        "short_name": "Lyra",
        "role": "Mage astrale",
        "portrait": "res://art/hero_lyra.jpg",
        "max_hp": 88,
        "max_mp": 48,
        "atk": 12,
        "defense": 9,
        "speed": 12,
        "skills": [
            {
                "id": "astral",
                "name": "Éclat astral",
                "cost": 14,
                "power": 0.95,
                "target": "all_enemies",
                "kind": "damage",
                "desc": "Fait pleuvoir des éclats sur tous les gardiens."
            },
            {
                "id": "heal",
                "name": "Soin",
                "cost": 10,
                "heal": 58,
                "target": "ally",
                "kind": "heal",
                "desc": "Rend 58 PV à un allié."
            }
        ]
    },
    {
        "id": "borin",
        "name": "Borin",
        "short_name": "Borin",
        "role": "Rôdeur",
        "portrait": "res://art/hero_borin.jpg",
        "max_hp": 108,
        "max_mp": 30,
        "atk": 17,
        "defense": 11,
        "speed": 14,
        "skills": [
            {
                "id": "pierce",
                "name": "Tir perçant",
                "cost": 8,
                "power": 1.55,
                "target": "enemy",
                "kind": "damage",
                "desc": "Une flèche qui traverse la garde."
            },
            {
                "id": "rain",
                "name": "Pluie de flèches",
                "cost": 12,
                "power": 1.0,
                "target": "all_enemies",
                "kind": "damage",
                "desc": "Frappe tous les gardiens à la fois."
            }
        ]
    }
]

const ENEMY_DATA = [
    {
        "id": "wraith",
        "name": "Spectre de ronce",
        "short_name": "Spectre",
        "role": "Mort-vivant",
        "is_enemy": true,
        "portrait": "res://art/enemy_wraith.jpg",
        "max_hp": 72,
        "max_mp": 18,
        "atk": 18,
        "defense": 7,
        "speed": 11,
        "skills": [
            {
                "id": "veil",
                "name": "Voile de ronces",
                "cost": 5,
                "power": 1.25,
                "target": "enemy",
                "kind": "damage",
                "desc": "Des ronces spectrales enveloppent la cible."
            }
        ]
    },
    {
        "id": "wolf",
        "name": "Loup d'ombre",
        "short_name": "Loup",
        "role": "Bête corrompue",
        "is_enemy": true,
        "portrait": "res://art/enemy_wolf.jpg",
        "max_hp": 92,
        "max_mp": 12,
        "atk": 20,
        "defense": 9,
        "speed": 13,
        "skills": [
            {
                "id": "bite",
                "name": "Morsure d'ombre",
                "cost": 4,
                "power": 1.35,
                "target": "enemy",
                "kind": "damage",
                "desc": "Une morsure rapide imprégnée de ténèbres."
            }
        ]
    },
    {
        "id": "golem",
        "name": "Gardien de pierre",
        "short_name": "Gardien",
        "role": "Golem ancien",
        "is_enemy": true,
        "portrait": "res://art/enemy_golem.jpg",
        "max_hp": 155,
        "max_mp": 20,
        "atk": 24,
        "defense": 18,
        "speed": 5,
        "skills": [
            {
                "id": "crush",
                "name": "Écrasement",
                "cost": 6,
                "power": 1.55,
                "target": "enemy",
                "kind": "damage",
                "desc": "Un coup de poing qui fait trembler la clairière."
            }
        ]
    }
]

const ITEM_DATA = [
    {
        "id": "potion",
        "name": "Potion de sève",
        "count": 3,
        "heal": 55,
        "target": "ally",
        "desc": "Rend 55 PV à un allié."
    },
    {
        "id": "ether",
        "name": "Éther lunaire",
        "count": 2,
        "mp": 22,
        "target": "ally",
        "desc": "Rend 22 MP à un allié."
    }
]

var party: Array = []
var enemies: Array = []
var inventory: Array = []
var order: Array = []
var turn_index: int = 0
var round_number: int = 1
var status: String = "playing"
var rng
var log_lines: Array = []
var xp_reward: int = 120
var gold_reward: int = 65


func _init(seed_value: int = 0, custom_rng = null, enemy_ids: Array = []) -> void:
    if custom_rng != null:
        rng = custom_rng
    else:
        var generator := RandomNumberGenerator.new()
        if seed_value == 0:
            generator.randomize()
        else:
            generator.seed = seed_value
        rng = generator
    _build_units(enemy_ids)
    _build_order()


func _build_units(enemy_ids: Array = []) -> void:
    for data in HERO_DATA:
        if PARTY_IDS.has(str(data.get("id", ""))):
            party.append(BattleUnit.new(data))
    for data in ENEMY_DATA:
        if enemy_ids.is_empty() or enemy_ids.has(str(data.get("id", ""))):
            enemies.append(BattleUnit.new(data))
    for data in ITEM_DATA:
        inventory.append(data.duplicate(true))


func _build_order() -> void:
    order.clear()
    for unit in party:
        if unit.is_alive():
            order.append(unit)
    for unit in enemies:
        if unit.is_alive():
            order.append(unit)
    order.sort_custom(_sort_by_speed)
    turn_index = 0


func _sort_by_speed(a, b) -> bool:
    if a.speed == b.speed:
        return a.id < b.id
    return a.speed > b.speed


func _skip_dead() -> void:
    while turn_index < order.size() and not order[turn_index].is_alive():
        turn_index += 1


func _advance() -> void:
    turn_index += 1
    _skip_dead()
    if turn_index >= order.size():
        round_number += 1
        _build_order()
        _skip_dead()


func current():
    if turn_index >= 0 and turn_index < order.size():
        return order[turn_index]
    return null


func is_player_turn() -> bool:
    var actor = current()
    return status == "playing" and actor != null and not actor.is_enemy


func alive_party() -> Array:
    return party.filter(func(unit): return unit.is_alive())


func alive_enemies() -> Array:
    return enemies.filter(func(unit): return unit.is_alive())


func _check_end() -> void:
    if alive_enemies().is_empty():
        status = "victory"
    elif alive_party().is_empty():
        status = "defeat"


func _after_action() -> void:
    _check_end()
    if status == "playing":
        _advance()


func _log(text: String) -> void:
    log_lines.append(text)
    if log_lines.size() > 8:
        log_lines.pop_front()


func _fail(text: String) -> Dictionary:
    return {"ok": false, "kind": "blocked", "text": text}


func _hit(target, amount: int, crit: bool) -> Dictionary:
    return {"target": target, "amount": amount, "crit": crit}


func _apply_damage(target, amount: int) -> void:
    target.hp = max(0, target.hp - amount)


func _compute_damage(attacker, defender, power: float) -> Dictionary:
    var variance: float = rng.randf_range(0.9, 1.1)
    var crit: bool = rng.randf() < 0.08
    var raw: float = attacker.atk * power * variance - defender.defense * 0.5
    if crit:
        raw *= 1.5
    if defender.guarding:
        raw *= 0.5
    return {"amount": max(1, int(round(raw))), "crit": crit}


func _average_enemy_speed() -> float:
    var alive := alive_enemies()
    if alive.is_empty():
        return 0.0
    var total := 0.0
    for unit in alive:
        total += unit.speed
    return total / alive.size()


func player_attack(target) -> Dictionary:
    if status != "playing" or not is_player_turn():
        return _fail("Ce n'est pas ton tour.")
    if target == null or not target.is_alive():
        return _fail("Cette cible est déjà vaincue.")
    var actor = current()
    actor.guarding = false
    var rolled := _compute_damage(actor, target, 1.0)
    _apply_damage(target, int(rolled.amount))
    var text := "%s frappe %s : %d dégâts." % [actor.display_name, target.display_name, rolled.amount]
    if rolled.crit:
        text = "Coup critique ! " + text
    _log(text)
    var result := {
        "ok": true,
        "kind": "damage",
        "actor": actor,
        "hits": [_hit(target, int(rolled.amount), bool(rolled.crit))],
        "text": text
    }
    _after_action()
    result["status"] = status
    return result


func player_skill(index: int, target) -> Dictionary:
    if status != "playing" or not is_player_turn():
        return _fail("Ce n'est pas ton tour.")
    var actor = current()
    if index < 0 or index >= actor.skills.size():
        return _fail("Compétence inconnue.")
    var skill: Dictionary = actor.skills[index]
    if actor.mp < int(skill.cost):
        return _fail("MP insuffisants.")
    if skill.target == "ally":
        if target == null or not target.is_alive():
            return _fail("Cible invalide.")
        if target.hp >= target.max_hp:
            return _fail("PV déjà au maximum.")
    elif skill.target == "enemy":
        if target == null or not target.is_alive():
            return _fail("Cible invalide.")

    actor.mp -= int(skill.cost)
    actor.guarding = false
    var hits: Array = []
    var kind := "damage"
    var text := ""
    var crit := false

    if skill.target == "all_enemies":
        var total := 0
        for enemy in alive_enemies():
            var rolled := _compute_damage(actor, enemy, float(skill.power))
            _apply_damage(enemy, int(rolled.amount))
            total += int(rolled.amount)
            crit = crit or bool(rolled.crit)
            hits.append(_hit(enemy, int(rolled.amount), bool(rolled.crit)))
        text = "%s déchaîne %s : %d dégâts." % [actor.display_name, skill.name, total]
        if crit:
            text = "Coup critique ! " + text
    elif skill.kind == "heal":
        kind = "heal"
        var before: int = target.hp
        target.hp = min(target.max_hp, target.hp + int(skill.heal))
        var healed: int = target.hp - before
        hits.append({"target": target, "amount": healed, "crit": false})
        text = "%s soigne %s : +%d PV." % [actor.display_name, target.display_name, healed]
    else:
        var rolled := _compute_damage(actor, target, float(skill.power))
        _apply_damage(target, int(rolled.amount))
        hits.append(_hit(target, int(rolled.amount), bool(rolled.crit)))
        text = "%s utilise %s sur %s : %d dégâts." % [
            actor.display_name, skill.name, target.display_name, rolled.amount
        ]
        if rolled.crit:
            text = "Coup critique ! " + text

    _log(text)
    var result := {
        "ok": true,
        "kind": kind,
        "actor": actor,
        "hits": hits,
        "text": text,
        "skill": skill
    }
    _after_action()
    result["status"] = status
    return result


func player_item(index: int, target) -> Dictionary:
    if status != "playing" or not is_player_turn():
        return _fail("Ce n'est pas ton tour.")
    if index < 0 or index >= inventory.size():
        return _fail("Objet inconnu.")
    var item: Dictionary = inventory[index]
    if int(item.count) <= 0:
        return _fail("Il n'en reste plus.")
    if target == null or not target.is_alive():
        return _fail("Cible invalide.")
    if item.has("heal") and target.hp >= target.max_hp:
        return _fail("PV déjà au maximum.")
    if item.has("mp") and target.mp >= target.max_mp:
        return _fail("MP déjà au maximum.")

    var actor = current()
    actor.guarding = false
    item.count = int(item.count) - 1
    var amount := 0
    var kind := "heal"
    if item.has("heal"):
        var before: int = target.hp
        target.hp = min(target.max_hp, target.hp + int(item.heal))
        amount = target.hp - before
    else:
        kind = "mp"
        var before_mp: int = target.mp
        target.mp = min(target.max_mp, target.mp + int(item.mp))
        amount = target.mp - before_mp

    var text := "%s utilise %s sur %s : +%d %s." % [
        actor.display_name,
        item.name,
        target.display_name,
        amount,
        "PV" if kind == "heal" else "MP"
    ]
    _log(text)
    var result := {
        "ok": true,
        "kind": kind,
        "actor": actor,
        "hits": [{"target": target, "amount": amount, "crit": false}],
        "text": text,
        "item": item
    }
    _after_action()
    result["status"] = status
    return result


func player_defend() -> Dictionary:
    if status != "playing" or not is_player_turn():
        return _fail("Ce n'est pas ton tour.")
    var actor = current()
    actor.guarding = false
    actor.guarding = true
    var gain: int = min(5, actor.max_mp - actor.mp)
    actor.mp += gain
    var text := "%s se met en garde." % actor.display_name
    if gain > 0:
        text += " +%d MP." % gain
    _log(text)
    var result := {
        "ok": true,
        "kind": "defend",
        "actor": actor,
        "hits": [],
        "text": text,
        "mp_gain": gain
    }
    _after_action()
    result["status"] = status
    return result


func player_flee() -> Dictionary:
    if status != "playing" or not is_player_turn():
        return _fail("Ce n'est pas ton tour.")
    var actor = current()
    actor.guarding = false
    var chance: float = clamp(0.42 + (actor.speed - _average_enemy_speed()) * 0.03, 0.2, 0.75)
    if rng.randf() < chance:
        status = "fled"
        var flee_text := "%s entraîne l'équipe hors de la clairière." % actor.display_name
        _log(flee_text)
        return {
            "ok": true,
            "kind": "flee",
            "actor": actor,
            "hits": [],
            "text": flee_text,
            "status": status
        }

    var text := "%s tente de fuir, mais les gardiens barrent la route." % actor.display_name
    _log(text)
    var result := {
        "ok": true,
        "kind": "flee_fail",
        "actor": actor,
        "hits": [],
        "text": text
    }
    _after_action()
    result["status"] = status
    return result


func enemy_action() -> Dictionary:
    var actor = current()
    if status != "playing" or actor == null or not actor.is_enemy:
        return _fail("Ce n'est pas le tour d'un gardien.")
    actor.guarding = false
    var targets := alive_party()
    if targets.is_empty():
        _check_end()
        return _fail("Plus aucun héros debout.")
    var target = targets[clamp(int(rng.randi_range(0, targets.size() - 1)), 0, targets.size() - 1)]

    var skill: Dictionary = {}
    if actor.skills.size() > 0:
        var candidate: Dictionary = actor.skills[0]
        if actor.mp >= int(candidate.cost) and rng.randf() < 0.35:
            skill = candidate

    var rolled: Dictionary
    var text := ""
    if not skill.is_empty():
        actor.mp -= int(skill.cost)
        rolled = _compute_damage(actor, target, float(skill.power))
        _apply_damage(target, int(rolled.amount))
        text = "%s déchaîne %s sur %s : %d dégâts." % [
            actor.display_name, skill.name, target.display_name, rolled.amount
        ]
    else:
        rolled = _compute_damage(actor, target, 1.0)
        _apply_damage(target, int(rolled.amount))
        text = "%s attaque %s : %d dégâts." % [
            actor.display_name, target.display_name, rolled.amount
        ]
    if target.guarding:
        text += " La garde absorbe une partie du choc."
    if rolled.crit:
        text = "Coup critique ! " + text

    _log(text)
    var result := {
        "ok": true,
        "kind": "damage",
        "actor": actor,
        "hits": [_hit(target, int(rolled.amount), bool(rolled.crit))],
        "text": text,
        "skill": skill
    }
    _after_action()
    result["status"] = status
    return result
