extends Node2D

signal scene_changed(active: bool)

const UI := preload("res://scripts/ui_theme.gd")

enum Phase { OPENING, COMPLETE, SIGNAL }

var phase := Phase.OPENING
var signal_sent := false
var _wins := 0
var _goal_count := 6
var _pages: Array[Dictionary] = []
var _page_index := 0
var _camera: Camera2D
var _closing := false
var _scene: Control
var _shade: ColorRect
var _title: Label
var _line: Label
var _objective: PanelContainer
var _goal: Label
var _continue_button: Button
var _transition: Tween


func setup(camera: Camera2D) -> void:
    _camera = camera
    z_index = 1
    _build_interface()
    set_process_input(false)


func start() -> void:
    phase = Phase.OPENING
    signal_sent = false
    _camera.offset = Vector2(-42, -8)
    _pages = [
        {
            "title": "Un signal à rallumer",
            "line": "Naufragé sur l'île, Kael doit rallumer sa radio. Bats %d créatures dans les hautes herbes pour envoyer un signal de détresse." % _goal_count,
        },
        {
            "title": "Le rivage, ton refuge",
            "line": "La stèle près de toi restaure tes PV et sauvegarde ta progression. Mira, à l'étal voisin, échange ton or contre de l'équipement.",
        },
        {
            "title": "Premier pas",
            "line": "Suis le sentier vers le sud : les herbes hautes grouillent de créatures. Le losange doré t'indique la plus proche. Une victoire rapporte or et expérience.",
        },
    ]
    _page_index = 0
    _show_page(0)


func _show_page(index: int) -> void:
    if _pages.is_empty():
        return
    _page_index = clampi(index, 0, _pages.size() - 1)
    var page: Dictionary = _pages[_page_index]
    _show_scene(str(page["title"]), str(page["line"]))
    if _page_index + 1 < _pages.size():
        _continue_button.text = "Continuer  %d/%d" % [_page_index + 1, _pages.size()]
    else:
        _continue_button.text = "Commencer"


func update_progress(wins: int, goal_count: int) -> void:
    _wins = wins
    _goal_count = goal_count
    if phase == Phase.COMPLETE:
        _update_objective()


func restore_progress(wins: int, goal_count: int, has_sent_signal: bool) -> void:
    _wins = maxi(wins, 0)
    _goal_count = maxi(goal_count, 1)
    phase = Phase.COMPLETE
    signal_sent = has_sent_signal
    _camera.offset = Vector2.ZERO
    _scene.hide()
    _shade.color.a = 0.0
    set_process_input(false)
    _update_objective()


func show_signal_scene() -> void:
    if phase != Phase.COMPLETE or signal_sent:
        return
    phase = Phase.SIGNAL
    _show_scene(
        "Le signal répond",
        "La radio grésille. Une voix répond au loin : « Kael, je t'entends. » Ton signal a traversé l'île."
    )


func advance() -> void:
    if not _scene.visible or _closing:
        return
    if phase == Phase.OPENING and _page_index + 1 < _pages.size():
        _show_page(_page_index + 1)
        return
    _closing = true
    if _transition != null and _transition.is_valid():
        _transition.kill()
    _transition = create_tween().set_parallel().set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
    _transition.tween_property(_camera, "offset", Vector2.ZERO, 0.3)
    _transition.tween_property(_scene, "modulate:a", 0.0, 0.3)
    _transition.tween_property(_shade, "color:a", 0.0, 0.3)
    await _transition.finished
    _scene.hide()
    set_process_input(false)
    _closing = false
    if phase == Phase.OPENING:
        phase = Phase.COMPLETE
    elif phase == Phase.SIGNAL:
        phase = Phase.COMPLETE
        signal_sent = true
    _update_objective()
    scene_changed.emit(false)


func _update_objective() -> void:
    if signal_sent:
        _goal.text = "Objectif terminé · Continue d'explorer l'île"
    else:
        _goal.text = "Objectif · Signal de détresse : %d/%d créatures" % [_wins, _goal_count]
    _objective.show()


