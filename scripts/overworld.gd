extends Node2D

const UiStyle = preload("res://scripts/ui_style.gd")
const Hero = preload("res://scripts/overworld_hero.gd")
const BattleScene = preload("res://scenes/Battle.tscn")
const BOLD_FONT = preload("res://fonts/LiberationSerif-Bold.ttf")
const REGULAR_FONT = preload("res://fonts/LiberationSerif-Regular.ttf")

const TILE := 32
const MAP_W := 46
const MAP_H := 26

const BLOCKED := ["#", "~", "S"]

const COL_GRASS := Color("#2d4735")
const COL_GRASS_DARK := Color("#29412f")
const COL_PATH := Color("#5c4e39")
const COL_PATH_DARK := Color("#524634")
const COL_WATER := Color("#1c3348")
const COL_STONE := Color("#55554f")
const COL_STONE_DARK := Color("#3d403c")
const COL_CANOPY := Color("#3a6645")
const COL_CANOPY_DARK := Color("#2a4a33")
const COL_TRUNK := Color("#241a12")

const SPAWN := Vector2i(12, 22)

var tiles: Array = []
var enemies: Array = []
var grid_pos := SPAWN
var moving := false
var battle_active := false

var hero: Node2D
var camera: Camera2D
var hud_layer: CanvasLayer
var intro_overlay: Control
var start_button: Button
var status_label: Label
var hint_label: Label
var dpad: Control
var battle_layer: CanvasLayer
var battle = null

var touch_dir := Vector2i.ZERO
var step_player: AudioStreamPlayer
var sfx := {}
var muted := false


func _ready() -> void:
    _build_map()
    _build_hero()
    _build_camera()
    _build_audio()
    _build_hud()
    _build_intro()


func _process(_delta: float) -> void:
    if moving or battle_active:
        return
    if intro_overlay != null and intro_overlay.visible:
        return
    var dir := touch_dir
    if dir == Vector2i.ZERO:
        dir = _held_direction()
    if dir != Vector2i.ZERO:
        try_step(dir)


func _held_direction() -> Vector2i:
    if Input.is_physical_key_pressed(KEY_UP) or Input.is_physical_key_pressed(KEY_W):
        return Vector2i(0, -1)
    if Input.is_physical_key_pressed(KEY_DOWN) or Input.is_physical_key_pressed(KEY_S):
        return Vector2i(0, 1)
    if Input.is_physical_key_pressed(KEY_LEFT) or Input.is_physical_key_pressed(KEY_A):
        return Vector2i(-1, 0)
    if Input.is_physical_key_pressed(KEY_RIGHT) or Input.is_physical_key_pressed(KEY_D):
        return Vector2i(1, 0)
    return Vector2i.ZERO


func _unhandled_input(event: InputEvent) -> void:
    if not (event is InputEventKey) or not event.pressed or event.echo:
        return
    if battle_active:
        return
    if intro_overlay != null and intro_overlay.visible:
        return
    match (event as InputEventKey).physical_keycode:
        KEY_UP, KEY_W:
            try_step(Vector2i(0, -1))
        KEY_DOWN, KEY_S:
            try_step(Vector2i(0, 1))
        KEY_LEFT, KEY_A:
            try_step(Vector2i(-1, 0))
        KEY_RIGHT, KEY_D:
            try_step(Vector2i(1, 0))


# ---------------------------------------------------------------- carte

