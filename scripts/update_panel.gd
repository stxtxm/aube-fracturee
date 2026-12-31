extends Control

signal check_requested
signal download_requested
signal apk_download_requested
signal apk_install_requested
signal rpm_download_requested
signal rpm_install_requested
signal quit_requested
signal panel_closed

const UI = preload("res://engine/ui/ui_theme.gd")

var overlay: ColorRect
var _center: CenterContainer
var panel: PanelContainer
var _column: VBoxContainer
var eyebrow: Label
var title: Label
var info_label: Label
var notes_label: Label
var status_label: Label
var progress: ProgressBar
var primary_button: Button
var check_button: Button
var close_button: Button
var toast: PanelContainer
var toast_label: Label
var toast_timer: Timer

var state := "idle"
var manifest: Dictionary = {}
var _toast_tween: Tween = null
var _focus_before: Control


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	theme = UI.build()
	resized.connect(_layout)
	_build_overlay()
	_build_toast()
	_layout()


func is_open() -> bool:
	return overlay != null and overlay.visible


## Au clavier et à la manette, le panneau prend la sélection, puis la rend en se fermant.
func _on_visibility_changed() -> void:
	if overlay.visible:
		_focus_before = get_viewport().gui_get_focus_owner()
		close_button.grab_focus.call_deferred()
	elif is_instance_valid(_focus_before) and _focus_before.is_visible_in_tree():
		_focus_before.grab_focus()


func _input(event: InputEvent) -> void:
	if is_open() and (event.is_action_pressed("cancel") or event.is_action_pressed("menu")):
		get_viewport().set_input_as_handled()
		close_panel()


func blocks_gameplay() -> bool:
	return is_open()


func _build_overlay() -> void:
	overlay = ColorRect.new()
	overlay.color = Color(UI.NIGHT, 0.86)
	overlay.mouse_filter = Control.MOUSE_FILTER_STOP
	overlay.visible = false
	overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	overlay.visibility_changed.connect(_on_visibility_changed)
	add_child(overlay)

	_center = CenterContainer.new()
	_center.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	overlay.add_child(_center)

	panel = PanelContainer.new()
	panel.add_theme_stylebox_override("panel", UI.panel_style(UI.PANEL, UI.BORDER, 16, 3, 0.98))
	_center.add_child(panel)

	_column = VBoxContainer.new()
	_column.add_theme_constant_override("separation", 10)
	_column.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	panel.add_child(_column)

	eyebrow = _label("MISE À JOUR", 14, UI.ACCENT)
	_column.add_child(eyebrow)

	title = _label("RECHERCHE…", 24, UI.TEXT)
	_column.add_child(title)

	info_label = _label("", 14, UI.TEXT_DIM)
	_column.add_child(info_label)

	notes_label = _label("", 16, UI.TEXT)
	notes_label.custom_minimum_size.y = 42
	_column.add_child(notes_label)

	status_label = _label("", 14, UI.GOLD)
	status_label.custom_minimum_size.y = 22
	_column.add_child(status_label)

	progress = ProgressBar.new()
	progress.min_value = 0
	progress.max_value = 100
	progress.show_percentage = false
	progress.custom_minimum_size = Vector2(0, 12)
	progress.visible = false
	var bg := StyleBoxFlat.new()
	bg.bg_color = UI.BORDER_SOFT
	bg.set_corner_radius_all(4)
	var fill := StyleBoxFlat.new()
	fill.bg_color = UI.ACCENT
	fill.set_corner_radius_all(4)
	progress.add_theme_stylebox_override("background", bg)
	progress.add_theme_stylebox_override("fill", fill)
	_column.add_child(progress)

	primary_button = _button("TÉLÉCHARGER")
	primary_button.custom_minimum_size = Vector2(0, 44)
	primary_button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	primary_button.visible = false
	primary_button.pressed.connect(_on_primary)
	_column.add_child(primary_button)

	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_END
	row.add_theme_constant_override("separation", 8)
	_column.add_child(row)

	check_button = _button("VÉRIFIER")
	check_button.pressed.connect(func() -> void: check_requested.emit())
	row.add_child(check_button)

	close_button = _button("FERMER")
	close_button.pressed.connect(close_panel)
	row.add_child(close_button)


func _label(text: String, size: int, color: Color) -> Label:
	var label := Label.new()
	label.text = text
	label.add_theme_font_size_override("font_size", size)
	label.add_theme_color_override("font_color", color)
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return label


func _button(text: String) -> Button:
	var button := UI.button(text, Vector2(120, 52), 16)
	return button


