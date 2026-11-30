extends Control

signal check_requested
signal download_requested
signal apk_requested
signal quit_requested
signal panel_closed

const UiStyle = preload("res://scripts/ui_style.gd")
const BOLD_FONT = preload("res://fonts/LiberationSerif-Bold.ttf")

var overlay: ColorRect
var panel: PanelContainer
var eyebrow: Label
var title: Label
var info_label: Label
var notes_label: Label
var status_label: Label
var progress: ProgressBar
var primary_button: Button
var apk_button: Button
var check_button: Button
var close_button: Button
var toast: PanelContainer
var toast_label: Label
var toast_timer: Timer

var state := "idle"
var manifest: Dictionary = {}

var _toast_tween: Tween = null


func _ready() -> void:
    set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    mouse_filter = Control.MOUSE_FILTER_IGNORE
    _build_overlay()
    _build_toast()


func _build_overlay() -> void:
    overlay = ColorRect.new()
    overlay.color = Color(0.012, 0.016, 0.03, 0.84)
    overlay.mouse_filter = Control.MOUSE_FILTER_STOP
    overlay.visible = false
    add_child(overlay)
    overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

    var center := CenterContainer.new()
    center.mouse_filter = Control.MOUSE_FILTER_IGNORE
    overlay.add_child(center)
    center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

    panel = PanelContainer.new()
    var panel_style := UiStyle.panel(Color(0.02, 0.028, 0.05, 0.98), UiStyle.BORDER, 14, 1)
    panel_style.content_margin_left = 34
    panel_style.content_margin_right = 34
    panel_style.content_margin_top = 26
    panel_style.content_margin_bottom = 24
    panel.add_theme_stylebox_override("panel", panel_style)
    center.add_child(panel)

    var column := VBoxContainer.new()
    column.add_theme_constant_override("separation", 10)
    column.custom_minimum_size = Vector2(620, 0)
    panel.add_child(column)

    eyebrow = _label("MISE À JOUR", 10, UiStyle.GOLD)
    eyebrow.add_theme_font_override("font", BOLD_FONT)
    column.add_child(eyebrow)

    title = _label("RECHERCHE…", 26, UiStyle.INK)
    title.add_theme_font_override("font", BOLD_FONT)
    column.add_child(title)

    info_label = _label("", 10, UiStyle.MUTED)
    column.add_child(info_label)

    notes_label = _label("", 13, UiStyle.INK)
    notes_label.custom_minimum_size = Vector2(600, 38)
    column.add_child(notes_label)

    status_label = _label("", 10, UiStyle.GOLD)
    status_label.custom_minimum_size = Vector2(600, 18)
    column.add_child(status_label)

    progress = ProgressBar.new()
    progress.min_value = 0
    progress.max_value = 100
    progress.show_percentage = false
    progress.custom_minimum_size = Vector2(0, 12)
    progress.add_theme_stylebox_override("background", UiStyle.bar_background())
    progress.add_theme_stylebox_override("fill", UiStyle.bar_fill(UiStyle.GOLD))
    progress.visible = false
    column.add_child(progress)

    primary_button = _button("TÉLÉCHARGER")
    primary_button.custom_minimum_size = Vector2(0, 44)
    primary_button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    primary_button.visible = false
    primary_button.pressed.connect(_on_primary)
    column.add_child(primary_button)

    var row := HBoxContainer.new()
    row.alignment = BoxContainer.ALIGNMENT_END
    row.add_theme_constant_override("separation", 8)
    column.add_child(row)

    apk_button = _button("APK COMPLET")
    apk_button.visible = false
    apk_button.pressed.connect(func() -> void: apk_requested.emit())
    row.add_child(apk_button)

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
    var button := Button.new()
    button.text = text
    button.custom_minimum_size = Vector2(0, 40)
    button.focus_mode = Control.FOCUS_ALL
    return button


func _build_toast() -> void:
    toast = PanelContainer.new()
    var style := UiStyle.panel(Color(0.03, 0.04, 0.065, 0.97), UiStyle.GOLD, 8, 1)
    style.content_margin_left = 16
    style.content_margin_right = 16
    style.content_margin_top = 9
    style.content_margin_bottom = 9
    toast.add_theme_stylebox_override("panel", style)
    toast.mouse_filter = Control.MOUSE_FILTER_IGNORE
    toast.visible = false
    toast.set_anchors_preset(Control.PRESET_CENTER_TOP)
    toast.offset_left = -330
    toast.offset_right = 330
    toast.offset_top = 78
    toast.offset_bottom = 126
    add_child(toast)

    toast_label = _label("", 12, UiStyle.INK)
    toast_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    toast_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
    toast.add_child(toast_label)

    toast_timer = Timer.new()
    toast_timer.one_shot = true
    toast_timer.timeout.connect(_hide_toast)
    add_child(toast_timer)