func _build_map() -> void:
    tiles.clear()
    for y in MAP_H:
        var row: Array = []
        for x in MAP_W:
            row.append(".")
        tiles.append(row)

    # Forêt qui borde la clairière.
    for x in MAP_W:
        tiles[0][x] = "#"
        tiles[MAP_H - 1][x] = "#"
        if x % 4 != 1:
            tiles[1][x] = "#"
            tiles[MAP_H - 2][x] = "#"
    for y in MAP_H:
        tiles[y][0] = "#"
        tiles[y][MAP_W - 1] = "#"
        if y % 5 != 2:
            tiles[y][1] = "#"
            tiles[y][MAP_W - 2] = "#"

    # Étang au nord-est.
    for y in range(4, 10):
        for x in range(33, 42):
            tiles[y][x] = "~"
    for x in range(35, 39):
        tiles[3][x] = "~"
    for x in [34, 35, 38, 39]:
        tiles[10][x] = "~"

    # Sanctuaire au nord.
    for y in range(3, 6):
        for x in range(11, 15):
            tiles[y][x] = "S"

    # Chemin principal et sa branche est.
    for y in range(6, 25):
        tiles[y][12] = "="
        tiles[y][13] = "="
    for x in range(14, 31):
        tiles[16][x] = "="
        tiles[17][x] = "="
    for x in range(10, 16):
        tiles[23][x] = "="
        tiles[24][x] = "="

    # Herbes hautes (deux zones).
    for y in range(9, 14):
        for x in range(18, 29):
            tiles[y][x] = ","
    for y in range(19, 23):
        for x in range(20, 31):
            tiles[y][x] = ","

    # Bosquets.
    for y in range(7, 10):
        for x in range(5, 10):
            tiles[y][x] = "#"
    for y in range(14, 18):
        for x in range(34, 41):
            tiles[y][x] = "#"
    for y in range(2, 7):
        tiles[y][10] = "#"
        tiles[y][15] = "#"

    enemies = [
        {"enemy_id": "wraith", "label": "Spectre", "cell": Vector2i(24, 21), "alive": true},
        {"enemy_id": "wolf", "label": "Loup", "cell": Vector2i(13, 16), "alive": true},
        {"enemy_id": "golem", "label": "Gardien", "cell": Vector2i(26, 11), "alive": true},
    ]
    grid_pos = SPAWN


func _is_blocked(cell: Vector2i) -> bool:
    if cell.x < 0 or cell.y < 0 or cell.x >= MAP_W or cell.y >= MAP_H:
        return true
    return BLOCKED.has(str(tiles[cell.y][cell.x]))


func _enemy_at(cell: Vector2i) -> int:
    for i in enemies.size():
        if bool(enemies[i].alive) and enemies[i].cell == cell:
            return i
    return -1


func _cell_center(cell: Vector2i) -> Vector2:
    return Vector2((float(cell.x) + 0.5) * TILE, (float(cell.y) + 0.5) * TILE)


# ---------------------------------------------------------------- déplacement

func try_step(dir: Vector2i) -> void:
    if dir == Vector2i.ZERO or moving or battle_active:
        return
    if intro_overlay != null and intro_overlay.visible:
        return

    hero.set_facing(dir)
    var target := grid_pos + dir
    var enemy_index := _enemy_at(target)
    if enemy_index >= 0:
        _start_battle(enemy_index)
        return
    if _is_blocked(target):
        _play_sfx("ui_move", 0.7, -16.0)
        return

    moving = true
    grid_pos = target
    var tween := create_tween()
    tween.set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
    tween.tween_property(hero, "position", _cell_center(grid_pos), 0.16)
    tween.tween_callback(func() -> void: moving = false)
    _play_sfx("ui_move", 1.35, -22.0)


func _build_hero() -> void:
    hero = Hero.new()
    hero.z_index = 3
    add_child(hero)
    hero.position = _cell_center(grid_pos)


func _build_camera() -> void:
    camera = Camera2D.new()
    camera.position_smoothing_enabled = true
    camera.position_smoothing_speed = 6.0
    camera.limit_left = 0
    camera.limit_top = 0
    camera.limit_right = MAP_W * TILE
    camera.limit_bottom = MAP_H * TILE
    hero.add_child(camera)
    camera.make_current()


# ---------------------------------------------------------------- combat

