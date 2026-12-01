extends Node

const PENDING_PACK := "user://updates/pending.pck"
const PENDING_META := "user://updates/pending.json"
const ATTEMPTS := "user://updates/boot_attempts"
const FAILURE := "user://updates/last_boot_failure.json"
const BUILD_INFO_PATH := "res://build_info.json"
const BOOT_READY_SECONDS := 2.0
const MAX_ATTEMPTS := 2

var _pack_checked := false
var active_pack_applied := false
var active_pack_build := 0
var builtin_build := 0


func _ready() -> void:
	ensure_pack_applied()
	_schedule_confirm_boot()


func ensure_pack_applied() -> void:
	if _pack_checked:
		return
	_pack_checked = true
	_try_pending_pack()


func _try_pending_pack() -> void:
	builtin_build = _read_builtin_build()
	if not FileAccess.file_exists(PENDING_PACK):
		_write_attempts(0)
		return

	if _file_size(PENDING_PACK) <= 0:
		_discard_pending()
		return

	# Ne jamais charger un pack plus vieux ou égal à l'APK installé :
	# un ancien pending.pck survivant à une mise à jour APK casserait le jeu.
	var meta := _read_pending_meta()
	var pending_build := int(meta.get("build", 0))
	if pending_build <= 0 or pending_build <= builtin_build:
		_discard_pending()
		return

	var pack_engine := str(meta.get("engine", ""))
	if not pack_engine.is_empty() and pack_engine != _local_engine():
		_quarantine_pending("Le pack téléchargé correspond à un autre moteur (%s). Télécharge le nouvel APK." % pack_engine)
		return

	var attempts := _read_attempts() + 1
	_write_attempts(attempts)
	if attempts > MAX_ATTEMPTS:
		_quarantine_pending("Le pack téléchargé n'a pas démarré correctement. Il a été ignoré.")
		return
	if not ProjectSettings.load_resource_pack(PENDING_PACK, true):
		_quarantine_pending("Le pack téléchargé n'a pas pu être chargé. Il a été ignoré.")
		return
	active_pack_applied = true
	active_pack_build = pending_build


func confirm_boot_success() -> void:
	if FileAccess.file_exists(PENDING_PACK) and _read_attempts() > 0:
		_write_attempts(0)


func _schedule_confirm_boot() -> void:
	if not FileAccess.file_exists(PENDING_PACK):
		return
	var timer := get_tree().create_timer(BOOT_READY_SECONDS)
	timer.timeout.connect(func() -> void:
		if is_inside_tree():
			confirm_boot_success()
	)


func consume_failure_message() -> String:
	if not FileAccess.file_exists(FAILURE):
		return ""
	var text := FileAccess.get_file_as_string(FAILURE)
	DirAccess.remove_absolute(ProjectSettings.globalize_path(FAILURE))
	var parsed = JSON.parse_string(text)
	if typeof(parsed) == TYPE_DICTIONARY:
		return str(parsed.get("message", ""))
	return ""


func clear_attempts() -> void:
	_write_attempts(0)


func _quarantine_pending(message: String) -> void:
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path("user://updates"))
	var failure := FileAccess.open(FAILURE, FileAccess.WRITE)
	if failure != null:
		failure.store_string(JSON.stringify({
			"message": message,
			"at": Time.get_datetime_string_from_system(true),
		}))
		failure.close()
	_discard_pending()


func _discard_pending() -> void:
	active_pack_applied = false
	active_pack_build = 0
	for path in [PENDING_PACK, PENDING_META, ATTEMPTS]:
		if FileAccess.file_exists(path):
			DirAccess.remove_absolute(ProjectSettings.globalize_path(path))


func _read_attempts() -> int:
	if not FileAccess.file_exists(ATTEMPTS):
		return 0
	return int(FileAccess.get_file_as_string(ATTEMPTS).strip_edges())


func _write_attempts(value: int) -> void:
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path("user://updates"))
	var file := FileAccess.open(ATTEMPTS, FileAccess.WRITE)
	if file != null:
		file.store_string(str(value))
		file.close()


func _read_pending_meta() -> Dictionary:
	if not FileAccess.file_exists(PENDING_META):
		return {}
	var parsed = JSON.parse_string(FileAccess.get_file_as_string(PENDING_META))
	if typeof(parsed) != TYPE_DICTIONARY:
		return {}
	return parsed


func _read_builtin_build() -> int:
	if not FileAccess.file_exists(BUILD_INFO_PATH):
		return 0
	var parsed = JSON.parse_string(FileAccess.get_file_as_string(BUILD_INFO_PATH))
	if typeof(parsed) != TYPE_DICTIONARY:
		return 0
	return int(parsed.get("build", 0))


func _file_size(path: String) -> int:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return -1
	var size := int(file.get_length())
	file.close()
	return size


func _local_engine() -> String:
	var info := Engine.get_version_info()
	return "%d.%d.%d" % [int(info.major), int(info.minor), int(info.patch)]