func _layout() -> void:
	if _column == null or toast == null:
		return
	var size := get_viewport_rect().size
	var insets := UI.safe_insets(size)
	var available := maxf(size.x - maxf(16.0, insets.x) - maxf(16.0, insets.z), 240.0)
	_column.custom_minimum_size.x = minf(560.0, available - 40.0)
	var button_width := minf(120.0, maxf(88.0, (_column.custom_minimum_size.x - 8.0) * 0.5))
	check_button.custom_minimum_size.x = button_width
	close_button.custom_minimum_size.x = button_width
	var toast_width := minf(640.0, available)
	toast.offset_left = -toast_width * 0.5
	toast.offset_right = toast_width * 0.5
	toast.offset_top = maxf(78.0, insets.y + 24.0)
	toast.offset_bottom = toast.offset_top + 48.0


func _build_toast() -> void:
	toast = PanelContainer.new()
	toast.add_theme_stylebox_override("panel", UI.panel_style(UI.NIGHT, UI.BORDER, 12, 2, 0.97))
	toast.mouse_filter = Control.MOUSE_FILTER_IGNORE
	toast.visible = false
	toast.set_anchors_preset(Control.PRESET_CENTER_TOP)
	toast.offset_left = -320
	toast.offset_right = 320
	toast.offset_top = 78
	toast.offset_bottom = 126
	add_child(toast)

	toast_label = _label("", 14, UI.TEXT)
	toast_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	toast_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	toast.add_child(toast_label)

	toast_timer = Timer.new()
	toast_timer.one_shot = true
	toast_timer.timeout.connect(_hide_toast)
	add_child(toast_timer)


func show_toast(text: String, seconds: float = 6.0) -> void:
	if toast == null:
		return
	toast_label.text = text
	toast.modulate.a = 1.0
	toast.visible = true
	if _toast_tween != null and _toast_tween.is_valid():
		_toast_tween.kill()
	toast_timer.start(maxf(seconds, 1.0))


func _hide_toast() -> void:
	if toast == null or not toast.visible:
		return
	_toast_tween = create_tween()
	_toast_tween.tween_property(toast, "modulate:a", 0.0, 0.35)
	_toast_tween.tween_callback(func() -> void: toast.visible = false)


# ---------------------------------------------------------------- states

func show_checking(installed: String) -> void:
	state = "checking"
	manifest = {}
	overlay.visible = true
	eyebrow.text = "MISE À JOUR"
	title.text = "RECHERCHE…"
	info_label.text = installed
	notes_label.text = "Connexion à la publication GitHub…"
	status_label.text = ""
	progress.visible = false
	primary_button.visible = false
	check_button.visible = true
	check_button.text = "VÉRIFIER"
	check_button.disabled = true
	close_button.text = "FERMER"


func show_error(message: String) -> void:
	state = "error"
	manifest = {}
	overlay.visible = true
	eyebrow.text = "MISE À JOUR"
	title.text = "VÉRIFICATION IMPOSSIBLE"
	notes_label.text = message
	status_label.text = "Vérifie la connexion puis réessaie."
	progress.visible = false
	primary_button.visible = false
	check_button.visible = true
	check_button.text = "RÉESSAYER"
	check_button.disabled = false
	close_button.text = "FERMER"


func show_latest(remote: Dictionary, installed: String) -> void:
	state = "latest"
	manifest = remote
	overlay.visible = true
	eyebrow.text = "MISE À JOUR"
	title.text = "TU ES À JOUR"
	info_label.text = installed + "\n" + _remote_line(remote)
	notes_label.text = _remote_message(remote)
	status_label.text = "Aucune mise à jour disponible."
	progress.visible = false
	primary_button.visible = false
	check_button.visible = true
	check_button.text = "VÉRIFIER"
	check_button.disabled = false
	close_button.text = "FERMER"


