extends "res://tests/lib/test_case.gd"
## Manifeste de mise à jour, règles par plateforme et installation RPM Fedora.

const UpdateService = preload("res://scripts/update_service.gd")
const UpdatePanel = preload("res://scripts/update_panel.gd")


class InstallerSingletonMock extends RefCounted:
	var java_methods: Array[String] = []

	func has_java_method(method_name: String) -> bool:
		return java_methods.has(method_name)


func test_android_singleton_method_detection() -> void:
	var installer := InstallerSingletonMock.new()
	installer.java_methods.assign(["installApk", "install_apk"])
	eq(UpdateService.installer_method_name(installer), "installApk", "nom Java prioritaire")

	installer.java_methods.assign(["install_apk"])
	eq(UpdateService.installer_method_name(installer), "install_apk", "alias Java de secours")

	installer.java_methods.clear()
	eq(UpdateService.installer_method_name(installer), "", "singleton sans méthode d'installation")

func test_rpm_manifest_and_platform_rules() -> void:
	var checksum := "a".repeat(64)
	var manifest := UpdateService.parse_manifest(JSON.stringify({
		"build": 42,
		"version": "0.11.0",
		"rpm_url": "https://github.com/stxtxm/aube-fracturee/releases/download/v0.11.0/aube-fracturee-0.11.0-42.fc44.x86_64.rpm",
		"rpm_size": 1234,
		"rpm_sha256": checksum.to_upper(),
		"rpm_filename": "aube-fracturee-0.11.0-42.fc44.x86_64.rpm",
	}))
	eq(int(manifest.get("build", 0)), 42, "build RPM conservé")
	eq(int(manifest.get("rpm_size", 0)), 1234, "taille RPM conservée")
	eq(str(manifest.get("rpm_sha256", "")), checksum, "empreinte RPM normalisée")
	ok(UpdateService.rpm_available_for_platform(manifest, "linux"), "RPM utilisable sous Fedora")
	ok(not UpdateService.rpm_available_for_platform(manifest, "android"), "RPM refusé sous Android")
	ok(not UpdateService.rpm_available_for_platform(manifest, "windows"), "RPM refusé sous Windows")

	var foreign := manifest.duplicate(true)
	foreign["rpm_url"] = "https://github.com/autre/depot/releases/download/v0.11.0/a.rpm"
	ok(not UpdateService.rpm_available_for_platform(foreign, "linux"), "dépôt étranger refusé")

	var unsigned := manifest.duplicate(true)
	unsigned["rpm_sha256"] = "abc"
	ok(not UpdateService.rpm_available_for_platform(unsigned, "linux"), "empreinte invalide refusée")

	var empty_size := manifest.duplicate(true)
	empty_size["rpm_size"] = 0
	ok(not UpdateService.rpm_available_for_platform(empty_size, "linux"), "taille nulle refusée")

	var minimal := UpdateService.parse_manifest(JSON.stringify({"build": 3}))
	eq(str(minimal.get("rpm_url", "x")), "", "RPM absent par défaut")
	eq(int(minimal.get("rpm_size", -1)), 0, "taille RPM par défaut")


func test_rpm_install_never_starts_without_a_package() -> void:
	var service: Node = add(UpdateService.new())
	if bool(service.has_downloaded_rpm()):
		# Un paquet réel dort dans user:// sur cette machine : on ne lance rien.
		return
	var status := str(service.install_downloaded_rpm())
	ok(
		status in ["missing", "unsupported", "ostree"],
		"installation refusée sans paquet vérifié (obtenu : %s)" % status
	)
	eq(int(service.get("_install_pid")), -1, "aucun processus d'installation créé")
	not bool(service.is_installing())


func test_pck_delta_is_disabled_on_fedora() -> void:
	var remote := {
		"pck_url": "https://github.com/stxtxm/aube-fracturee/releases/download/v0.11.0/aube-fracturee.pck",
		"engine": "",
	}
	ok(not UpdateService.pck_compatible_for_platform(remote, "linux"), "Fedora utilise le RPM, pas le PCK")
	ok(not UpdateService.pck_compatible_for_platform(remote, "android"), "Android utilise l'APK, pas le PCK")
	ok(UpdateService.pck_compatible_for_platform(remote, "windows"), "le delta reste disponible sur les autres bureaux")


func test_panel_offers_only_what_can_be_done() -> void:
	var panel: UpdatePanel = add(UpdatePanel.new())
	var remote := {"version": "9.9.9", "build": 999, "message": "Du neuf", "rpm_size": 5 * 1048576}
	panel.show_available(remote, "Installée", false, true)
	eq(panel.primary_button.text, "Télécharger (5.0 Mo)", "le poids est annoncé")
	contains(panel.info_label.text, "build 999", "le build publié est affiché")
	panel.show_available(remote, "Installée", false, false)
	ok(not panel.primary_button.visible, "pas de bouton quand ce système ne peut pas télécharger")
	panel.show_package_downloading(remote, "rpm")
	panel.set_download_progress(1048576, 4194304)
	eq(panel.state, "rpm_downloading", "le type de paquet est gardé")
	eq(int(panel.progress.value), 25, "la barre avance")
	panel.show_package_install_status("", remote, "rpm")
	ok(panel.primary_button.visible and not panel.check_button.visible, "il ne reste qu'à installer")
	panel.show_latest(remote, "Installée")
	ok(not panel.primary_button.visible and not panel.progress.visible, "à jour : rien à télécharger")
