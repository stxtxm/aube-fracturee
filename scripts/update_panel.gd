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
	panel.add_theme_stylebox_override("panel", UI.panel_style(0.98, 28))
	_center.add_child(panel)

	_column = VBoxContainer.new()
	_column.add_theme_constant_override("separation", 10)
	_column.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	panel.add_child(_column)

	_column.add_child(_label("Mises à jour", 16, UI.ACCENT))

	title = _label("", 26, UI.TEXT)
	title.add_theme_font_override("font", UI.FONT_BOLD)
	_column.add_child(title)

	info_label = _label("", 16, UI.TEXT_DIM)
	_column.add_child(info_label)

	notes_label = _label("", 18, UI.TEXT)
	notes_label.custom_minimum_size.y = 42
	_column.add_child(notes_label)

	status_label = _label("", 16, UI.ACCENT)
	status_label.custom_minimum_size.y = 22
	_column.add_child(status_label)

	progress = UI.bar(UI.ACCENT, 12)
	progress.visible = false
	_column.add_child(progress)

	primary_button = UI.feature(_button(""))
	primary_button.custom_minimum_size = Vector2(0, 44)
	primary_button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	primary_button.visible = false
	primary_button.pressed.connect(_on_primary)
	_column.add_child(primary_button)

	var row := HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_END
	row.add_theme_constant_override("separation", 8)
	_column.add_child(row)

	check_button = _button("")
	check_button.pressed.connect(func() -> void: check_requested.emit())
	row.add_child(check_button)

	close_button = _button("")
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
	return UI.button(text, Vector2(120, 52), 18)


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
	toast.add_theme_stylebox_override("panel", UI.panel_style(0.96, 18))
	toast.mouse_filter = Control.MOUSE_FILTER_IGNORE
	toast.visible = false
	toast.set_anchors_preset(Control.PRESET_CENTER_TOP)
	toast.offset_left = -320
	toast.offset_right = 320
	toast.offset_top = 78
	toast.offset_bottom = 126
	add_child(toast)

	toast_label = _label("", 16, UI.TEXT)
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


# ---------------------------------------------------------------- états

## Remplit le panneau ; un bouton sans texte est caché, et `percent` négatif cache la barre.
func _fill(new_state: String, heading: String, notes: String, status: String, primary: String = "", close: String = "Fermer", percent: int = -1, check: String = "") -> void:
	state = new_state
	overlay.visible = true
	title.text = heading
	notes_label.text = notes
	status_label.text = status
	progress.visible = percent >= 0
	progress.value = maxi(percent, 0)
	primary_button.text = primary
	primary_button.visible = not primary.is_empty()
	check_button.text = check
	check_button.visible = not check.is_empty()
	check_button.disabled = false
	close_button.text = close


func show_checking(installed: String) -> void:
	manifest = {}
	info_label.text = installed
	_fill("checking", "Recherche…", "Connexion à GitHub…", "", "", "Fermer", -1, "Vérifier")
	check_button.disabled = true


func show_error(message: String) -> void:
	manifest = {}
	_fill("error", "Mise à jour impossible", message, "Vérifie ta connexion, puis réessaie.", "", "Fermer", -1, "Réessayer")


func show_latest(remote: Dictionary, installed: String) -> void:
	manifest = remote
	info_label.text = installed + "\n" + _remote_line(remote)
	_fill("latest", "Tu as la dernière version", _remote_message(remote), "", "", "Fermer", -1, "Vérifier")


func show_available(remote: Dictionary, installed: String, compatible: bool, rpm_available: bool = false) -> void:
	manifest = remote.duplicate(true)
	info_label.text = installed + "\n" + _remote_line(remote)
	var next := "available"
	var status := "Ta partie est conservée."
	var size := "pck_size"
	if not compatible and OS.has_feature("android"):
		next = "incompatible"
		status = "Android te demandera d'autoriser l'installation. Ta partie est conservée."
		size = "apk_size"
	elif not compatible and rpm_available:
		next = "rpm_available"
		status = "Fedora te demandera ton mot de passe administrateur. Ta partie est conservée."
		size = "rpm_size"
	elif not compatible:
		next = "incompatible"
		status = "Télécharge cette version sur la page GitHub du jeu."
		size = ""
	var megabytes := float(int(remote.get(size, 0))) / 1048576.0
	var primary := "" if size.is_empty() else ("Télécharger (%.1f Mo)" % megabytes if megabytes >= 0.1 else "Télécharger")
	_fill(next, ("Nouvelle version %s" % remote.get("version", "")).strip_edges(), _remote_message(remote), status, primary, "Fermer", -1, "Vérifier")


func show_package_downloading(remote: Dictionary, kind: String) -> void:
	show_downloading(remote)
	state = "%s_downloading" % kind


func show_downloading(remote: Dictionary) -> void:
	manifest = remote.duplicate(true)
	_fill("downloading", "Téléchargement…", "Tu peux masquer cette fenêtre et continuer à jouer.", "0 %", "", "Masquer", 0)


func set_download_progress(received: int, total: int) -> void:
	if state != "downloading" and state != "apk_downloading" and state != "rpm_downloading":
		return
	var percent := 0
	if total > 0:
		percent = clampi(int(float(received) * 100.0 / float(total)), 0, 100)
	progress.value = percent
	status_label.text = "%d %%  ·  %.1f / %.1f Mo" % [percent, float(received) / 1048576.0, float(total) / 1048576.0]


func show_package_install_status(status: String, remote: Dictionary = {}, kind: String = "apk") -> void:
	manifest = remote.duplicate(true)
	_fill("%s_ready" % kind, "Installer la mise à jour", "Le fichier est téléchargé et vérifié. Ta partie est conservée.", status, "Installer", "Plus tard", 100)


func show_install_running() -> void:
	_fill("rpm_installing", "Installation…", "Une fenêtre peut te demander ton mot de passe administrateur.", "Tu peux masquer cette fenêtre : l'installation continue.", "", "Masquer")


func show_install_done(message: String) -> void:
	_fill("rpm_installed", "Mise à jour installée", message, "", "Relancer maintenant", "Plus tard", 100)


func show_install_error(message: String) -> void:
	_fill("rpm_error", "Installation impossible", message, "Tu peux réessayer, ou installer le paquet à la main.", "Réessayer")


func show_install_manual(message: String) -> void:
	_fill("rpm_manual", "Confirme l'installation", message, "L'installateur du système est ouvert.", "Relancer maintenant", "Plus tard", 100)


func show_downloaded(remote: Dictionary) -> void:
	manifest = remote.duplicate(true)
	var android := OS.has_feature("android")
	_fill("downloaded", "Mise à jour prête", "Elle sera appliquée au prochain lancement.",
		"Ferme puis rouvre le jeu." if android else "Relance le jeu quand tu veux.",
		"Fermer le jeu" if android else "Relancer maintenant", "Plus tard", 100)


func show_pending(remote: Dictionary, installed: String) -> void:
	info_label.text = installed
	show_downloaded(remote)


# ---------------------------------------------------------------- aides

func _remote_line(remote: Dictionary) -> String:
	return "Publiée : version %s (build %d)" % [remote.get("version", "?"), int(remote.get("build", 0))]


func _remote_message(remote: Dictionary) -> String:
	return str(remote.get("message", "")).strip_edges()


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