func _start_battle(enemy_index: int) -> void:
    if battle_active or enemy_index < 0 or enemy_index >= enemies.size():
        return
    battle_active = true
    touch_dir = Vector2i.ZERO
    _play_sfx("ui_confirm", 0.9, -10.0)

    battle_layer = CanvasLayer.new()
    battle_layer.layer = 5
    add_child(battle_layer)

    battle = BattleScene.instantiate()
    battle.encounter_ids = [str(enemies[enemy_index].enemy_id)]
    battle.return_to_map = true
    battle.start_immediately = true
    battle_layer.add_child(battle)
    battle.battle_closed.connect(_on_battle_closed.bind(enemy_index))


func _on_battle_closed(status: String, enemy_index: int) -> void:
    if battle_layer != null:
        battle_layer.queue_free()
    battle_layer = null
    battle = null
    battle_active = false

    if status == "victory" and enemy_index >= 0 and enemy_index < enemies.size():
        enemies[enemy_index]["alive"] = false
        queue_redraw()
        _refresh_status()
        _set_hint("Le gardien se dissipe dans la brume.")
    elif status == "defeat":
        grid_pos = SPAWN
        hero.position = _cell_center(grid_pos)
        _set_hint("Kael se réveille au bord du chemin. Le gardien rôde encore.")
    else:
        _set_hint("Kael reprend son souffle avant de poursuivre.")


# ---------------------------------------------------------------- HUD

func _make_theme() -> Theme:
    var app_theme := Theme.new()
    app_theme.default_font = REGULAR_FONT
    app_theme.default_font_size = 15

    var normal := UiStyle.panel(Color(0.035, 0.045, 0.072, 0.92), UiStyle.BORDER, 8, 1)
    normal.content_margin_left = 16
    normal.content_margin_right = 16
    normal.content_margin_top = 9
    normal.content_margin_bottom = 9
    var hover := UiStyle.panel(Color(0.07, 0.085, 0.12, 0.96), UiStyle.GOLD, 8, 1)
    var pressed := UiStyle.panel(Color(0.11, 0.09, 0.06, 0.98), UiStyle.GOLD_BRIGHT, 8, 1)

    app_theme.set_stylebox("normal", "Button", normal)
    app_theme.set_stylebox("hover", "Button", hover)
    app_theme.set_stylebox("pressed", "Button", pressed)
    app_theme.set_stylebox("focus", "Button", UiStyle.focus_ring())
    app_theme.set_font("font", "Button", BOLD_FONT)
    app_theme.set_font_size("font_size", "Button", 15)
    app_theme.set_color("font_color", "Button", UiStyle.INK)
    app_theme.set_color("font_hover_color", "Button", UiStyle.GOLD_BRIGHT)
    app_theme.set_color("font_pressed_color", "Button", UiStyle.VOID)
    app_theme.set_color("font_focus_color", "Button", UiStyle.GOLD_BRIGHT)
    return app_theme


func _label(text: String, size: int, color: Color) -> Label:
    var label := Label.new()
    label.text = text
    label.add_theme_font_size_override("font_size", size)
    label.add_theme_color_override("font_color", color)
    label.mouse_filter = Control.MOUSE_FILTER_IGNORE
    return label


