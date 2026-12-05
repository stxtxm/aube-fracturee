extends CanvasLayer
## Relie le service de mise à jour (téléchargement PCK/APK/RPM) à son panneau.
## Extrait tel quel de l'ancien overworld.gd : le jeu l'instancie une fois
## (game_root.gd) et l'ouvre depuis l'écran titre ou le menu Options.

signal badge_changed(text: String)

const UpdateService = preload("res://scripts/update_service.gd")
const UpdatePanel = preload("res://scripts/update_panel.gd")
const APK_READY := "Un APK téléchargé est prêt. Appuie sur Installer pour continuer."
const RPM_READY := "Un paquet RPM téléchargé est prêt. Appuie sur Installer pour continuer."

var update_service
var update_panel
var _startup_check_done := false


func _ready() -> void:
	layer = 95
	process_mode = Node.PROCESS_MODE_ALWAYS
	update_service = UpdateService.new()
	add_child(update_service)
	update_panel = UpdatePanel.new()
	add_child(update_panel)
	update_service.check_finished.connect(_on_check_finished)
	update_service.download_progress.connect(update_panel.set_download_progress)
	update_service.download_finished.connect(_on_download_finished)
	update_service.install_finished.connect(_on_install_finished)
	update_panel.check_requested.connect(_on_check_requested)
	update_panel.download_requested.connect(_on_download_requested)
	update_panel.apk_download_requested.connect(_on_apk_download_requested)
	update_panel.apk_install_requested.connect(_on_apk_install_requested)
	update_panel.rpm_download_requested.connect(_on_rpm_download_requested)
	update_panel.rpm_install_requested.connect(_on_rpm_install_requested)
	update_panel.quit_requested.connect(_on_quit_requested)


func is_open() -> bool:
	return update_panel != null and update_panel.is_open()


func version_text() -> String:
	var ver: String = str(update_service.current_version())
	var build: int = int(update_service.current_build())
	if not ver.is_empty() and build > 0:
		return "v%s · b%d" % [ver, build]
	if not ver.is_empty():
		return "v%s" % ver
	return "build %d" % build if build > 0 else ""


## À appeler une fois l'écran titre affiché : confirme le démarrage du patch
## et lance une vérification silencieuse.
func on_game_started() -> void:
	var boot := get_node_or_null("/root/UpdateBootstrap")
	if boot != null:
		if boot.has_method("confirm_boot_success"):
			boot.confirm_boot_success()
		if boot.has_method("consume_failure_message"):
			var msg := str(boot.consume_failure_message())
			if not msg.is_empty():
				Game.notify(msg, "gear")
				update_panel.show_error(msg)
	if _show_downloaded_package():
		pass
	elif update_service.has_pending_restart():
		update_panel.show_pending(update_service.pending_info(), _installed_label())
	if _startup_check_done or OS.has_feature("editor") or DisplayServer.get_name() == "headless":
		return
	_startup_check_done = true
	if not update_service.has_pending_restart() and not _has_downloaded_package():
		update_service.check(true)


func open() -> void:
	if update_panel.is_open():
		update_panel.close_panel()
		return
	if update_service.is_installing():
		update_panel.show_install_running()
		return
	if update_service.has_pending_restart():
		update_panel.show_pending(update_service.pending_info(), _installed_label())
		return
	if _show_downloaded_package():
		return
	update_panel.show_checking(_installed_label())
	update_service.check(false)


func _on_check_requested() -> void:
	update_panel.show_checking(_installed_label())
	update_service.check(false)


func _on_check_finished(result: Dictionary) -> void:
	if not bool(result.get("ok", false)):
		if update_panel.is_open():
			update_panel.show_error(str(result.get("error", "Erreur inconnue.")))
		elif not bool(result.get("silent", false)):
			Game.notify(str(result.get("error", "Vérification impossible.")), "gear")
		return
	var remote: Dictionary = result.get("manifest", {})
	if not bool(result.get("available", false)):
		if update_panel.is_open():
			update_panel.show_latest(remote, _installed_label())
		return
	if update_service.has_pending_restart():
		if update_panel.is_open():
			update_panel.show_pending(update_service.pending_info(), _installed_label())
		else:
			Game.notify("Mise à jour prête · relance le jeu.", "gear")
		return
	if _has_downloaded_package():
		if update_panel.is_open():
			_show_downloaded_package()
		else:
			Game.notify("Une mise à jour téléchargée est prête à être installée.", "gear")
		return
	if update_panel.is_open():
		update_panel.show_available(
			remote,
			_installed_label(),
			update_service.pck_compatible(remote),
			update_service.rpm_available(remote)
		)
	else:
		var build := int(remote.get("build", 0))
		badge_changed.emit("MAJ %d" % build)
		Game.notify("Mise à jour build %d disponible." % build, "gear")


func _on_download_requested() -> void:
	var remote: Dictionary = update_panel.manifest.duplicate(true)
	if remote.is_empty():
		return
	update_panel.show_downloading(remote)
	update_service.download(remote)


