extends Node

const BUILD_INFO_PATH := "res://build_info.json"
const MANIFEST_URL := "https://github.com/stxtxm/aube-fracturee/releases/latest/download/version.json"
const APK_URL := "https://github.com/stxtxm/aube-fracturee/releases/latest/download/aube-fracturee.apk"
const APK_URL_PREFIX := "https://github.com/stxtxm/aube-fracturee/releases/"
const RPM_URL_PREFIX := "https://github.com/stxtxm/aube-fracturee/releases/"
const UPDATE_DIR := "user://updates"
const TEMP_PACK := "user://updates/download.pck"
const TEMP_APK := "user://updates/download.apk"
const TEMP_RPM := "user://updates/download.rpm"
const PENDING_PACK := "user://updates/pending.pck"
const PENDING_META := "user://updates/pending.json"
const DOWNLOADED_APK := "user://updates/update.apk"
const DOWNLOADED_APK_META := "user://updates/update.json"
const DOWNLOADED_RPM := "user://updates/update.rpm"
const DOWNLOADED_RPM_META := "user://updates/update-rpm.json"
const MAX_DOWNLOAD_SIZE := 512 * 1024 * 1024

const REQUEST_HEADERS := [
	"User-Agent: aube-fracturee-updater",
	"Accept: application/json",
]

signal check_finished(result: Dictionary)
signal download_progress(received: int, total: int)
signal download_finished(ok: bool, message: String)
signal install_finished(ok: bool, message: String)

var http: HTTPRequest
var mode := ""
var downloading := false
var expected_size := 0
var expected_sha256 := ""
var local_info := {}
var download_manifest: Dictionary = {}
var _last_percent := -1
var _silent_check := false
var _install_pid := -1


func _ready() -> void:
	set_process(false)
	local_info = read_build_info()
	_ensure_dir()
	http = HTTPRequest.new()
	http.use_threads = true
	http.timeout = 20.0
	http.body_size_limit = MAX_DOWNLOAD_SIZE
	http.request_completed.connect(_on_request_completed)
	add_child(http)


func current_build() -> int:
	return int(local_info.get("build", 0))


func current_version() -> String:
	return str(local_info.get("version", ""))


func check(silent: bool = false) -> void:
	if downloading or mode != "":
		return
	_silent_check = silent
	mode = "check"
	http.timeout = 20.0
	http.download_file = ""
	var url := "%s?t=%d" % [MANIFEST_URL, int(Time.get_unix_time_from_system())]
	var err := http.request(url, PackedStringArray(REQUEST_HEADERS))
	if err != OK:
		mode = ""
		var was_silent := _silent_check
		_silent_check = false
		check_finished.emit(_failure("Vérification impossible (%s)." % error_string(err), was_silent))


func download(remote: Dictionary) -> void:
	if downloading or mode != "":
		return
	if not pck_compatible(remote):
		download_finished.emit(false, "Cette mise à jour nécessite le paquet complet (RPM ou APK).")
		return
	var url := str(remote.get("pck_url", ""))
	if url.is_empty():
		download_finished.emit(false, "Aucun pack de mise à jour dans la publication.")
		return
	_ensure_dir()
	_cleanup_temp()
	_start_download("download", url, TEMP_PACK, int(remote.get("pck_size", 0)), str(remote.get("pck_sha256", "")), remote)


func download_apk(remote: Dictionary) -> void:
	if downloading or mode != "":
		return
	var url := str(remote.get("apk_url", APK_URL))
	var size := int(remote.get("apk_size", 0))
	var checksum := str(remote.get("apk_sha256", "")).to_lower()
	if not url.begins_with(APK_URL_PREFIX) or size <= 0 or size > MAX_DOWNLOAD_SIZE or not _is_sha256(checksum):
		download_finished.emit(false, "Manifeste APK incomplet ou non sécurisé.")
		return
	_ensure_dir()
	_cleanup_file(TEMP_APK)
	_start_download("apk", url, TEMP_APK, size, checksum, remote)