func _build_hud() -> void:
    hud_layer = CanvasLayer.new()
    hud_layer.layer = 2
    add_child(hud_layer)

    var vignette := TextureRect.new()
    var gradient := Gradient.new()
    gradient.colors = PackedColorArray([Color(0, 0, 0, 0), Color(0.008, 0.012, 0.024, 0.45)])
    gradient.offsets = PackedFloat32Array([0.5, 1.0])
    var texture := GradientTexture2D.new()
    texture.gradient = gradient
    texture.fill = GradientTexture2D.FILL_RADIAL
    texture.fill_from = Vector2(0.5, 0.5)
    texture.fill_to = Vector2(0.5, 1.0)
    texture.width = 320
    texture.height = 320
    vignette.texture = texture
    vignette.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
    vignette.stretch_mode = TextureRect.STRETCH_SCALE
    vignette.mouse_filter = Control.MOUSE_FILTER_IGNORE
    hud_layer.add_child(vignette)
    vignette.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

    # Bandeau de titre.
    var plate := PanelContainer.new()
    var plate_style := UiStyle.panel(Color(0.03, 0.04, 0.065, 0.9), UiStyle.BORDER, 10, 1)
    plate_style.content_margin_left = 18
    plate_style.content_margin_right = 18
    plate_style.content_margin_top = 10
    plate_style.content_margin_bottom = 10
    plate.add_theme_stylebox_override("panel", plate_style)
    plate.mouse_filter = Control.MOUSE_FILTER_IGNORE
    hud_layer.add_child(plate)
    plate.position = Vector2(24, 20)

    var column := VBoxContainer.new()
    column.add_theme_constant_override("separation", 2)
    column.mouse_filter = Control.MOUSE_FILTER_IGNORE
    plate.add_child(column)

    var title := _label("AUBE FRACTURÉE", 19, UiStyle.INK)
    title.add_theme_font_override("font", BOLD_FONT)
    column.add_child(title)
    column.add_child(_label("CLAIRIÈRE DU SANCTUAIRE", 9, UiStyle.GOLD))
    status_label = _label("GARDIENS 3 / 3", 10, UiStyle.MUTED)
    column.add_child(status_label)

    # Consigne en bas au centre.
    hint_label = _label(
        "ZQSD / flèches pour marcher · approche un gardien pour l'affronter",
        12,
        UiStyle.MUTED
    )
    hint_label.add_theme_color_override("font_outline_color", Color(0.01, 0.01, 0.02, 0.95))
    hint_label.add_theme_constant_override("outline_size", 4)
    hint_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    hud_layer.add_child(hint_label)
    hint_label.set_anchors_preset(Control.PRESET_BOTTOM_WIDE)
    hint_label.offset_left = 24
    hint_label.offset_right = -24
    hint_label.offset_top = -50
    hint_label.offset_bottom = -18

    _build_dpad()


func _build_dpad() -> void:
    if not (DisplayServer.is_touchscreen_available() or OS.has_feature("mobile")):
        return

    dpad = Control.new()
    dpad.mouse_filter = Control.MOUSE_FILTER_IGNORE
    hud_layer.add_child(dpad)
    dpad.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
    dpad.position = Vector2(26, -200)
    dpad.size = Vector2(174, 174)

    var grid := GridContainer.new()
    grid.columns = 3
    grid.add_theme_constant_override("h_separation", 6)
    grid.add_theme_constant_override("v_separation", 6)
    grid.mouse_filter = Control.MOUSE_FILTER_IGNORE
    dpad.add_child(grid)
    grid.position = Vector2.ZERO

    var app_theme := _make_theme()
    var slots := [
        "", "▲", "",
        "◀", "", "▶",
        "", "▼", ""
    ]
    var dirs := [
        Vector2i.ZERO, Vector2i(0, -1), Vector2i.ZERO,
        Vector2i(-1, 0), Vector2i.ZERO, Vector2i(1, 0),
        Vector2i.ZERO, Vector2i(0, 1), Vector2i.ZERO
    ]
    for i in slots.size():
        var dir: Vector2i = dirs[i]
        if dir == Vector2i.ZERO:
            var spacer := Control.new()
            spacer.custom_minimum_size = Vector2(54, 54)
            spacer.mouse_filter = Control.MOUSE_FILTER_IGNORE
            grid.add_child(spacer)
            continue
        var button := Button.new()
        button.text = slots[i]
        button.custom_minimum_size = Vector2(54, 54)
        button.theme = app_theme
        button.focus_mode = Control.FOCUS_NONE
        button.add_theme_font_size_override("font_size", 20)
        button.modulate = Color(1, 1, 1, 0.8)
        button.button_down.connect(_on_dpad_down.bind(dir))
        button.button_up.connect(_on_dpad_up.bind(dir))
        grid.add_child(button)


