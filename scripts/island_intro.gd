extends Node2D

signal scene_changed(active: bool)
signal boss_requested
signal time_skip_requested

const UI := preload("res://scripts/ui_theme.gd")
const StoryMap := preload("res://scripts/story_map_view.gd")
const DUNGEON_ENTRANCE_CELL := Vector2i(16, 12)
const TILE_SIZE := 32.0

enum Phase {
    OPENING,
    FIND_DUNGEON,
    DUNGEON_INTRO,
    EXPLORE_DUNGEON,
    RELIC_FOUND,
    BOSS_INTRO,
    BOSS_AFTERMATH,
    INN_WAKE,
    INNKEEPER,
    COMPLETE,
}

var phase := Phase.OPENING
var relic_found := false
var innkeeper_spoken := false
var _woke_at_inn := false
var _closing := false
var _time := 0.0
var _player_cell := Vector2i.ZERO
var _objective_text := ""
var _dialogue_pages: Array[Dictionary] = []
var _dialogue_index := 0
var _camera: Camera2D
var _scene: Control
var _shade: ColorRect
var _flash: ColorRect
var _title: Label
var _speaker: Label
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
    relic_found = false
    innkeeper_spoken = false
    _woke_at_inn = false
    _player_cell = Vector2i(9, 9)
    _camera.offset = Vector2(-74, -12)
    _show_scene("Le signal sous la mer", [
        {"speaker": "Narration", "text": "L’épave grince contre les rochers. Kael reprend conscience, la radio de sa sœur Nora serrée dans la main."},
        {"speaker": "Kael", "text": "Nora ? Réponds-moi. Le signal vient de quelque part sous l’île…"},
        {"speaker": "Nora — radio", "text": "Kael… l’ancien observatoire. Le sceau cède. Trouve la salle du cœur avant que le Veilleur ne l’ouvre."},
        {"speaker": "Kael", "text": "Je vais te retrouver. Et je refermerai cette brèche."},
    ])


func entered_dungeon() -> void:
    if phase != Phase.FIND_DUNGEON:
        return
    phase = Phase.DUNGEON_INTRO
    _show_scene("Sous l’ancien observatoire", [
        {"speaker": "Narration", "text": "Derrière les ruines du phare, un escalier plonge sous la roche. La radio se rallume à chaque pulsation du sceau."},
        {"speaker": "Nora — enregistrement", "text": "J’ai trouvé le fragment qui commande la grille. Il est dans la salle des archives. Le Veilleur garde le cœur, tout au fond."},
        {"speaker": "Kael", "text": "Tiens bon, Nora. J’arrive."},
    ])


func found_relic() -> void:
    if phase != Phase.EXPLORE_DUNGEON or relic_found:
        return
    relic_found = true
    phase = Phase.RELIC_FOUND
    _show_scene("Le fragment du sceau", [
        {"speaker": "Narration", "text": "Dans les archives, un éclat bleu répond à la radio. Sa chaleur referme tes blessures; les glyphes de la grille s’éteignent un à un."},
        {"speaker": "Nora — enregistrement", "text": "Le Veilleur n’est pas la brèche. Il la retient. Si le cœur tombe, quelque chose devra prendre sa place…"},
        {"speaker": "Kael", "text": "Alors je trouverai une autre solution. Je ne t’abandonne pas."},
    ])


func start_boss_scene() -> void:
    if phase != Phase.EXPLORE_DUNGEON or not relic_found:
        return
    phase = Phase.BOSS_INTRO
    _show_scene("La chambre du cœur", [
        {"speaker": "Narration", "text": "Une masse de pierre se détache du mur. Sous son armure, une lumière noire bat comme un cœur."},
        {"speaker": "Le Veilleur", "text": "Je garde la dernière porte. Derrière elle, le temps se déchire. Tu ne passeras pas."},
        {"speaker": "Nora — radio", "text": "Kael, écoute-moi ! Le sceau est déjà brisé. Arrête-le, ou la brèche atteindra le monde entier !"},
        {"speaker": "Kael", "text": "Je suis venu pour toi, Nora. Je ne reculerai pas."},
    ])


func boss_defeated() -> void:
    phase = Phase.BOSS_AFTERMATH
    _show_scene("Le dernier éclat", [
        {"speaker": "Le Veilleur", "text": "Tu as gagné… mais le cœur n’a jamais fermé la brèche. Il la contenait."},
        {"speaker": "Nora — radio", "text": "Kael, cours ! La lumière… elle nous emporte tous les deux !"},
        {"speaker": "Narration", "text": "Le cœur explose. Une onde blanche engloutit la salle, l’île, puis le ciel. Kael disparaît dans la déchirure."},
    ])


func boss_failed(cell: Vector2i) -> void:
    phase = Phase.EXPLORE_DUNGEON
    update_objective(cell)


func woke_at_inn() -> void:
    _woke_at_inn = true
    _player_cell = StoryMap.INN_START_CELL


