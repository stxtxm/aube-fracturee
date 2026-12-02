extends Node
## Autoload « Settings » : options du joueur, persistées dans user://settings.cfg.

signal changed(key: String)

const PATH := "user://settings.cfg"
const DEFAULTS := {
	"music_volume": 0.7,
	"sfx_volume": 0.9,
	"vibration": true,
	## Actions synchronisées réussies automatiquement (accessibilité).
	"timing_assist": false,
	## "auto" (affichées au toucher), "on" (toujours) ou "off".
	"touch_controls": "auto",
}

var path := PATH
var _values := DEFAULTS.duplicate()


func _ready() -> void:
	load_settings()


func get_value(key: String) -> Variant:
	return _values.get(key, DEFAULTS.get(key))


func set_value(key: String, value: Variant) -> void:
	if not DEFAULTS.has(key) or typeof(value) != typeof(DEFAULTS[key]):
		push_warning("Réglage invalide ignoré : %s" % key)
		return
	if _values[key] == value:
		return
	_values[key] = value
	save_settings()
	changed.emit(key)


func load_settings() -> void:
	_values = DEFAULTS.duplicate()
	var cfg := ConfigFile.new()
	if cfg.load(path) != OK:
		return
	for key in DEFAULTS:
		var value: Variant = cfg.get_value("options", key, DEFAULTS[key])
		# Un fichier modifié à la main ne doit jamais casser le jeu.
		if typeof(value) == typeof(DEFAULTS[key]):
			_values[key] = value


func save_settings() -> void:
	var cfg := ConfigFile.new()
	for key in _values:
		cfg.set_value("options", key, _values[key])
	if cfg.save(path) != OK:
		push_warning("Impossible d'enregistrer les réglages.")