func _on_dpad_down(dir: Vector2i) -> void:
    touch_dir = dir
    try_step(dir)


func _on_dpad_up(dir: Vector2i) -> void:
    if touch_dir == dir:
        touch_dir = Vector2i.ZERO


func _set_hint(text: String) -> void:
    if hint_label != null:
        hint_label.text = text


func _refresh_status() -> void:
    if status_label == null:
        return
    var alive := 0
    for entry in enemies:
        if bool(entry.alive):
            alive += 1
    status_label.text = "GARDIENS %d / %d" % [alive, enemies.size()]
    if alive == 0:
        _set_hint("La voie du sanctuaire est libre.")


func _build_intro() -> void:
    intro_overlay = ColorRect.new()
    intro_overlay.color = Color(0.015, 0.02, 0.035, 0.9)
    intro_overlay.mouse_filter = Control.MOUSE_FILTER_STOP
    hud_layer.add_child(intro_overlay)
    intro_overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

    var center := CenterContainer.new()
    intro_overlay.add_child(center)
    center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

    var panel := PanelContainer.new()
    var style := UiStyle.panel(Color(0.03, 0.04, 0.065, 0.95), UiStyle.BORDER, 14, 1)
    style.content_margin_left = 40
    style.content_margin_right = 40
    style.content_margin_top = 30
    style.content_margin_bottom = 30
    panel.add_theme_stylebox_override("panel", style)
    center.add_child(panel)

    var column := VBoxContainer.new()
    column.add_theme_constant_override("separation", 10)
    column.custom_minimum_size = Vector2(560, 0)
    panel.add_child(column)

    var eyebrow := _label("PROLOGUE", 10, UiStyle.GOLD)
    eyebrow.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    column.add_child(eyebrow)

    var title := _label("AUBE FRACTURÉE", 40, UiStyle.INK)
    title.add_theme_font_override("font", BOLD_FONT)
    title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    title.add_theme_color_override("font_outline_color", Color(0.01, 0.01, 0.02, 0.9))
    title.add_theme_constant_override("outline_size", 4)
    column.add_child(title)

    var rule := _label("—", 12, UiStyle.GOLD)
    rule.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    column.add_child(rule)

    var portrait_frame := PanelContainer.new()
    portrait_frame.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
    var frame_style := UiStyle.panel(Color(0.02, 0.03, 0.05, 0.9), UiStyle.BORDER, 8, 1)
    frame_style.content_margin_left = 3
    frame_style.content_margin_right = 3
    frame_style.content_margin_top = 3
    frame_style.content_margin_bottom = 3
    portrait_frame.add_theme_stylebox_override("panel", frame_style)
    column.add_child(portrait_frame)

    var portrait := TextureRect.new()
    portrait.texture = load("res://art/hero_kael.jpg")
    portrait.custom_minimum_size = Vector2(96, 124)
    portrait.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
    portrait.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
    portrait.clip_contents = true
    portrait_frame.add_child(portrait)

    var name_label := _label("KAEL · CHEVALIER", 11, UiStyle.GOLD_BRIGHT)
    name_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    column.add_child(name_label)

    var story := _label(
        "Le cristal d'aube s'est brisé. Kael est seul dans la clairière : "
        + "trois gardiens corrompus rôdent entre lui et le sanctuaire.",
        14,
        UiStyle.MUTED
    )
    story.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    story.custom_minimum_size = Vector2(540, 0)
    story.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    column.add_child(story)

    start_button = Button.new()
    start_button.text = "PARTIR"
    start_button.theme = _make_theme()
    start_button.custom_minimum_size = Vector2(260, 48)
    start_button.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
    start_button.pressed.connect(_on_start_pressed)
    column.add_child(start_button)

    var controls := _label(
        "ZQSD / flèches / tactile  ·  approche un gardien pour engager le combat",
        9,
        UiStyle.DIM
    )
    controls.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    column.add_child(controls)

    start_button.grab_focus()


