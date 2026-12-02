extends Node2D

signal scene_changed(active: bool)

const UI := preload("res://scripts/ui_theme.gd")
const WOOD_CELL := Vector2i(6, 9)
const CAMP_CELL := Vector2i(9, 11)
const TILE_SIZE := 32.0

enum Phase { OPENING, WOOD, CAMP, COMPLETE }

var phase := Phase.OPENING
var _camera: Camera2D
var _lit := false
var _closing := false
var _time := 0.0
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
    _lit = false
    _camera.offset = Vector2(-74, -12)
    _show_scene("À toi de jouer, Kael", "Le naufrage t'a laissé seul et blessé sur une île inconnue. Touche « Se relever », puis touche un endroit accessible pour rejoindre le bois flotté. Kael trouvera son chemin sans traverser l'eau.")


func on_step(cell: Vector2i) -> bool:
    if phase == Phase.WOOD and cell == WOOD_CELL:
        phase = Phase.CAMP
    if phase == Phase.CAMP and cell == CAMP_CELL:
        _lit = true
        _camera.offset = Vector2(10, -5)
        _show_scene("Le feu prend", "Les flammes chassent le froid. Reviens près du feu pour récupérer tes PV. Des créatures rôdent dans les herbes hautes : bats-les pour gagner de l'expérience et sécuriser le camp.")
        return true
    if phase == Phase.WOOD or phase == Phase.CAMP:
        _update_objective(cell)
    return false


func advance() -> void:
    if not _scene.visible or _closing:
        return
    _closing = true
    _transition.kill()
    _transition = create_tween().set_parallel().set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
    _transition.tween_property(_camera, "offset", Vector2.ZERO, 0.32)
    _transition.tween_property(_scene, "modulate:a", 0.0, 0.32)
    await _transition.finished
    _scene.hide()
    set_process_input(false)
    if phase == Phase.OPENING:
        phase = Phase.WOOD
        _update_objective(Vector2i((_camera.global_position / TILE_SIZE).floor()))
        _objective.show()
    else:
        phase = Phase.COMPLETE
    scene_changed.emit(false)


func _show_scene(title: String, line: String) -> void:
    _closing = false
    _objective.hide()
    _title.text = title
    _line.text = line
    _continue_button.text = "Se relever" if phase == Phase.OPENING else "Explorer l'île"
    _scene.modulate.a = 1.0
    _shade.color.a = 1.0 if phase == Phase.OPENING else 0.62
    _scene.show()
    set_process_input(true)
    _transition = create_tween()
    _transition.tween_property(_shade, "color:a", 0.22, 0.65)
    scene_changed.emit(true)


func _input(event: InputEvent) -> void:
    if not _scene.visible:
        return
    if event is InputEventScreenTouch:
        var touch := event as InputEventScreenTouch
        if touch.pressed:
            get_viewport().set_input_as_handled()
            advance()
        return
    if event is InputEventMouseButton:
        var mouse := event as InputEventMouseButton
        if mouse.button_index == MOUSE_BUTTON_LEFT and mouse.pressed:
            get_viewport().set_input_as_handled()
            advance()
        return
    if event.is_action_pressed("ui_accept") or event.is_action_pressed("ui_cancel"):
        get_viewport().set_input_as_handled()
        advance()


func _update_objective(cell: Vector2i) -> void:
    var target := WOOD_CELL if phase == Phase.WOOD else CAMP_CELL
    var delta := target - cell
    var arrow := ""
    if absi(delta.x) >= absi(delta.y) and delta.x != 0:
        arrow = "←  " if delta.x < 0 else "→  "
    elif delta.y != 0:
        arrow = "↑  " if delta.y < 0 else "↓  "
    if phase == Phase.WOOD:
        _goal.text = "1/2  ·  " + arrow + "Touche le bois flotté"
    else:
        _goal.text = "2/2  ·  " + arrow + "Le bois est trouvé : rejoins le feu"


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
    _goal.add_theme_font_size_override("font_size", 19)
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

    var letterbox := ColorRect.new()
    letterbox.color = UI.FF_BG_DARK
    letterbox.mouse_filter = Control.MOUSE_FILTER_IGNORE
    _scene.add_child(letterbox)
    letterbox.set_anchors_and_offsets_preset(Control.PRESET_TOP_WIDE)
    letterbox.offset_bottom = 24.0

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
    body.add_theme_constant_override("separation", 6)
    card.add_child(body)
    _title = Label.new()
    _title.add_theme_font_size_override("font_size", 27)
    _title.add_theme_color_override("font_color", UI.GOLD)
    body.add_child(_title)
    _line = Label.new()
    _line.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    body.add_child(_line)
    _continue_button = Button.new()
    _continue_button.text = "Se relever"
    _continue_button.tooltip_text = "Touche l'écran ou appuie sur Entrée"
    _continue_button.focus_mode = Control.FOCUS_NONE
    _continue_button.size_flags_horizontal = Control.SIZE_SHRINK_END
    _continue_button.custom_minimum_size = Vector2(190, 50)
    _continue_button.pressed.connect(advance)
    body.add_child(_continue_button)