func _show_scene(title: String, line: String) -> void:
    _closing = false
    if _transition != null and _transition.is_valid():
        _transition.kill()
    _objective.hide()
    _title.text = title
    _line.text = line
    _continue_button.text = "Continuer"
    _scene.modulate.a = 1.0
    _shade.color.a = 0.82 if phase == Phase.OPENING else 0.62
    _scene.show()
    set_process_input(true)
    _transition = create_tween()
    _transition.tween_property(_shade, "color:a", 0.48, 0.5)
    scene_changed.emit(true)


func _input(event: InputEvent) -> void:
    if not _scene.visible:
        return
    if event is InputEventScreenTouch:
        var touch := event as InputEventScreenTouch
        if touch.pressed:
            if _continue_button.get_global_rect().has_point(touch.position):
                return
            get_viewport().set_input_as_handled()
            advance()
        return
    if event is InputEventMouseButton:
        var mouse := event as InputEventMouseButton
        if mouse.button_index == MOUSE_BUTTON_LEFT and mouse.pressed:
            if _continue_button.get_global_rect().has_point(mouse.position):
                return
            get_viewport().set_input_as_handled()
            advance()
        return
    if event.is_action_pressed("ui_accept") or event.is_action_pressed("ui_cancel"):
        get_viewport().set_input_as_handled()
        advance()


func _build_interface() -> void:
    var layer := CanvasLayer.new()
    layer.name = "IslandIntroUI"
    layer.layer = 8
    add_child(layer)

    var hud := Control.new()
    hud.mouse_filter = Control.MOUSE_FILTER_IGNORE
    layer.add_child(hud)
    hud.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

    var top := HBoxContainer.new()
    top.alignment = BoxContainer.ALIGNMENT_CENTER
    top.mouse_filter = Control.MOUSE_FILTER_IGNORE
    hud.add_child(top)
    top.set_anchors_and_offsets_preset(Control.PRESET_TOP_WIDE)
    top.offset_top = 18.0
    _objective = PanelContainer.new()
    _objective.mouse_filter = Control.MOUSE_FILTER_IGNORE
    _objective.add_theme_stylebox_override("panel", UI.ff_panel_style(UI.FF_BG_DARK, UI.FF_BORDER_GOLD, 10, 2))
    top.add_child(_objective)
    _goal = Label.new()
    _goal.mouse_filter = Control.MOUSE_FILTER_IGNORE
    _goal.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    _goal.add_theme_font_size_override("font_size", 18)
    _objective.add_child(_goal)
    _objective.hide()

    _scene = Control.new()
    _scene.theme = UI.build_battle_theme()
    layer.add_child(_scene)
    _scene.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    _scene.hide()

    _shade = ColorRect.new()
    _shade.color = UI.FF_BG_DARK
    _shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
    _scene.add_child(_shade)
    _shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

    var card := PanelContainer.new()
    card.add_theme_stylebox_override("panel", UI.ff_panel_style(UI.FF_BG_DARK, UI.FF_BORDER_GOLD, 12, 2))
    _scene.add_child(card)
    card.set_anchors_and_offsets_preset(Control.PRESET_CENTER_BOTTOM)
    card.grow_vertical = Control.GROW_DIRECTION_BEGIN
    _scene.resized.connect(func():
        var half_width := minf(396.0, _scene.size.x * 0.46)
        card.offset_left = -half_width
        card.offset_right = half_width
    )
    card.offset_left = -396.0
    card.offset_right = 396.0
    card.offset_top = -170.0
    card.offset_bottom = -26.0

    var body := VBoxContainer.new()
    body.add_theme_constant_override("separation", 8)
    card.add_child(body)
    _title = Label.new()
    _title.add_theme_font_size_override("font_size", 27)
    _title.add_theme_color_override("font_color", UI.GOLD)
    body.add_child(_title)
    _line = Label.new()
    _line.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    _line.add_theme_font_size_override("font_size", 19)
    body.add_child(_line)
    _continue_button = Button.new()
    _continue_button.text = "Continuer"
    _continue_button.tooltip_text = "Touche l’écran ou appuie sur Entrée"
    _continue_button.focus_mode = Control.FOCUS_NONE
    _continue_button.size_flags_horizontal = Control.SIZE_SHRINK_END
    _continue_button.custom_minimum_size = Vector2(190, 50)
    _continue_button.pressed.connect(advance)
    body.add_child(_continue_button)