func download_rpm(remote: Dictionary) -> void:
	if downloading or mode != "":
		return
	if platform_name() != "linux":
		download_finished.emit(false, "La mise à jour RPM est réservée à Fedora.")
		return
	var url := str(remote.get("rpm_url", ""))
	var size := int(remote.get("rpm_size", 0))
	var checksum := str(remote.get("rpm_sha256", "")).to_lower()
	if not rpm_available_for_platform(remote, "linux"):
		download_finished.emit(false, "Manifeste RPM incomplet ou non sécurisé.")
		return
	_ensure_dir()
	_cleanup_file(TEMP_RPM)
	_start_download("rpm", url, TEMP_RPM, size, checksum, remote)


func rpm_available(remote: Dictionary) -> bool:
	return rpm_available_for_platform(remote, platform_name())


static func rpm_available_for_platform(remote: Dictionary, platform: String) -> bool:
	if platform != "linux":
		return false
	var url := str(remote.get("rpm_url", ""))
	var size := int(remote.get("rpm_size", 0))
	var checksum := str(remote.get("rpm_sha256", "")).to_lower()
	if not url.begins_with(RPM_URL_PREFIX):
		return false
	if size <= 0 or size > MAX_DOWNLOAD_SIZE:
		return false
	return _is_sha256(checksum)


func _start_download(
	download_mode: String,
	url: String,
	local_path: String,
	size: int,
	checksum: String,
	remote: Dictionary
) -> void:
	mode = download_mode
	downloading = true
	download_manifest = remote.duplicate(true)
	expected_size = size
	expected_sha256 = checksum.to_lower()
	_last_percent = -1
	http.timeout = 600.0 if download_mode != "download" else 180.0
	http.download_file = local_path
	var err := http.request(url, PackedStringArray(REQUEST_HEADERS))
	if err != OK:
		downloading = false
		mode = ""
		http.download_file = ""
		download_finished.emit(false, "Téléchargement impossible (%s)." % error_string(err))
		return
	set_process(true)


func _process(_delta: float) -> void:
	if _install_pid > 0:
		_poll_install()
	if (mode != "download" and mode != "apk" and mode != "rpm") or http == null:
		if _install_pid <= 0:
			set_process(false)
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


func _poll_install() -> void:
	if OS.is_process_running(_install_pid):
		return
	var code := OS.get_process_exit_code(_install_pid)
	_install_pid = -1
	if not downloading:
		set_process(false)
	if code == 0:
		_cleanup_file(DOWNLOADED_RPM)
		_cleanup_file(DOWNLOADED_RPM_META)
		install_finished.emit(true, "Mise à jour installée. Relance le jeu pour en profiter.")
	elif code == 126 or code == 127:
		install_finished.emit(false, "Installation annulée ou autorisation administrateur refusée.")
	else:
		install_finished.emit(false, "L'installation a échoué (code %d)." % code)