func _process(delta: float) -> void:
    if phase != Phase.COMPLETE or _lit:
        _time += delta
        queue_redraw()


func _draw() -> void:
    var camp := _cell_center(CAMP_CELL) + Vector2(10, -4)
    _draw_camp(camp)
    if phase == Phase.OPENING or phase == Phase.WOOD:
        var wood := _cell_center(WOOD_CELL)
        draw_line(wood + Vector2(-7, 5), wood + Vector2(8, 0), Color("#5e422c"), 6)
        draw_line(wood + Vector2(-7, 3), wood + Vector2(8, -2), Color("#9e6d44"), 4)
        draw_line(wood + Vector2(0, 1), wood + Vector2(3, -5), Color("#9e6d44"), 3)
        draw_rect(Rect2(wood + Vector2(-8, 2), Vector2(3, 3)), Color("#e5b47c"))
        if phase == Phase.WOOD:
            _draw_marker(wood)
    elif phase == Phase.CAMP and not _lit:
        _draw_marker(camp)


func _draw_camp(camp: Vector2) -> void:
    draw_circle(camp, 8.0, Color("#403328"))
    for i in 7:
        var angle := TAU * float(i) / 7.0
        var stone := camp + Vector2(cos(angle) * 7.0, sin(angle) * 5.0)
        draw_rect(Rect2(stone - Vector2(1, 1), Vector2(3, 2)), Color("#aea098"))
    if not _lit:
        return
    draw_line(camp + Vector2(-4, 2), camp + Vector2(5, -2), Color("#925939"), 2)
    draw_line(camp + Vector2(-4, -2), camp + Vector2(5, 2), Color("#b37a4d"), 2)
    var flame_height := 8.0 + floorf(sin(_time * 14.0) * 2.0)
    draw_circle(camp - Vector2(0, 2), 14.0, Color(1.0, 0.6, 0.18, 0.11))
    draw_circle(camp - Vector2(0, 2), 9.0, Color(1.0, 0.6, 0.18, 0.12))
    draw_colored_polygon(PackedVector2Array([
        camp + Vector2(-4, -1), camp + Vector2(-3, -5), camp + Vector2(1, -flame_height),
        camp + Vector2(4, -5), camp + Vector2(4, -1),
    ]), Color("#f58a34"))
    draw_rect(Rect2(camp + Vector2(-2, -4), Vector2(4, 3)), Color("#ffe28b"))
    for i in 3:
        var rise := fposmod(_time * 9.0 + i * 5.0, 15.0)
        var ember := camp + Vector2(sin(rise * 0.35 + i) * 3.0, -rise - 5.0).round()
        draw_rect(Rect2(ember, Vector2.ONE), Color("#fff1b1", 1.0 - rise / 15.0))


func _draw_marker(at: Vector2) -> void:
    var arrow := at + Vector2(0, -17.0 - roundf(sin(_time * 4.0) * 2.0))
    draw_colored_polygon(PackedVector2Array([
        arrow + Vector2(-5, -2), arrow + Vector2(5, -2), arrow + Vector2(0, 5),
    ]), UI.FF_BG_DARK)
    draw_colored_polygon(PackedVector2Array([
        arrow + Vector2(-3, -1), arrow + Vector2(3, -1), arrow + Vector2(0, 3),
    ]), UI.GOLD)


func _cell_center(cell: Vector2i) -> Vector2:
    return (Vector2(cell) + Vector2(0.5, 0.5)) * TILE_SIZE