func _on_apk_download_requested() -> void:
	var remote: Dictionary = update_panel.manifest.duplicate(true)
	update_panel.show_package_downloading(remote, "apk")
	update_service.download_apk(remote)


func _on_rpm_download_requested() -> void:
	var remote: Dictionary = update_panel.manifest.duplicate(true)
	if remote.is_empty():
		return
	update_panel.show_package_downloading(remote, "rpm")
	update_service.download_rpm(remote)


func _on_apk_install_requested() -> void:
	var status := ""
	match str(update_service.install_downloaded_apk()):
		"started":
			status = "La mise à jour est transmise à Android. Confirme l'installation pour terminer."
		"started_fallback":
			status = "Android prépare l'installation. Confirme-la dans la fenêtre système."
		"permission_required":
			status = "Autorise les installations depuis Aube Fracturée dans les réglages, puis reviens appuyer sur Installer."
		"missing":
			status = "APK introuvable. Télécharge de nouveau la mise à jour."
		"corrupt":
			status = "L'APK a changé ou est incomplet. Télécharge de nouveau la mise à jour."
		"plugin_missing":
			status = "Cette version ne contient pas l'installateur Android. Installe une fois le dernier APK manuellement ; les prochaines mises à jour pourront s'installer ici."
		"plugin_incompatible":
			status = "L'installateur Android de cette version est incompatible. Installe le dernier APK manuellement pour rétablir les mises à jour intégrées."
		"unsupported":
			status = "L'installation intégrée est disponible uniquement sur Android."
		_:
			status = "Impossible d'ouvrir l'installateur Android."
	update_panel.show_package_install_status(status, {}, "apk")


func _on_rpm_install_requested() -> void:
	if update_service.is_installing():
		update_panel.show_install_running()
		return
	match str(update_service.install_downloaded_rpm()):
		"started":
			update_panel.show_install_running()
		"opened":
			update_panel.show_install_manual("Le paquet a été ouvert dans l'installateur du système. Confirme l'installation, puis relance le jeu.")
		"ostree":
			update_panel.show_install_error("Ce système Fedora est immuable (Atomic). Installe le RPM avec rpm-ostree puis redémarre.")
		"missing":
			update_panel.show_install_error("RPM introuvable. Télécharge de nouveau la mise à jour.")
		"corrupt":
			update_panel.show_install_error("Le RPM a changé ou est incomplet. Télécharge de nouveau la mise à jour.")
		"no_installer":
			update_panel.show_install_error("Ni pkexec/dnf ni xdg-open n'ont été trouvés. Installe le RPM manuellement.")
		"unsupported":
			update_panel.show_install_error("L'installation RPM est disponible uniquement sous Fedora.")
		_:
			update_panel.show_install_error("Impossible de lancer l'installation du RPM.")


func _on_install_finished(ok: bool, message: String) -> void:
	if ok:
		update_panel.show_install_done(message)
		Game.notify("Mise à jour installée · relance le jeu.", "gear")
	else:
		update_panel.show_install_error(message)
		Game.notify("Installation impossible.", "gear")


func _on_download_finished(ok: bool, message: String) -> void:
	if ok:
		if update_panel.state == "apk_downloading":
			update_panel.show_package_install_status("APK vérifié. Appuie sur Installer pour continuer.", update_panel.manifest, "apk")
		elif update_panel.state == "rpm_downloading":
			update_panel.show_package_install_status("RPM vérifié. Appuie sur Installer pour continuer.", update_panel.manifest, "rpm")
		else:
			update_panel.show_downloaded(update_panel.manifest)
			Game.notify("Mise à jour prête · relance pour l'appliquer.", "gear")
	elif update_panel.is_open() or update_panel.state == "downloading":
		update_panel.show_error(message)
	else:
		Game.notify(message, "gear")


func _has_downloaded_package() -> bool:
	return update_service.has_downloaded_apk() or update_service.has_downloaded_rpm()


func _show_downloaded_package() -> bool:
	if update_service.has_downloaded_apk():
		update_panel.show_package_install_status(APK_READY, update_service.downloaded_apk_info(), "apk")
		return true
	if update_service.has_downloaded_rpm():
		update_panel.show_package_install_status(RPM_READY, update_service.downloaded_rpm_info(), "rpm")
		return true
	return false


func _on_quit_requested() -> void:
	if update_service.has_pending_restart():
		var boot := get_node_or_null("/root/UpdateBootstrap")
		if boot != null and boot.has_method("clear_attempts"):
			boot.clear_attempts()
	if OS.has_feature("android") or OS.has_feature("web"):
		await get_tree().process_frame
		OS.kill(OS.get_process_id())
		return
	OS.set_restart_on_exit(true, OS.get_cmdline_user_args())
	get_tree().quit()


func _installed_label() -> String:
	var build: int = update_service.current_build()
	var ver: String = update_service.current_version()
	var boot := get_node_or_null("/root/UpdateBootstrap")
	var patch_note := " · patch actif" if boot != null and bool(boot.get("active_pack_applied")) else ""
	if not ver.is_empty():
		return "Version %s (build %d%s)" % [ver, build, patch_note]
	return "Build installé : %d%s" % [build, patch_note]