func show_available(remote: Dictionary, installed: String, compatible: bool, rpm_available: bool = false) -> void:
	manifest = remote.duplicate(true)
	overlay.visible = true
	eyebrow.text = "MISE À JOUR"
	title.text = "BUILD %d DISPONIBLE" % int(remote.get("build", 0))
	info_label.text = installed + "\n" + _remote_line(remote)
	progress.visible = false
	check_button.visible = true
	check_button.text = "VÉRIFIER"
	check_button.disabled = false
	close_button.text = "FERMER"
	if compatible:
		state = "available"
		notes_label.text = _remote_message(remote)
		status_label.text = "Mise à jour prête à être téléchargée."
		var size_mb := float(int(remote.get("pck_size", 0))) / 1048576.0
		var label := "TÉLÉCHARGER LA MISE À JOUR"
		if size_mb >= 0.1:
			label += " (%.1f Mo)" % size_mb
		primary_button.text = label
		primary_button.visible = true
		primary_button.disabled = false
	else:
		state = "incompatible"
		if OS.has_feature("android"):
			notes_label.text = "L'APK complet sera téléchargé ici, puis l'installateur Android s'ouvrira.\n" + _remote_message(remote)
			status_label.text = "Android peut demander l'autorisation d'installer cette mise à jour."
			primary_button.text = "TÉLÉCHARGER L'APK"
			primary_button.visible = true
			primary_button.disabled = false
		elif rpm_available:
			state = "rpm_available"
			var rpm_size_mb := float(int(remote.get("rpm_size", 0))) / 1048576.0
			notes_label.text = "Le paquet RPM complet sera téléchargé et vérifié, puis installé avec les droits administrateur.\n" + _remote_message(remote)
			status_label.text = "Fedora peut demander ton mot de passe administrateur."
			var rpm_label := "TÉLÉCHARGER LE RPM"
			if rpm_size_mb >= 0.1:
				rpm_label += " (%.1f Mo)" % rpm_size_mb
			primary_button.text = rpm_label
			primary_button.visible = true
			primary_button.disabled = false
		else:
			notes_label.text = "Cette mise à jour nécessite une nouvelle version complète du jeu.\n" + _remote_message(remote)
			status_label.text = "Installe le paquet publié sur la page GitHub des publications."
			primary_button.visible = false


func show_package_downloading(remote: Dictionary, kind: String) -> void:
	var is_rpm := kind == "rpm"
	state = "rpm_downloading" if is_rpm else "apk_downloading"
	manifest = remote.duplicate(true)
	overlay.visible = true
	eyebrow.text = "MISE À JOUR"
	title.text = "TÉLÉCHARGEMENT DU RPM…" if is_rpm else "TÉLÉCHARGEMENT DE L'APK…"
	notes_label.text = (
		"Le paquet RPM complet se télécharge et son empreinte sera vérifiée avant l'installation."
		if is_rpm
		else "L'APK complet se télécharge et son empreinte sera vérifiée avant l'installation."
	)
	status_label.text = "0 %"
	progress.visible = true
	progress.value = 0
	primary_button.visible = false
	check_button.visible = false
	close_button.text = "MASQUER"


func show_downloading(remote: Dictionary) -> void:
	state = "downloading"
	manifest = remote.duplicate(true)
	overlay.visible = true
	eyebrow.text = "MISE À JOUR"
	title.text = "TÉLÉCHARGEMENT…"
	notes_label.text = "Le pack se télécharge en arrière-plan."
	status_label.text = "0 %"
	progress.visible = true
	progress.value = 0
	primary_button.visible = false
	check_button.visible = false
	close_button.text = "MASQUER"


func set_download_progress(received: int, total: int) -> void:
	if state != "downloading" and state != "apk_downloading" and state != "rpm_downloading":
		return
	var percent := 0
	if total > 0:
		percent = clampi(int(float(received) * 100.0 / float(total)), 0, 100)
	progress.value = percent
	status_label.text = "%d %%  ·  %.1f / %.1f Mo" % [percent, float(received) / 1048576.0, float(total) / 1048576.0]


func show_package_install_status(status: String, remote: Dictionary = {}, kind: String = "apk") -> void:
	var is_rpm := kind == "rpm"
	state = "rpm_ready" if is_rpm else "apk_ready"
	manifest = remote.duplicate(true)
	overlay.visible = true
	eyebrow.text = "MISE À JOUR"
	title.text = "MISE À JOUR PRÊTE" if is_rpm else "APK PRÊT À INSTALLER"
	notes_label.text = (
		"Le paquet RPM a été téléchargé et vérifié. L'installation remplace la version actuelle et demande les droits administrateur."
		if is_rpm
		else "Le fichier a été téléchargé et vérifié. L'installation finale est confirmée par Android."
	)
	status_label.text = status
	progress.visible = true
	progress.value = 100
	primary_button.text = "INSTALLER LA MISE À JOUR" if is_rpm else "INSTALLER L'APK"
	primary_button.visible = true
	primary_button.disabled = false
	check_button.visible = false
	close_button.text = "PLUS TARD"


func show_install_running() -> void:
	state = "rpm_installing"
	overlay.visible = true
	eyebrow.text = "MISE À JOUR"
	title.text = "INSTALLATION…"
	notes_label.text = "Fedora installe la mise à jour. Une fenêtre peut demander votre mot de passe administrateur."
	status_label.text = "L'installation continue même si tu masques cette fenêtre."
	progress.visible = false
	primary_button.visible = false
	check_button.visible = false
	close_button.text = "MASQUER"