func show_innkeeper_scene() -> void:
    if phase != Phase.COMPLETE or not _woke_at_inn or innkeeper_spoken:
        return
    phase = Phase.INNKEEPER
    _show_scene("La voix dans les ruines", [
        {"speaker": "Aubergiste", "text": "Tu as dormi sept ans, étranger. Depuis l’explosion du phare, la Fracture a dévoré les villes et le ciel ne s’est jamais refermé."},
        {"speaker": "Kael", "text": "Nora était avec moi. Où est-elle ?"},
        {"speaker": "Aubergiste", "text": "Je n’ai trouvé que ta radio. Si elle a survécu, quelqu’un dans les ruines saura où chercher."},
        {"speaker": "Kael", "text": "Alors je vais la retrouver. Cette fois, je découvrirai ce qui est arrivé au monde."},
    ])


func update_objective(cell: Vector2i) -> void:
    _player_cell = cell
    var target := Vector2i(-1, -1)
    match phase:
        Phase.FIND_DUNGEON:
            _objective_text = "Retrouver Nora · trouver l’Observatoire enfoui"
            target = DUNGEON_ENTRANCE_CELL
        Phase.EXPLORE_DUNGEON:
            if relic_found:
                _objective_text = "Ouvrir la grille · atteindre le Veilleur"
                target = StoryMap.BOSS_CELL
            else:
                _objective_text = "Explorer l’Observatoire · trouver le fragment du sceau"
                target = StoryMap.RELIC_CELL
        Phase.COMPLETE:
            if _woke_at_inn and not innkeeper_spoken:
                _objective_text = "Comprendre le monde dévasté · parler à l’aubergiste"
                target = StoryMap.INNKEEPER_CELL
            elif innkeeper_spoken:
                _objective_text = "Nouvel objectif · retrouver Nora dans les ruines"
    if _objective_text.is_empty():
        _objective.hide()
        return
    _goal.text = _objective_text + _direction_hint(cell, target)
    _objective.show()


func advance() -> void:
    if not _scene.visible or _closing:
        return
    if _dialogue_index + 1 < _dialogue_pages.size():
        _dialogue_index += 1
        _update_dialogue_page()
        return
    if phase == Phase.BOSS_AFTERMATH:
        _play_time_skip()
        return
    _finish_scene()


func _finish_scene() -> void:
    _closing = true
    if _transition != null and _transition.is_valid():
        _transition.kill()
    _transition = create_tween().set_parallel().set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
    _transition.tween_property(_scene, "modulate:a", 0.0, 0.28)
    _transition.tween_property(_shade, "color:a", 0.0, 0.28)
    _transition.tween_property(_camera, "offset", Vector2.ZERO, 0.28)
    await _transition.finished
    _scene.hide()
    set_process_input(false)
    _closing = false
    match phase:
        Phase.OPENING:
            phase = Phase.FIND_DUNGEON
            update_objective(_player_cell)
            scene_changed.emit(false)
        Phase.DUNGEON_INTRO, Phase.RELIC_FOUND:
            phase = Phase.EXPLORE_DUNGEON
            update_objective(_player_cell)
            scene_changed.emit(false)
        Phase.BOSS_INTRO:
            phase = Phase.EXPLORE_DUNGEON
            scene_changed.emit(false)
            boss_requested.emit()
        Phase.INN_WAKE:
            phase = Phase.COMPLETE
            update_objective(_player_cell)
            scene_changed.emit(false)
        Phase.INNKEEPER:
            phase = Phase.COMPLETE
            innkeeper_spoken = true
            update_objective(_player_cell)
            scene_changed.emit(false)


func _play_time_skip() -> void:
    _closing = true
    if _transition != null and _transition.is_valid():
        _transition.kill()
    _continue_button.disabled = true
    _flash.color.a = 0.0
    var flash_tween := create_tween().set_parallel()
    flash_tween.tween_property(_flash, "color:a", 1.0, 0.08)
    flash_tween.tween_property(_camera, "offset", Vector2(9, -5), 0.12)
    await flash_tween.finished
    var fade_tween := create_tween().set_parallel()
    fade_tween.tween_property(_flash, "color:a", 0.0, 0.24)
    fade_tween.tween_property(_shade, "color:a", 1.0, 0.35)
    await fade_tween.finished
    time_skip_requested.emit()
    await get_tree().create_timer(0.55).timeout
    phase = Phase.INN_WAKE
    _camera.offset = Vector2.ZERO
    _title.text = "Sept ans après"
    _dialogue_pages = [
        {"speaker": "Narration", "text": "Une chambre d’auberge. La poussière couvre les fenêtres barricadées. Au-dehors, les toits sont crevés et les rues ensevelies sous les cendres."},
        {"speaker": "Kael", "text": "Combien de temps… ? Nora !"},
        {"speaker": "Narration", "text": "La radio est muette. Dans le lointain, une cloche sonne au milieu d’une ville morte. Le monde a continué sans lui."},
    ]
    _dialogue_index = 0
    _scene.modulate.a = 1.0
    _shade.color.a = 0.66
    _flash.color.a = 0.0
    _continue_button.disabled = false
    _closing = false
    _update_dialogue_page()
    var reveal := create_tween()
    reveal.tween_property(_shade, "color:a", 0.50, 0.55)


