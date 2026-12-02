extends RefCounted

# Combat minimal (Attaque / Soin / Fuite), sans nœud ni rendu : testable en headless.

var hero_name := "Kael"
var hero_level := 1
var hero_max_hp := 36
var hero_hp := 36
var hero_atk := 11
var hero_def := 3
var foe_name := "Gobelin mousse"
var foe_kind := "gobelin"
var foe_max_hp := 29
var foe_hp := 29
var foe_atk := 7
var foe_def := 1
var tier := 1
var heals_left := 3
var rng := RandomNumberGenerator.new()


func _init(data: Dictionary = {}) -> void:
    hero_name = str(data.get("hero_name", hero_name))
    hero_level = int(data.get("level", hero_level))
    hero_max_hp = maxi(1, int(data.get("max_hp", hero_max_hp)))
    hero_hp = clampi(int(data.get("hp", hero_max_hp)), 0, hero_max_hp)
    hero_atk = int(data.get("atk", hero_atk))
    hero_def = int(data.get("defense", hero_def))
    tier = clampi(int(data.get("tier", 1)), 1, 3)
    foe_name = str(data.get("foe_name", foe_name))
    foe_kind = str(data.get("foe_kind", "gobelin"))
    foe_max_hp = maxi(1, int(data.get("foe_max_hp", 16 + tier * 7)))
    foe_hp = foe_max_hp
    foe_atk = int(data.get("foe_atk", 3 + tier * 2))
    foe_def = int(data.get("foe_def", maxi(tier - 1, 0)))
    heals_left = int(data.get("heals", 3))
    if data.has("seed"):
        rng.seed = int(data["seed"])
    else:
        rng.randomize()


func player_attack() -> Dictionary:
    var dmg := maxi(1, hero_atk + rng.randi_range(0, 3) - foe_def)
    var crit := rng.randf() < 0.12
    if crit:
        dmg = int(round(float(dmg) * 1.6))
    foe_hp = maxi(0, foe_hp - dmg)
    return {"damage": dmg, "crit": crit, "hp": foe_hp, "dead": foe_hp <= 0}


func foe_attack() -> Dictionary:
    var dmg := maxi(1, foe_atk + rng.randi_range(0, 2) - hero_def)
    hero_hp = maxi(0, hero_hp - dmg)
    return {"damage": dmg, "hp": hero_hp, "dead": hero_hp <= 0}


func player_heal() -> Dictionary:
    if heals_left <= 0:
        return {"ok": false, "healed": 0, "hp": hero_hp, "left": 0}
    heals_left -= 1
    var before := hero_hp
    var amount := 10 + hero_level * 3
    hero_hp = mini(hero_max_hp, hero_hp + amount)
    return {"ok": true, "healed": hero_hp - before, "hp": hero_hp, "left": heals_left}


func try_flee() -> Dictionary:
    return {"ok": rng.randf() < 0.55}


func xp_reward() -> int:
    return 6 + tier * 4