func _on_request_completed(
	result: int,
	response_code: int,
	_headers: PackedStringArray,
	body: PackedByteArray
) -> void:
	if mode == "check":
		mode = ""
		var was_silent := _silent_check
		_silent_check = false
		if result != HTTPRequest.RESULT_SUCCESS:
			check_finished.emit(_failure("Vérification impossible (%s)." % _http_result_text(result), was_silent))
			return
		if response_code != 200:
			check_finished.emit(_failure("Publication injoignable (HTTP %d)." % response_code, was_silent))
			return
		var remote := parse_manifest(body.get_string_from_utf8())
		if remote.is_empty():
			check_finished.emit(_failure("Fichier de version illisible.", was_silent))
			return
		check_finished.emit({
			"ok": true,
			"silent": was_silent,
			"available": is_newer(int(remote.get("build", 0)), current_build()),
			"error": "",
			"manifest": remote,
			"local_build": current_build(),
		})
		return

	if mode != "download" and mode != "apk" and mode != "rpm":
		return

	var is_apk := mode == "apk"
	var is_rpm := mode == "rpm"
	var is_package := is_apk or is_rpm
	var label := "RPM" if is_rpm else ("APK" if is_apk else "Pack")
	var temp_path := TEMP_APK if is_apk else (TEMP_RPM if is_rpm else TEMP_PACK)
	if _install_pid <= 0:
		set_process(false)
	mode = ""
	downloading = false
	http.download_file = ""

	if result != HTTPRequest.RESULT_SUCCESS or response_code != 200:
		_cleanup_file(temp_path)
		var reason := _http_result_text(result) if result != HTTPRequest.RESULT_SUCCESS else "HTTP %d" % response_code
		download_finished.emit(false, "Téléchargement interrompu (%s)." % reason)
		return

	var size := _file_size(temp_path)
	if expected_size > 0 and size != expected_size:
		_cleanup_file(temp_path)
		download_finished.emit(false, "%s incomplet (%d / %d octets)." % [label, size, expected_size])
		return
	if not expected_sha256.is_empty() and file_sha256(temp_path) != expected_sha256:
		_cleanup_file(temp_path)
		download_finished.emit(false, "Téléchargement corrompu · empreinte différente.")
		return

	var ready_path := DOWNLOADED_APK if is_apk else (DOWNLOADED_RPM if is_rpm else PENDING_PACK)
	var absolute_temp_path := ProjectSettings.globalize_path(temp_path)
	var final_path := ProjectSettings.globalize_path(ready_path)
	if FileAccess.file_exists(ready_path):
		var remove_error := DirAccess.remove_absolute(final_path)
		if remove_error != OK:
			_cleanup_file(temp_path)
			download_finished.emit(false, "Impossible de remplacer le fichier téléchargé (%s)." % error_string(remove_error))
			return
	var move_error := DirAccess.rename_absolute(absolute_temp_path, final_path)
	if move_error != OK:
		_cleanup_file(temp_path)
		download_finished.emit(false, "Impossible d'enregistrer le téléchargement (%s)." % error_string(move_error))
		return
	if is_package:
		var meta_path := DOWNLOADED_RPM_META if is_rpm else DOWNLOADED_APK_META
		if not _write_downloaded_package_meta(meta_path):
			_cleanup_file(ready_path)
			download_finished.emit(false, "Impossible d'enregistrer les informations du paquet téléchargé.")
			return
		download_finished.emit(true, "%s téléchargé et vérifié. Appuie sur Installer pour continuer." % label)
	else:
		_write_pending_meta()
		download_finished.emit(true, "Mise à jour prête. Relance le jeu pour l'appliquer.")


# ---------------------------------------------------------------- état local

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
	return FileAccess.file_exists(PENDING_PACK) and _file_size(PENDING_PACK) > 0 and pending_build() > current_build()


func downloaded_apk_info() -> Dictionary:
	return _read_json(DOWNLOADED_APK_META)


func downloaded_rpm_info() -> Dictionary:
	return _read_json(DOWNLOADED_RPM_META)


func has_downloaded_apk() -> bool:
	return _has_downloaded_package(DOWNLOADED_APK, DOWNLOADED_APK_META)


func has_downloaded_rpm() -> bool:
	return _has_downloaded_package(DOWNLOADED_RPM, DOWNLOADED_RPM_META)


func _has_downloaded_package(package_path: String, meta_path: String) -> bool:
	if not FileAccess.file_exists(package_path) or _file_size(package_path) <= 0:
		return false
	var info := _read_json(meta_path)
	if info.is_empty():
		return false
	if int(info.get("build", 0)) <= current_build():
		_cleanup_file(package_path)
		_cleanup_file(meta_path)
		return false
	return true