func _show_scene(title: String, pages: Array[Dictionary]) -> void:
    _closing = false
    if _transition != null and _transition.is_valid():
        _transition.kill()
    _objective.hide()
    _dialogue_pages = pages
    _dialogue_index = 0
    _title.text = title
    _update_dialogue_page()
    _continue_button.disabled = false
    _continue_button.text = "Continuer"
    _scene.modulate.a = 1.0
    _shade.color.a = 0.82 if phase == Phase.OPENING else 0.62
    _flash.color.a = 0.0
    queue_redraw()
    _scene.show()
    set_process_input(true)
    _transition = create_tween()
    _transition.tween_property(_shade, "color:a", 0.48, 0.55)
    scene_changed.emit(true)


func _update_dialogue_page() -> void:
    if _dialogue_pages.is_empty():
        return
    var page: Dictionary = _dialogue_pages[_dialogue_index]
    _speaker.text = str(page.get("speaker", "Narration"))
    _line.text = str(page.get("text", ""))
    _continue_button.text = "Continuer" if _dialogue_index + 1 < _dialogue_pages.size() else "Poursuivre"


func _direction_hint(cell: Vector2i, target: Vector2i) -> String:
    if target.x < 0:
        return ""
    var delta := target - cell
    if absi(delta.x) >= absi(delta.y) and delta.x != 0:
        return "     →" if delta.x > 0 else "     ←"
    if delta.y != 0:
        return "     ↓" if delta.y > 0 else "     ↑"
    return ""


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
        var half_width := minf(430.0, _scene.size.x * 0.46)
        card.offset_left = -half_width
        card.offset_right = half_width
    )
    card.offset_left = -430.0
    card.offset_right = 430.0
    card.offset_top = -224.0
    card.offset_bottom = -22.0

    var body := VBoxContainer.new()
    body.add_theme_constant_override("separation", 6)
    card.add_child(body)
    _title = Label.new()
    _title.add_theme_font_size_override("font_size", 27)
    _title.add_theme_color_override("font_color", UI.GOLD)
    body.add_child(_title)
    _speaker = Label.new()
    _speaker.add_theme_font_size_override("font_size", 15)
    _speaker.add_theme_color_override("font_color", Color("#a6c8dd"))
    body.add_child(_speaker)
    _line = Label.new()
    _line.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    _line.add_theme_font_size_override("font_size", 19)
    _line.custom_minimum_size.y = 68
    body.add_child(_line)
    _continue_button = Button.new()
    _continue_button.text = "Continuer"
    _continue_button.tooltip_text = "Touche l’écran ou appuie sur Entrée"
    _continue_button.focus_mode = Control.FOCUS_NONE
    _continue_button.size_flags_horizontal = Control.SIZE_SHRINK_END
    _continue_button.custom_minimum_size = Vector2(190, 50)
    _continue_button.pressed.connect(advance)
    body.add_child(_continue_button)

    _flash = ColorRect.new()
    _flash.color = Color(1.0, 0.98, 0.88, 0.0)
    _flash.mouse_filter = Control.MOUSE_FILTER_IGNORE
    _scene.add_child(_flash)
    _flash.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)


func _process(delta: float) -> void:
    if phase == Phase.FIND_DUNGEON:
        _time += delta
        queue_redraw()


func _draw() -> void:
    if phase != Phase.FIND_DUNGEON:
        return
    var entrance := (Vector2(DUNGEON_ENTRANCE_CELL) + Vector2(0.5, 0.5)) * TILE_SIZE
    var pulse := 0.78 + 0.22 * sin(_time * 3.0)
    draw_rect(Rect2(entrance + Vector2(-13, -2), Vector2(5, 18)), Color("#61534a"))
    draw_rect(Rect2(entrance + Vector2(8, -2), Vector2(5, 18)), Color("#61534a"))
    draw_arc(entrance + Vector2(0, -2), 13.0, PI, TAU, 16, Color("#b2a183"), 3.0, true)
    draw_circle(entrance, 7.0 + pulse * 2.0, Color(0.54, 0.78, 0.92, 0.12))
    var arrow := entrance + Vector2(0, -22.0 - roundf(sin(_time * 4.0) * 2.0))
    draw_colored_polygon(PackedVector2Array([
        arrow + Vector2(-5, -2), arrow + Vector2(5, -2), arrow + Vector2(0, 5),
    ]), UI.FF_BG_DARK)
    draw_colored_polygon(PackedVector2Array([
        arrow + Vector2(-3, -1), arrow + Vector2(3, -1), arrow + Vector2(0, 3),
    ]), UI.GOLD)
