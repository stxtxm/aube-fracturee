extends Node

# Scène de démarrage ultra-légère : garantit que UpdateBootstrap applique pending.pck
# AVANT le chargement de Main.tscn et de ses scripts/ressources.

const MAIN_SCENE_PATH := "res://scenes/IntroCinematic.tscn"


func _ready() -> void:
	_launch_main.call_deferred()


func _launch_main() -> void:
	var boot := get_node_or_null("/root/UpdateBootstrap")
	if boot != null and boot.has_method("ensure_pack_applied"):
		boot.ensure_pack_applied()
	var packed := ResourceLoader.load(MAIN_SCENE_PATH, "", ResourceLoader.CACHE_MODE_REPLACE) as PackedScene
	if packed != null:
		get_tree().change_scene_to_packed(packed)
	else:
		get_tree().change_scene_to_file(MAIN_SCENE_PATH)