func install_downloaded_apk() -> String:
	if not OS.has_feature("android"):
		return "unsupported"
	if not has_downloaded_apk():
		return "missing"
	var info := downloaded_apk_info()
	if _file_size(DOWNLOADED_APK) != int(info.get("apk_size", 0)):
		return "corrupt"
	if file_sha256(DOWNLOADED_APK) != str(info.get("apk_sha256", "")):
		return "corrupt"
	if not Engine.has_singleton("ApkInstaller"):
		return "plugin_missing"
	var installer: Object = Engine.get_singleton("ApkInstaller")
	var method_name := installer_method_name(installer)
	if method_name.is_empty():
		return "plugin_incompatible"
	return str(installer.call(method_name, ProjectSettings.globalize_path(DOWNLOADED_APK)))


func is_installing() -> bool:
	return _install_pid > 0


func install_downloaded_rpm() -> String:
	if _install_pid > 0:
		return "started"
	if platform_name() != "linux":
		return "unsupported"
	if FileAccess.file_exists("/run/ostree-booted"):
		return "ostree"
	if not has_downloaded_rpm():
		return "missing"
	var info := downloaded_rpm_info()
	if _file_size(DOWNLOADED_RPM) != int(info.get("rpm_size", 0)):
		return "corrupt"
	if file_sha256(DOWNLOADED_RPM) != str(info.get("rpm_sha256", "")).to_lower():
		return "corrupt"
	var path := ProjectSettings.globalize_path(DOWNLOADED_RPM)
	if FileAccess.file_exists("/usr/bin/pkexec") and FileAccess.file_exists("/usr/bin/dnf"):
		var pid := OS.create_process(
			"/usr/bin/pkexec",
			PackedStringArray(["/usr/bin/dnf", "install", "-y", "--nogpgcheck", path])
		)
		if pid > 0:
			_install_pid = pid
			set_process(true)
			return "started"
		return "failed"
	if FileAccess.file_exists("/usr/bin/xdg-open"):
		var open_pid := OS.create_process("/usr/bin/xdg-open", PackedStringArray([path]))
		return "opened" if open_pid > 0 else "failed"
	return "no_installer"


static func installer_method_name(installer: Object) -> String:
	# Android's JNISingleton stores Java methods separately from Object.has_method().
	if bool(installer.call("has_java_method", "installApk")):
		return "installApk"
	if bool(installer.call("has_java_method", "install_apk")):
		return "install_apk"
	return ""


func clear_pending() -> void:
	for path in [PENDING_PACK, PENDING_META, "user://updates/boot_attempts"]:
		if FileAccess.file_exists(path):
			DirAccess.remove_absolute(ProjectSettings.globalize_path(path))


# ---------------------------------------------------------------- outils statiques

static func _http_result_text(result: int) -> String:
	match result:
		HTTPRequest.RESULT_CANT_CONNECT:
			return "connexion impossible"
		HTTPRequest.RESULT_CANT_RESOLVE:
			return "résolution DNS impossible"
		HTTPRequest.RESULT_CONNECTION_ERROR:
			return "erreur de connexion"
		HTTPRequest.RESULT_TLS_HANDSHAKE_ERROR:
			return "erreur TLS"
		HTTPRequest.RESULT_NO_RESPONSE:
			return "pas de réponse"
		HTTPRequest.RESULT_BODY_SIZE_LIMIT_EXCEEDED:
			return "taille dépassée"
		HTTPRequest.RESULT_REQUEST_FAILED:
			return "requête échouée"
		HTTPRequest.RESULT_REDIRECT_LIMIT_REACHED:
			return "trop de redirections"
		HTTPRequest.RESULT_TIMEOUT:
			return "délai dépassé"
		_:
			return "erreur réseau (%d)" % result


