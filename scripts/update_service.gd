extends Node

const BUILD_INFO_PATH := "res://build_info.json"
const MANIFEST_URL := "https://github.com/stxtxm/aube-fracturee/releases/download/apk-latest/version.json"
const APK_URL := "https://github.com/stxtxm/aube-fracturee/releases/download/apk-latest/aube-fracturee.apk"
const UPDATE_DIR := "user://updates"
const TEMP_PACK := "user://updates/download.pck"
const PENDING_PACK := "user://updates/pending.pck"
const PENDING_META := "user://updates/pending.json"

const REQUEST_HEADERS := [
    "User-Agent: aube-fracturee-updater",
    "Accept: application/json",
]

signal check_finished(result: Dictionary)
signal download_progress(received: int, total: int)
signal download_finished(ok: bool, message: String)

var http: HTTPRequest
var mode := ""
var downloading := false
var expected_size := 0
var local_info := {}
var download_manifest: Dictionary = {}

var _last_percent := -1


func _ready() -> void:
    set_process(false)
    local_info = read_build_info()
    _ensure_dir()
    http = HTTPRequest.new()
    http.timeout = 20.0
    http.request_completed.connect(_on_request_completed)
    add_child(http)


func check() -> void:
    if downloading or mode != "":
        return
    mode = "check"
    http.timeout = 20.0
    http.download_file = ""
    var url := "%s?t=%d" % [MANIFEST_URL, int(Time.get_unix_time_from_system())]
    var err := http.request(url, PackedStringArray(REQUEST_HEADERS))
    if err != OK:
        mode = ""
        check_finished.emit(_failure("Vérification impossible (%s)." % error_string(err)))


func _select_pck_url(remote: Dictionary) -> Dictionary:
    var local := current_build()
    var patch_url := str(remote.get("patch_url", ""))
    var patch_base := int(remote.get("patch_base_build", 0))
    var patch_sha := str(remote.get("patch_sha256", ""))
    if not patch_url.is_empty() and patch_base == local and not patch_sha.is_empty():
        return {
            "url": patch_url,
            "sha256": patch_sha,
            "size": int(remote.get("patch_size", 0)),
            "kind": "patch",
        }
    return {
        "url": str(remote.get("pck_url", "")),
        "sha256": str(remote.get("pck_sha256", "")),
        "size": int(remote.get("pck_size", 0)),
        "kind": "full",
    }


func download(remote: Dictionary) -> void:
    if downloading or mode != "":
        return
    if not pck_compatible(remote):
        download_finished.emit(false, "Un pack de mise à jour est disponible, mais il n'est pas compatible avec cette version installée. Utilise l'APK complet.")
        return
    var selected := _select_pck_url(remote)
    var url := str(selected.get("url", ""))
    if url.is_empty():
        download_finished.emit(false, "Aucun pack de mise à jour dans la publication.")
        return
    _ensure_dirs()
    if FileAccess.file_exists(TEMP_PACK):
        DirAccess.remove_absolute(ProjectSettings.globalize_path(TEMP_PACK))

    mode = "download"
    downloading = true
    download_manifest = remote.duplicate(true)
    download_manifest["_download_kind"] = str(selected.get("kind", "full"))
    download_manifest["_download_sha256"] = str(selected.get("sha256", ""))
    expected_size = int(selected.get("size", remote.get("pck_size", 0)))
    _last_percent = -1
    http.timeout = 180.0
    http.download_file = TEMP_PACK
    var err := http.request(url, PackedStringArray(REQUEST_HEADERS))
    if err != OK:
        downloading = false
        mode = ""
        http.download_file = ""
        download_finished.emit(false, "Téléchargement impossible (%s)." % error_string(err))
        return
    set_process(true)


func _process(_delta: float) -> void:
    if mode != "download" or http == null:
        return
    var total := expected_size
    if total <= 0:
        total = http.get_body_size()
    if total <= 0:
        return
    var received := http.get_downloaded_bytes()
    var percent := clampi(int(float(received) * 100.0 / float(total)), 0, 100)
    if percent != _last_percent:
        _last_percent = percent
        download_progress.emit(received, total)


func _on_request_completed(
    result: int,
    response_code: int,
    _headers: PackedStringArray,
    body: PackedByteArray
) -> void:
    if mode == "check":
        mode = ""
        if result != HTTPRequest.RESULT_SUCCESS:
            check_finished.emit(_failure("Vérification impossible · réseau indisponible."))
            return
        if response_code != 200:
            check_finished.emit(_failure("Publication injoignable (HTTP %d)." % response_code))
            return
        var remote := parse_manifest(body.get_string_from_utf8())
        if remote.is_empty():
            check_finished.emit(_failure("Fichier de version illisible."))
            return
        check_finished.emit({
            "ok": true,
            "available": is_newer(int(remote.get("build", 0)), current_build()),
            "error": "",
            "manifest": remote,
            "local_build": current_build(),
        })
        return

    if mode != "download":
        return

    set_process(false)
    mode = ""
    downloading = false
    http.download_file = ""

    if result != HTTPRequest.RESULT_SUCCESS or response_code != 200:
        _cleanup_temp()
        var reason := "réseau indisponible" if result != HTTPRequest.RESULT_SUCCESS else "HTTP %d" % response_code
        download_finished.emit(false, "Téléchargement interrompu (%s)." % reason)
        return

    var expected_hash := str(manifest_hash()).to_lower()
    var size := _file_size(TEMP_PACK)
    if expected_size > 0 and size != expected_size:
        _cleanup_temp()
        download_finished.emit(false, "Pack incomplet (%d / %d octets)." % [size, expected_size])
        return
    if not expected_hash.is_empty() and file_sha256(TEMP_PACK) != expected_hash:
        _cleanup_temp()
        download_finished.emit(false, "Pack corrompu · empreinte différente.")
        return

    var temp_path := ProjectSettings.globalize_path(TEMP_PACK)
    var final_path := ProjectSettings.globalize_path(PENDING_PACK)
    if FileAccess.file_exists(PENDING_PACK):
        DirAccess.remove_absolute(final_path)
    var move_error := DirAccess.rename_absolute(temp_path, final_path)
    if move_error != OK:
        _cleanup_temp()
        download_finished.emit(false, "Impossible d'enregistrer le pack (%s)." % error_string(move_error))
        return
    _write_pending_meta()
    download_finished.emit(true, "Mise à jour prête.")