func show_install_done(message: String) -> void:
	state = "rpm_installed"
	overlay.visible = true
	eyebrow.text = "MISE À JOUR"
	title.text = "MISE À JOUR INSTALLÉE"
	notes_label.text = message
	status_label.text = "Relance le jeu pour utiliser la nouvelle version."
	progress.visible = true
	progress.value = 100
	primary_button.text = "RELANCER MAINTENANT"
	primary_button.visible = true
	primary_button.disabled = false
	check_button.visible = false
	close_button.text = "PLUS TARD"


func show_install_error(message: String) -> void:
	state = "rpm_error"
	overlay.visible = true
	eyebrow.text = "MISE À JOUR"
	title.text = "INSTALLATION IMPOSSIBLE"
	notes_label.text = message
	status_label.text = "Tu peux réessayer ou installer le RPM manuellement."
	progress.visible = false
	primary_button.text = "RÉESSAYER"
	primary_button.visible = true
	primary_button.disabled = false
	check_button.visible = false
	close_button.text = "FERMER"


func show_install_manual(message: String) -> void:
	state = "rpm_manual"
	overlay.visible = true
	eyebrow.text = "MISE À JOUR"
	title.text = "INSTALLATION À CONFIRMER"
	notes_label.text = message
	status_label.text = "L'installateur du système a été ouvert."
	progress.visible = true
	progress.value = 100
	primary_button.text = "RELANCER MAINTENANT"
	primary_button.visible = true
	primary_button.disabled = false
	check_button.visible = false
	close_button.text = "PLUS TARD"


func show_downloaded(remote: Dictionary) -> void:
	state = "downloaded"
	manifest = remote.duplicate(true)
	overlay.visible = true
	eyebrow.text = "MISE À JOUR"
	title.text = "MISE À JOUR PRÊTE"
	notes_label.text = "La mise à jour sera appliquée au prochain lancement."
	progress.visible = true
	progress.value = 100
	var restart_label := _restart_action_label()
	status_label.text = "Ferme puis rouvre le jeu pour appliquer la mise à jour." if OS.has_feature("android") else "Relance le jeu quand tu veux."
	primary_button.text = restart_label
	primary_button.visible = true
	primary_button.disabled = false
	check_button.visible = false
	close_button.text = "PLUS TARD"


func show_pending(remote: Dictionary, installed: String) -> void:
	state = "downloaded"
	manifest = remote.duplicate(true)
	overlay.visible = true
	eyebrow.text = "MISE À JOUR"
	title.text = "MISE À JOUR PRÊTE"
	info_label.text = installed
	notes_label.text = "Un pack build %d est prêt à être appliqué." % int(remote.get("build", 0))
	progress.visible = true
	progress.value = 100
	status_label.text = "Ferme puis rouvre le jeu pour appliquer la mise à jour." if OS.has_feature("android") else "Relance le jeu pour l'appliquer."
	primary_button.text = _restart_action_label()
	primary_button.visible = true
	primary_button.disabled = false
	check_button.visible = false
	close_button.text = "PLUS TARD"


# ---------------------------------------------------------------- helpers

func _restart_action_label() -> String:
	if OS.has_feature("android"):
		return "FERMER POUR APPLIQUER"
	return "RELANCER MAINTENANT"


func _remote_line(remote: Dictionary) -> String:
	var ver := str(remote.get("version", ""))
	var build := int(remote.get("build", 0))
	if ver.is_empty():
		return "Build %d" % build
	return "Version %s (build %d)" % [ver, build]


func _remote_message(remote: Dictionary) -> String:
	var lines: Array[String] = []
	var ver := str(remote.get("version", ""))
	if not ver.is_empty():
		lines.append("Version : %s" % ver)
	var build := int(remote.get("build", 0))
	if build > 0:
		lines.append("Build : %d" % build)
	var sha := str(remote.get("sha", ""))
	if not sha.is_empty():
		lines.append("Commit : %s" % sha.substr(0, 7))
	var msg := str(remote.get("message", "")).strip_edges()
	if not msg.is_empty():
		lines.append(msg)
	return "\n".join(lines)


func _on_primary() -> void:
	match state:
		"available":
			download_requested.emit()
		"incompatible":
			apk_download_requested.emit()
		"apk_ready":
			apk_install_requested.emit()
		"rpm_available":
			rpm_download_requested.emit()
		"rpm_ready", "rpm_error":
			rpm_install_requested.emit()
		"rpm_installed", "rpm_manual":
			quit_requested.emit()
		"downloaded":
			quit_requested.emit()
		_:
			check_requested.emit()


func close_panel() -> void:
	overlay.visible = false
	if state in ["downloading", "apk_downloading", "rpm_downloading", "rpm_installing"]:
		panel_closed.emit()
		return
	state = "idle"
	manifest = {}
	if _toast_tween != null and _toast_tween.is_valid():
		_toast_tween.kill()
	toast.visible = false
	panel_closed.emit()