static func read_build_info() -> Dictionary:
	var fallback := {
		"version": "",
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
		"version": str(parsed.get("version", "")),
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
		"version": str(parsed.get("version", "")),
		"sha": str(parsed.get("sha", "")),
		"built_at": str(parsed.get("built_at", "")),
		"message": str(parsed.get("message", "")),
		"engine": str(parsed.get("engine", "")),
		"apk_url": str(parsed.get("apk_url", APK_URL)),
		"apk_size": int(parsed.get("apk_size", 0)),
		"apk_sha256": str(parsed.get("apk_sha256", "")).to_lower(),
		"pck_url": str(parsed.get("pck_url", "")),
		"pck_size": int(parsed.get("pck_size", 0)),
		"pck_sha256": str(parsed.get("pck_sha256", "")),
		"rpm_url": str(parsed.get("rpm_url", "")),
		"rpm_size": int(parsed.get("rpm_size", 0)),
		"rpm_sha256": str(parsed.get("rpm_sha256", "")).to_lower(),
		"rpm_filename": str(parsed.get("rpm_filename", "")),
	}


static func is_newer(remote_build: int, local_build: int) -> bool:
	return remote_build > local_build


static func engine_matches(manifest_engine: String) -> bool:
	if manifest_engine.is_empty():
		return true
	var info := Engine.get_version_info()
	var local := "%d.%d.%d" % [int(info.major), int(info.minor), int(info.patch)]
	return manifest_engine == local


static func platform_name() -> String:
	if OS.has_feature("android"):
		return "android"
	if OS.has_feature("linux"):
		return "linux"
	if OS.has_feature("windows"):
		return "windows"
	if OS.has_feature("macos"):
		return "macos"
	if OS.has_feature("web"):
		return "web"
	return "other"


static func pck_compatible(remote: Dictionary) -> bool:
	return pck_compatible_for_platform(remote, platform_name())


static func pck_compatible_for_platform(remote: Dictionary, platform: String) -> bool:
	# Le PCK publié est exporté pour Android (textures ETC2/ASTC). Android et
	# Fedora utilisent un paquet complet ; les autres bureaux gardent le delta.
	if platform == "android" or platform == "linux":
		return false
	if str(remote.get("pck_url", "")).is_empty():
		return false
	return engine_matches(str(remote.get("engine", "")))


static func file_sha256(path: String) -> String:
	return FileAccess.get_sha256(path)


static func _is_sha256(value: String) -> bool:
	if value.length() != 64:
		return false
	for character in value:
		if not "0123456789abcdef".contains(character):
			return false
	return true


# ---------------------------------------------------------------- fichiers

func _failure(message: String, silent: bool = false) -> Dictionary:
	return {
		"ok": false,
		"silent": silent,
		"available": false,
		"error": message,
		"manifest": {},
		"local_build": current_build(),
	}


func _ensure_dir() -> void:
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(UPDATE_DIR))


func _file_size(path: String) -> int:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return -1
	var size := int(file.get_length())
	file.close()
	return size


func _cleanup_temp() -> void:
	_cleanup_file(TEMP_PACK)


func _cleanup_file(path: String) -> void:
	if FileAccess.file_exists(path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(path))


func _write_pending_meta() -> void:
	var meta := {
		"build": int(download_manifest.get("build", 0)),
		"version": str(download_manifest.get("version", "")),
		"sha": str(download_manifest.get("sha", "")),
		"engine": str(download_manifest.get("engine", "")),
		"pck_sha256": expected_sha256,
		"message": str(download_manifest.get("message", "")),
		"installed_at": Time.get_datetime_string_from_system(true),
	}
	var file := FileAccess.open(PENDING_META, FileAccess.WRITE)
	if file != null:
		file.store_string(JSON.stringify(meta))
		file.close()


func _read_json(path: String) -> Dictionary:
	if not FileAccess.file_exists(path):
		return {}
	var parsed = JSON.parse_string(FileAccess.get_file_as_string(path))
	if typeof(parsed) != TYPE_DICTIONARY:
		return {}
	return parsed


func _write_downloaded_package_meta(meta_path: String) -> bool:
	var file := FileAccess.open(meta_path, FileAccess.WRITE)
	if file == null:
		return false
	file.store_string(JSON.stringify(download_manifest))
	file.close()
	return true