func _on_start_pressed() -> void:
    _play_sfx("ui_confirm")
    if intro_overlay == null:
        return
    var tween := create_tween()
    tween.tween_property(intro_overlay, "modulate:a", 0.0, 0.25)
    tween.tween_callback(func() -> void: intro_overlay.visible = false)


# ---------------------------------------------------------------- audio

func _build_audio() -> void:
    for id in ["ui_move", "ui_confirm", "victory"]:
        var path := "res://audio/%s.wav" % id
        if ResourceLoader.exists(path):
            sfx[id] = load(path)
    step_player = AudioStreamPlayer.new()
    step_player.bus = "Master"
    add_child(step_player)


func _play_sfx(id: String, pitch: float = 1.0, volume_db: float = -8.0) -> void:
    if muted or not sfx.has(id) or step_player == null:
        return
    step_player.stream = sfx[id]
    step_player.pitch_scale = pitch
    step_player.volume_db = volume_db
    step_player.play()


# ---------------------------------------------------------------- rendu

func _hash(x: int, y: int) -> float:
    var h: int = (x * 73856093) ^ (y * 19349663)
    h = (h ^ (h >> 13)) * 1274126177
    return float(absi(h % 1024)) / 1024.0


func _draw() -> void:
    for y in MAP_H:
        for x in MAP_W:
            _draw_tile(x, y, str(tiles[y][x]))
    _draw_shrine_glow()
    _draw_enemies()


func _draw_tile(x: int, y: int, kind: String) -> void:
    var origin := Vector2(x * TILE, y * TILE)
    var rect := Rect2(origin, Vector2(TILE, TILE))
    var r := _hash(x, y)

    if kind == "~":
        draw_rect(rect, COL_WATER)
        draw_rect(rect, Color(0.1, 0.16, 0.24, 0.35))
        var wave := origin + Vector2(4.0, 8.0 + r * 16.0)
        draw_line(wave, wave + Vector2(12, 0), Color(0.45, 0.66, 0.76, 0.22), 1.5)
        draw_line(wave + Vector2(6, 7), wave + Vector2(19, 7), Color(0.45, 0.66, 0.76, 0.13), 1.5)
        return

    if kind == "=":
        draw_rect(rect, COL_PATH)
        if r < 0.3:
            draw_rect(rect, Color(0, 0, 0, 0.05))
        draw_circle(origin + Vector2(8 + r * 14, 12 + r * 8), 1.6, Color(0.3, 0.27, 0.21, 0.75))
        draw_circle(origin + Vector2(22 - r * 10, 24 - r * 6), 1.2, Color(0.3, 0.27, 0.21, 0.65))
        return

    if kind == "#":
        draw_rect(rect, COL_GRASS_DARK)
        draw_rect(Rect2(origin + Vector2(14, 20), Vector2(4, 10)), COL_TRUNK)
        var radius := 11.0 + r * 4.5
        draw_circle(origin + Vector2(16, 14), radius, COL_CANOPY_DARK)
        draw_circle(origin + Vector2(11.5 + r * 2.5, 16.5), radius * 0.7, COL_CANOPY)
        draw_circle(origin + Vector2(20.5 - r * 2.5, 16.5), radius * 0.64, COL_CANOPY)
        draw_circle(origin + Vector2(16 - r * 2.0, 9.5), radius * 0.58, COL_CANOPY)
        draw_circle(origin + Vector2(14, 11), 3.0, Color(0.32, 0.46, 0.32, 0.9))
        return

    if kind == "S":
        draw_rect(rect, COL_STONE if r > 0.3 else COL_STONE_DARK)
        draw_line(origin + Vector2(0, 0), origin + Vector2(TILE, 0), Color(0.28, 0.28, 0.26, 0.9), 1.0)
        draw_line(origin + Vector2(0, 0), origin + Vector2(0, TILE), Color(0.28, 0.28, 0.26, 0.9), 1.0)
        if r > 0.75:
            draw_circle(origin + Vector2(16, 16), 2.0, Color(0.72, 0.66, 0.5, 0.5))
        return

    if kind == ",":
        draw_rect(rect, COL_GRASS_DARK)
        for i in 4:
            var bx := origin.x + 5.0 + i * 6.0 + r * 4.0
            var by := origin.y + 24.0 - (i % 2) * 4.0
            draw_line(Vector2(bx, by), Vector2(bx + 1.5, by - 12.0), Color(0.24, 0.42, 0.28, 0.95), 2.0)
            draw_line(Vector2(bx + 3, by), Vector2(bx + 4.5, by - 8.0), Color(0.21, 0.36, 0.25, 0.9), 1.6)
        return

    draw_rect(rect, COL_GRASS)
    if r < 0.24:
        draw_rect(rect, Color(0, 0, 0, 0.05))
    var jitter := Vector2((r - 0.5) * 9.0, (fposmod(r * 7.0, 1.0) - 0.5) * 7.0)
    if r > 0.46:
        draw_line(
            origin + jitter + Vector2(10, 22),
            origin + jitter + Vector2(12, 16),
            Color(0.24, 0.41, 0.28, 0.85),
            1.6
        )
    if r > 0.78:
        draw_line(
            origin + jitter + Vector2(19, 24),
            origin + jitter + Vector2(18, 18),
            Color(0.24, 0.41, 0.28, 0.75),
            1.6
        )
    if r < 0.06:
        draw_circle(origin + Vector2(16, 16), 2.4, Color(0.78, 0.7, 0.46, 0.55))
    elif r > 0.93:
        draw_circle(origin + Vector2(20, 12), 1.7, Color(0.6, 0.7, 0.9, 0.45))


