extends Node

const BUILD_INFO_PATH := "res://build_info.json"
const PENDING_PACK := "user://updates/pending.pck"
const PENDING_META := "user://updates/pending.json"
const ATTEMPTS := "user://updates/boot_attempts"
const FAILURE := "user://updates/last_failure"

var applied_build := 0


func _ready() -> void:
    if DisplayServer.get_name() == "headless" or OS.has_feature("editor"):
        return
    if not FileAccess.file_exists(PENDING_PACK) or not FileAccess.file_exists(PENDING_META):
        return

    var parsed = JSON.parse_string(FileAccess.get_file_as_string(PENDING_META))
    if typeof(parsed) != TYPE_DICTIONARY:
        _discard(0)
        return
    var build := int(parsed.get("build", 0))
    var base_build := _read_base_build()
    if build <= base_build:
        _discard(0)
        return

    # Un seul essai : si le jeu ne démarre pas correctement, on revient à l'APK.
    if _read_int(ATTEMPTS) >= 1:
        _discard(build)
        return
    _write_int(ATTEMPTS, 1)

    if ProjectSettings.load_resource_pack(PENDING_PACK, true):
        applied_build = build
    else:
        _discard(build)


func confirm_boot() -> void:
    if applied_build <= 0:
        return
    if FileAccess.file_exists(ATTEMPTS):
        DirAccess.remove_absolute(ProjectSettings.globalize_path(ATTEMPTS))


func was_applied() -> bool:
    return applied_build > 0


func take_failure() -> int:
    if not FileAccess.file_exists(FAILURE):
        return 0
    var build := _read_int(FAILURE)
    DirAccess.remove_absolute(ProjectSettings.globalize_path(FAILURE))
    return build


func _read_base_build() -> int:
    # Lu en tant que fichier brut : le cache de ressources ne doit pas figer
    # le numéro de build avant le montage du pack.
    if not FileAccess.file_exists(BUILD_INFO_PATH):
        return 0
    var parsed = JSON.parse_string(FileAccess.get_file_as_string(BUILD_INFO_PATH))
    if typeof(parsed) != TYPE_DICTIONARY:
        return 0
    return int(parsed.get("build", 0))


func _discard(build: int) -> void:
    if build > 0:
        _write_int(FAILURE, build)
    for path in [PENDING_PACK, PENDING_META, ATTEMPTS]:
        if FileAccess.file_exists(path):
            DirAccess.remove_absolute(ProjectSettings.globalize_path(path))


func _read_int(path: String) -> int:
    if not FileAccess.file_exists(path):
        return 0
    return int(FileAccess.get_file_as_string(path).strip_edges())


func _write_int(path: String, value: int) -> void:
    var file := FileAccess.open(path, FileAccess.WRITE)
    if file != null:
        file.store_string(str(value))
        file.close()
