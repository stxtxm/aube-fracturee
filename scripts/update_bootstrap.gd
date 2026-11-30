extends Node

const PENDING_PACK := "user://updates/pending.pck"
const PENDING_META := "user://updates/pending.json"
const ATTEMPTS := "user://updates/boot_attempts"
const FAILURE := "user://updates/last_boot_failure.json"
const BOOT_READY_SECONDS := 8.0
const MAX_ATTEMPTS := 2


func _ready() -> void:
	_confirm_pack_boot()
	_try_pending_pack()


func _try_pending_pack() -> void:
	if not FileAccess.file_exists(PENDING_PACK):
		_write_attempts(0)
		return
	var attempts := _read_attempts() + 1
	_write_attempts(attempts)
	if attempts > MAX_ATTEMPTS:
		_quarantine_pending("Le pack téléchargé n'a pas démarré correctement. Il a été ignoré.")
		return
	if not ProjectSettings.load_resource_pack(PENDING_PACK, true):
		_quarantine_pending("Le pack téléchargé n'a pas pu être chargé. Il a été ignoré.")


func _confirm_pack_boot() -> void:
	if not FileAccess.file_exists(PENDING_PACK):
		return
	var timer := get_tree().create_timer(BOOT_READY_SECONDS)
	timer.timeout.connect(func() -> void:
		if is_inside_tree() and FileAccess.file_exists(PENDING_PACK):
			_write_attempts(0)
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
