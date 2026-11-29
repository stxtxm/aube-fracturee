extends RefCounted

var id: String = ""
var display_name: String = ""
var short_name: String = ""
var role: String = ""
var is_enemy: bool = false
var portrait: String = ""
var max_hp: int = 1
var hp: int = 1
var max_mp: int = 0
var mp: int = 0
var atk: int = 1
var defense: int = 0
var speed: int = 1
var guarding: bool = false
var skills: Array = []
var level: int = 1


func _init(data: Dictionary) -> void:
    id = str(data.get("id", "unit"))
    display_name = str(data.get("name", id))
    short_name = str(data.get("short_name", display_name))
    role = str(data.get("role", ""))
    is_enemy = bool(data.get("is_enemy", false))
    portrait = str(data.get("portrait", ""))
    max_hp = int(data.get("max_hp", 1))
    hp = max_hp
    max_mp = int(data.get("max_mp", 0))
    mp = max_mp
    atk = int(data.get("atk", 1))
    defense = int(data.get("defense", 0))
    speed = int(data.get("speed", 1))
    level = int(data.get("level", 1))
    skills = data.get("skills", []).duplicate(true)


func is_alive() -> bool:
    return hp > 0


func hp_ratio() -> float:
    if max_hp <= 0:
        return 0.0
    return clamp(float(hp) / float(max_hp), 0.0, 1.0)


func mp_ratio() -> float:
    if max_mp <= 0:
        return 0.0
    return clamp(float(mp) / float(max_mp), 0.0, 1.0)