# ---------------------------------------------------------------- état local

func current_build() -> int:
    return int(local_info.get("build", 0))


func pending_info() -> Dictionary:
    if not FileAccess.file_exists(PENDING_META):
        return {}
    var parsed = JSON.parse_string(FileAccess.get_file_as_string(PENDING_META))
    if typeof(parsed) != TYPE_DICTIONARY:
        return {}
    return parsed


func pending_build() -> int:
    return int(pending_info().get("build", 0))


func has_pending_restart() -> bool:
    return pending_build() > current_build()


# ---------------------------------------------------------------- outils

static func read_build_info() -> Dictionary:
    var fallback := {
        "build": 0,
        "sha": "dev",
        "built_at": "",
        "message": "Version locale, non publiée.",
    }
    if not FileAccess.file_exists(BUILD_INFO_PATH):
        return fallback
    var parsed = JSON.parse_string(FileAccess.get_file_as_string(BUILD_INFO_PATH))
    if typeof(parsed) != TYPE_DICTIONARY:
        return fallback

    var build_value = parsed.get("build", 0)
    var build := 0
    if typeof(build_value) == TYPE_INT or typeof(build_value) == TYPE_FLOAT:
        build = int(build_value)
    return {
        "build": maxi(build, 0),
        "sha": str(parsed.get("sha", "dev")),
        "built_at": str(parsed.get("built_at", "")),
        "message": str(parsed.get("message", "")),
    }


static func parse_manifest(text: String) -> Dictionary:
    var parsed = JSON.parse_string(text)
    if typeof(parsed) != TYPE_DICTIONARY:
        return {}

    var build_value = parsed.get("build", null)
    if not (typeof(build_value) == TYPE_INT or typeof(build_value) == TYPE_FLOAT):
        return {}
    var build := int(build_value)
    if build <= 0:
        return {}

    return {
        "build": build,
        "sha": str(parsed.get("sha", "")),
        "built_at": str(parsed.get("built_at", "")),
        "message": str(parsed.get("message", "")),
        "engine": str(parsed.get("engine", "")),
        "apk_url": str(parsed.get("apk_url", APK_URL)),
        "pck_url": str(parsed.get("pck_url", "")),
        "pck_size": int(parsed.get("pck_size", 0)),
        "pck_sha256": str(parsed.get("pck_sha256", "")),
    }


static func is_newer(remote_build: int, local_build: int) -> bool:
    return remote_build > local_build


static func engine_matches(manifest_engine: String) -> bool:
    if manifest_engine.is_empty():
        return true
    var info := Engine.get_version_info()
    var local := "%d.%d.%d" % [int(info.major), int(info.minor), int(info.patch)]
    return manifest_engine == local


static func pck_compatible(remote: Dictionary) -> bool:
    if str(remote.get("pck_url", "")).is_empty():
        return false
    return engine_matches(str(remote.get("engine", "")))


static func file_sha256(path: String) -> String:
    var file := FileAccess.open(path, FileAccess.READ)
    if file == null:
        return ""
    var context := HashingContext.new()
    context.start(HashingContext.HASH_SHA256)
    while file.get_position() < file.get_length():
        context.update(file.get_buffer(65536))
    file.close()
    return context.finish().hex_encode()


# ---------------------------------------------------------------- fichiers

func manifest_hash() -> String:
    return str(download_manifest.get("pck_sha256", ""))


func _failure(message: String) -> Dictionary:
    return {
        "ok": false,
        "available": false,
        "error": message,
        "manifest": {},
        "local_build": current_build(),
    }


func _ensure_dir() -> void:
    var root := DirAccess.open("user://")
    if root != null:
        root.make_dir_recursive("updates")


func _file_size(path: String) -> int:
    var file := FileAccess.open(path, FileAccess.READ)
    if file == null:
        return -1
    var size := int(file.get_length())
    file.close()
    return size


func _cleanup_temp() -> void:
    if FileAccess.file_exists(TEMP_PACK):
        DirAccess.remove_absolute(ProjectSettings.globalize_path(TEMP_PACK))


func _write_pending_meta() -> void:
    var meta := {
        "build": int(download_manifest.get("build", 0)),
        "sha": str(download_manifest.get("sha", "")),
        "message": str(download_manifest.get("message", "")),
        "installed_at": Time.get_datetime_string_from_system(true),
    }
    var file := FileAccess.open(PENDING_META, FileAccess.WRITE)
    if file != null:
        file.store_string(JSON.stringify(meta))
        file.close()