func show_toast(text: String, seconds: float = 7.0) -> void:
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
    apk_button.visible = false
    check_button.visible = true
    check_button.text = "VÉRIFIER"
    check_button.disabled = true
    close_button.text = "FERMER"
    close_button.grab_focus()


func show_error(message: String) -> void:
    state = "error"
    manifest = {}
    overlay.visible = true
    title.text = "VÉRIFICATION IMPOSSIBLE"
    notes_label.text = message
    status_label.text = "Vérifie la connexion puis réessaie."
    progress.visible = false
    primary_button.visible = false
    apk_button.visible = false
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
    apk_button.visible = false
    check_button.visible = true
    check_button.text = "VÉRIFIER"
    check_button.disabled = false
    close_button.text = "FERMER"


func show_available(remote: Dictionary, installed: String, compatible: bool) -> void:
    manifest = remote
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
        var size_mb := float(int(remote.get("pck_size", 0))) / 1048576.0
        var label := "TÉLÉCHARGER LA MISE À JOUR"
        if size_mb >= 0.1:
            label += " (%.1f Mo)" % size_mb
        primary_button.text = label
        primary_button.visible = true
        primary_button.disabled = false
        apk_button.text = "APK COMPLET"
        apk_button.visible = true
        status_label.text = "Le pack se télécharge sans interrompre la partie."
    else:
        state = "apk"
        notes_label.text = _remote_message(remote) + "\nCette mise à jour nécessite de réinstaller l'APK."
        primary_button.text = "TÉLÉCHARGER L'APK"
        primary_button.visible = true
        primary_button.disabled = false
        apk_button.visible = false
        status_label.text = "Le navigateur ouvrira la page de téléchargement."


func show_downloading(remote: Dictionary, installed: String) -> void:
    state = "downloading"
    manifest = remote
    overlay.visible = true
    eyebrow.text = "MISE À JOUR"
    title.text = "TÉLÉCHARGEMENT…"
    info_label.text = installed + "\n" + _remote_line(remote)
    notes_label.text = _remote_message(remote)
    progress.visible = true
    progress.value = 0
    status_label.text = "Préparation…"
    primary_button.visible = false
    apk_button.visible = false
    check_button.visible = false
    close_button.text = "MASQUER"


func set_download_progress(received: int, total: int) -> void:
    var total_bytes := total
    if total_bytes <= 0:
        total_bytes = int(manifest.get("pck_size", 0))
    if total_bytes <= 0:
        progress.value = 0
        status_label.text = "Téléchargement en cours…"
        return
    var ratio := clampf(float(received) / float(total_bytes), 0.0, 1.0)
    progress.value = ratio * 100.0
    status_label.text = "%d %% · %.1f / %.1f Mo" % [
        int(ratio * 100.0),
        float(received) / 1048576.0,
        float(total_bytes) / 1048576.0,
    ]


func show_ready(build: int, message: String, installed: String) -> void:
    state = "ready"
    overlay.visible = true
    eyebrow.text = "MISE À JOUR"
    title.text = "MISE À JOUR PRÊTE"
    info_label.text = installed + "\nEN ATTENTE · BUILD %d" % build
    notes_label.text = message if not message.is_empty() else "Le pack du build %d est téléchargé." % build
    status_label.text = "Ferme puis rouvre le jeu pour appliquer la mise à jour."
    progress.visible = false
    primary_button.text = "FERMER LE JEU"
    primary_button.visible = true
    primary_button.disabled = false
    apk_button.visible = false
    check_button.visible = false
    close_button.text = "PLUS TARD"


func show_download_error(message: String) -> void:
    state = "error"
    overlay.visible = true
    title.text = "TÉLÉCHARGEMENT IMPOSSIBLE"
    notes_label.text = message
    status_label.text = "Réessaie ou installe l'APK complet."
    progress.visible = false
    primary_button.text = "RÉESSAYER"
    primary_button.visible = true
    primary_button.disabled = false
    apk_button.text = "APK COMPLET"
    apk_button.visible = true
    check_button.visible = false
    close_button.text = "FERMER"


func close_panel() -> void:
    overlay.visible = false
    state = "idle"
    panel_closed.emit()


func is_open() -> bool:
    return overlay != null and overlay.visible


func blocks_gameplay() -> bool:
    return is_open() and state in ["checking", "downloading"]


func _on_primary() -> void:
    match state:
        "available":
            download_requested.emit()
        "apk":
            apk_requested.emit()
        "ready":
            quit_requested.emit()
        "error":
            if manifest.is_empty():
                check_requested.emit()
            else:
                download_requested.emit()


func _remote_line(remote: Dictionary) -> String:
    var line := "PUBLIÉ · BUILD %d" % int(remote.get("build", 0))
    var sha := str(remote.get("sha", ""))
    if not sha.is_empty():
        line += " · " + sha
    return line


func _remote_message(remote: Dictionary) -> String:
    var message := str(remote.get("message", "")).strip_edges()
    if message.is_empty():
        return "Nouvelle version publiée."
    return message