func _draw_shrine_glow() -> void:
    var center := Vector2(12.5 * TILE, 4.5 * TILE)
    draw_circle(center, 74.0, Color(0.72, 0.82, 0.95, 0.04))
    draw_circle(center, 52.0, Color(0.8, 0.88, 1.0, 0.05))
    draw_circle(center, 26.0, Color(0.9, 0.94, 1.0, 0.08))
    var crystal := PackedVector2Array([
        center + Vector2(0, -18), center + Vector2(9, 0),
        center + Vector2(0, 20), center + Vector2(-9, 0)
    ])
    draw_colored_polygon(crystal, Color(0.76, 0.9, 1.0, 0.78))
    draw_polyline(
        PackedVector2Array([
            center + Vector2(0, -18), center + Vector2(9, 0),
            center + Vector2(0, 20), center + Vector2(-9, 0),
            center + Vector2(0, -18)
        ]),
        Color(0.95, 0.99, 1.0, 0.9),
        1.4
    )


func _draw_enemies() -> void:
    for entry in enemies:
        if not bool(entry.alive):
            continue
        var center: Vector2 = _cell_center(entry.cell) + Vector2(0, -8)
        draw_circle(center, 18.0, Color(0.55, 0.2, 0.35, 0.14))
        draw_circle(center, 12.0, Color(0.1, 0.07, 0.13, 0.95))
        draw_circle(center, 9.5, Color(0.22, 0.14, 0.28, 1.0))
        draw_circle(center + Vector2(-3.4, -2.0), 1.9, Color(0.95, 0.55, 0.5, 0.95))
        draw_circle(center + Vector2(3.4, -2.0), 1.9, Color(0.95, 0.55, 0.5, 0.95))
        draw_circle(center + Vector2(0, 6.0), 6.0, Color(0.16, 0.1, 0.2, 0.85))
        draw_string(
            BOLD_FONT,
            center + Vector2(-60, 30),
            str(entry.label),
            HORIZONTAL_ALIGNMENT_CENTER,
            120,
            10,
            Color(0.85, 0.78, 0.66, 0.9)
        )
