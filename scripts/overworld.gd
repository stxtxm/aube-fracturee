extends Node2D

# Carte fixe, un héros, des herbes hautes : boucle simple façon Pokémon.

const MapView = preload("res://scripts/map_view.gd")
const HeroSprite = preload("res://scripts/hero_sprite.gd")
const UiTheme = preload("res://scripts/ui_theme.gd")
const VirtualJoystickScript = preload("res://scripts/virtual_joystick.gd")
const BattleScene = preload("res://scenes/Battle.tscn")
const UpdateService = preload("res://scripts/update_service.gd")
const UpdatePanel = preload("res://scripts/update_panel.gd")

const TILE := 32
const START_CELL := Vector2i(9, 9)
# Zoom caméra : plus éloigné pour voir plus de la carte.
const CAMERA_ZOOM := 2.75
const ENCOUNTER_CHANCE := 0.24
const GOAL_WINS := 6
const XP_BASE := 10
const STEP_DURATION := 0.105
const STEP_SPEED := float(TILE) / STEP_DURATION

enum State { EXPLORE, BATTLE, ENDING }

const MAP_ROWS := [
    "################################################",
    "################################################",
    "##............................................##",
    "##............................................##",
    "##.##.RRRRRRR.##......###.........sssssssssss.##",
    "##.#..RRRRRRR.#.......#....**.....s~~~~~~~~~s.##",
    "##.....HHHHH....**.........*......s~~~~~~~~~s.##",
    "##.....HHDHH....*.................s~~~~~~~~~s.##",
    "##.......=........................s~~~~~~~~~s.##",
    "##..**...=......#..........##.....s~~~~~~~~~s.##",
    "##.**...S=......#..........#......s~~~~~~~~~s.##",
    "##.......=........................s~~~~~~~~~s.##",
    "##.===============================s~~~~~~~~~s.##",
    "##.===============================sssssssssss.##",
    "##.............**...=.............=...........##",
    "##..................=..........#..=...........##",
    "##..................=...,,,,,,,,,.=...........##",
    "##...,,,,,,,,,,.....=...,,,,,,,,,.=....**.....##",
    "##...,,,,,,,,,,.##..=...,,,,,,,,,.=....*......##",
    "##...,,,,,,,,,,.#...=.##,,,,,,,,,.=...........##",
    "##.##,,,,,,,,,,.....=.#.,,,,,,,,,.=.##........##",
    "##.#.,,,,,,,,,,.....=...,,,,,,,,,.=.#.........##",
    "##...,,,,,,,,,,.....=...,,,,,,,,,.=...........##",
    "##.......##.........=.............=...........##",
    "##.......#..........=.........................##",
    "##.........,,,,,,,,.=....,,,,,,,...........*..##",
    "##.........,,,,,,,,.=....,,,,,,,....**.....*..##",
    "##....**...,,,,,,,,.=....,,,,,,,..............##",
    "##.........,,,,,,,,.=....,,,,,,,......##......##",
    "##.........,,,,,,,,.=....,,,,,,,......#.......##",
    "##.........,,,,,,,,.=....,,,,,,,..............##",
    "##.........,,,,,,,,.=.........................##",
    "##............................................##",
    "##..................###.......................##",
    "################################################",
    "################################################",
]

var map_width := 0
var map_height := 0
var tiles: Array = []

var hero_cell := START_CELL
var facing := Vector2i.DOWN
var moving := false
var held_dir := Vector2i.ZERO
var step_cooldown := 0.0
var _move_target_pos := Vector2.ZERO
var state := State.EXPLORE

var level := 1
var xp := 0
var xp_needed := XP_BASE
var wins := 0
var hp := 36

var rng := RandomNumberGenerator.new()
var game_theme: Theme

var map_view
var hero
var camera: Camera2D
var hud_layer: CanvasLayer
var touch_layer: CanvasLayer
var joystick: Control
var battle_layer: CanvasLayer
var battle

var hp_bar: ProgressBar
var name_label: Label
var hp_text: Label
var wins_label: Label
var toast: Label
var toast_tween: Tween
var ending: Control

var update_service
var update_panel
var update_button: Button
var _startup_check_done := false


func _ready() -> void:
    rng.randomize()
    _parse_map()
    game_theme = UiTheme.build()

    map_view = MapView.new()
    map_view.name = "MapView"
    add_child(map_view)
    map_view.setup(tiles, map_width, map_height)

    hero = HeroSprite.new()
    hero.name = "Hero"
    hero.position = _cell_center(START_CELL)
    add_child(hero)
    hero.set_facing(facing)
    hero.footstep.connect(_spawn_dust)
    hp = _max_hp()

    camera = Camera2D.new()
    camera.name = "Camera"
    camera.zoom = Vector2(CAMERA_ZOOM, CAMERA_ZOOM)
    camera.position_smoothing_enabled = true
    camera.position_smoothing_speed = 10.0
    camera.limit_left = 0
    camera.limit_top = 0
    camera.limit_right = map_width * TILE
    camera.limit_bottom = map_height * TILE
    camera.limit_smoothed = true
    hero.add_child(camera)
    camera.make_current()

    _build_hud()
    _build_touch_controls()
    _build_updater()
    _update_hud()
    _toast("Herbes hautes : des créatures rôdent...")
    _confirm_boot()
    call_deferred("_startup_update_check")


func _draw() -> void:
    var margin := 320.0
    var width := maxf(1.0, float(map_width) * float(TILE))
    var height := maxf(1.0, float(map_height) * float(TILE))
    draw_rect(Rect2(-margin, -margin, width + margin * 2.0, height + margin * 2.0), Color("#3f7a35"))


func _parse_map() -> void:
    map_height = MAP_ROWS.size()
    tiles.clear()
    map_width = 0
    for y in map_height:
        var row_text: String = MAP_ROWS[y]
        if y == 0:
            map_width = row_text.length()
        elif row_text.length() != map_width:
            push_error("Carte: ligne %d longue de %d au lieu de %d" % [y, row_text.length(), map_width])
        var row := PackedByteArray()
        row.resize(map_width)
        for x in map_width:
            var ch := "."
            if x < row_text.length():
                ch = row_text.substr(x, 1)
            row[x] = MapView.tile_from_char(ch)
        tiles.append(row)


func _max_hp() -> int:
    return 30 + level * 6


func _atk() -> int:
    return 9 + level * 2


func _defense() -> int:
    return 2 + level


func _cell_center(cell: Vector2i) -> Vector2:
    return Vector2(cell.x + 0.5, cell.y + 0.5) * float(TILE)


func tile_at(cell: Vector2i) -> int:
    if map_view == null:
        return MapView.Tile.TREE
    return map_view.tile_at(cell)


func _is_walkable(cell: Vector2i) -> bool:
    if cell.x < 0 or cell.y < 0 or cell.x >= map_width or cell.y >= map_height:
        return false
    return not MapView.solid(tile_at(cell))


func _process(delta: float) -> void:
    _enforce_camera_zoom()
    var gameplay_blocked: bool = update_panel != null and update_panel.blocks_gameplay()
    if touch_layer != null:
        touch_layer.visible = not gameplay_blocked and state == State.EXPLORE
    if state != State.EXPLORE:
        return
    step_cooldown -= delta
    if moving:
        _advance_move(delta)
        return
    if step_cooldown > 0.0:
        if hero != null:
            hero.set_walking(false)
        return
    var dir := held_dir
    if dir == Vector2i.ZERO:
        dir = _keyboard_dir()
    if dir != Vector2i.ZERO:
        _try_step(dir)
    else:
        if hero != null:
            hero.set_walking(false)


func _advance_move(delta: float) -> void:
    if hero == null or not is_instance_valid(hero):
        moving = false
        return
    var remaining := delta
    for _i in range(4):
        if not moving or state != State.EXPLORE:
            return
        var to_target: Vector2 = _move_target_pos - hero.position
        var dist := to_target.length()
        if dist < 0.001:
            hero.position = _move_target_pos
            _on_step_finished()
            if not moving or remaining <= 0.0:
                return
            continue
        var step_dist := STEP_SPEED * remaining
        if dist <= step_dist:
            var used := dist / STEP_SPEED
            hero.position = _move_target_pos
            remaining -= used
            _on_step_finished()
            if not moving or remaining <= 0.0:
                return
            continue
        hero.position += to_target / dist * step_dist
        return


func _enforce_camera_zoom() -> void:
    if camera == null or not is_instance_valid(camera):
        return
    var target_zoom := Vector2(CAMERA_ZOOM, CAMERA_ZOOM)
    if camera.zoom != target_zoom:
        camera.zoom = target_zoom


func _keyboard_dir() -> Vector2i:
    if Input.is_key_pressed(KEY_UP) or Input.is_key_pressed(KEY_W) or Input.is_key_pressed(KEY_Z):
        return Vector2i.UP
    if Input.is_key_pressed(KEY_DOWN) or Input.is_key_pressed(KEY_S):
        return Vector2i.DOWN
    if Input.is_key_pressed(KEY_LEFT) or Input.is_key_pressed(KEY_A) or Input.is_key_pressed(KEY_Q):
        return Vector2i.LEFT
    if Input.is_key_pressed(KEY_RIGHT) or Input.is_key_pressed(KEY_D):
        return Vector2i.RIGHT
    return Vector2i.ZERO


func _try_step(dir: Vector2i) -> void:
    if state != State.EXPLORE or dir == Vector2i.ZERO:
        return
    facing = dir
    hero.set_facing(dir)
    var target := hero_cell + dir
    if not _is_walkable(target):
        hero.bump(dir)
        step_cooldown = 0.12
        return
    hero_cell = target
    moving = true
    step_cooldown = 0.0
    _move_target_pos = _cell_center(target)
    hero.set_walking(true)


func _on_step_finished() -> void:
    moving = false
    if hero != null:
        hero.position = _cell_center(hero_cell)
    if state != State.EXPLORE:
        if hero != null:
            hero.set_walking(false)
        return
    if _is_tall_grass(hero_cell) and randf() < ENCOUNTER_CHANCE:
        _start_battle()
        return
    if wins >= GOAL_WINS:
        _show_ending()
        return
    var dir := held_dir
    if dir == Vector2i.ZERO:
        dir = _keyboard_dir()
    if dir != Vector2i.ZERO:
        _try_step(dir)
        if moving:
            return
    if hero != null:
        hero.set_walking(false)

func _spawn_dust(pos: Vector2) -> void:
    if state != State.EXPLORE:
        return
    var dust := CPUParticles2D.new()
    dust.position = pos
    dust.emitting = true
    dust.one_shot = true
    dust.explosiveness = 0.95
    dust.amount = 5
    dust.lifetime = 0.35
    dust.direction = Vector2(0, -1)
    dust.spread = 70.0
    dust.gravity = Vector2(0, 30)
    dust.initial_velocity_min = 8.0
    dust.initial_velocity_max = 18.0
    dust.scale_amount_min = 1.5
    dust.scale_amount_max = 3.0
    dust.color = Color(0.82, 0.76, 0.62, 0.55)
    dust.z_index = 1
    add_child(dust)
    var timer := get_tree().create_timer(0.6)
    timer.timeout.connect(dust.queue_free)


func _tier_for_wins() -> int:
    if wins >= 4:
        return 3
    if wins >= 2:
        return 2
    return 1


func _foe_for_tier(tier: int) -> Dictionary:
    match tier:
        2:
            return {"name": "Loup cendré", "kind": "loup"}
        3:
            return {"name": "Spectre d'aube", "kind": "spectre"}
        _:
            return {"name": "Gobelin mousse", "kind": "gobelin"}


func _start_battle() -> void:
    if state != State.EXPLORE:
        return
    state = State.BATTLE
    held_dir = Vector2i.ZERO
    moving = false
    hero.set_walking(false)
    var tier := _tier_for_wins()
    var foe := _foe_for_tier(tier)
    # En headless (tests CI), on saute la transition visuelle.
    if DisplayServer.get_name() == "headless":
        _spawn_battle_layer(tier, foe)
        return
    # Petite transition avant le combat
    var flash_layer := CanvasLayer.new()
    flash_layer.layer = 5
    add_child(flash_layer)
    var flash := ColorRect.new()
    flash.color = Color(1, 1, 1, 0.0)
    flash.set_anchors_preset(Control.PRESET_FULL_RECT)
    flash.mouse_filter = Control.MOUSE_FILTER_IGNORE
    flash_layer.add_child(flash)
    var ft := create_tween()
    ft.tween_property(flash, "color:a", 0.55, 0.12)
    ft.tween_property(flash, "color:a", 0.0, 0.18)
    ft.finished.connect(func():
        if not is_instance_valid(flash_layer) or not is_inside_tree():
            if is_instance_valid(flash_layer):
                flash_layer.queue_free()
            return
        flash_layer.queue_free()
        if state != State.BATTLE:
            return
        _spawn_battle_layer(tier, foe)
    )


func _spawn_battle_layer(tier: int, foe: Dictionary) -> void:
    if state != State.BATTLE:
        return
    battle_layer = CanvasLayer.new()
    battle_layer.name = "BattleLayer"
    battle_layer.layer = 6
    add_child(battle_layer)
    battle = BattleScene.instantiate()
    battle_layer.add_child(battle)
    battle.finished.connect(_on_battle_finished)
    battle.setup({
        "hero_name": "Kael",
        "level": level,
        "hp": hp,
        "max_hp": _max_hp(),
        "atk": _atk(),
        "defense": _defense(),
        "tier": tier,
        "foe_name": foe["name"],
        "foe_kind": foe["kind"],
        "seed": rng.randi(),
    })


func _on_battle_finished(result: Dictionary) -> void:
    if battle_layer != null:
        battle_layer.queue_free()
        battle_layer = null
        battle = null
    if state != State.BATTLE:
        return
    state = State.EXPLORE
    step_cooldown = 0.2
    hp = clampi(int(result.get("hp", hp)), 0, _max_hp())
    if bool(result.get("won", false)):
        wins += 1
        xp += int(result.get("xp", 0))
        hp = mini(_max_hp(), hp + 6)
        var leveled := false
        while xp >= xp_needed:
            xp -= xp_needed
            level += 1
            xp_needed += 6
            leveled = true
        if leveled:
            hp = _max_hp()
            _toast("Niveau %d ! PV restaurés." % level)
        elif wins < GOAL_WINS:
            _toast("Victoire ! Créatures : %d/%d" % [wins, GOAL_WINS])
        _update_hud()
        if wins >= GOAL_WINS:
            _show_ending()
    elif bool(result.get("lost", false)):
        hp = _max_hp()
        hero_cell = START_CELL
        hero.position = _cell_center(START_CELL)
        if camera != null:
            camera.reset_smoothing()
        _toast("Kael se réveille au village.")
        _update_hud()
    else:
        _toast("Kael s'échappe.")
        _update_hud()


func _build_hud() -> void:
    hud_layer = CanvasLayer.new()
    hud_layer.name = "Hud"
    hud_layer.layer = 2
    add_child(hud_layer)
    var root := Control.new()
    root.name = "HudRoot"
    root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    root.mouse_filter = Control.MOUSE_FILTER_IGNORE
    root.theme = game_theme
    hud_layer.add_child(root)

    var panel := PanelContainer.new()
    _place(panel, 0, 0, 0, 0, 24, 24, 364, 136)
    root.add_child(panel)
    var box := VBoxContainer.new()
    box.add_theme_constant_override("separation", 4)
    panel.add_child(box)
    var row := HBoxContainer.new()
    box.add_child(row)
    name_label = Label.new()
    name_label.text = "Kael"
    name_label.add_theme_font_size_override("font_size", 21)
    name_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    row.add_child(name_label)
    hp_text = Label.new()
    hp_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
    hp_text.add_theme_font_size_override("font_size", 15)
    hp_text.add_theme_color_override("font_color", UiTheme.INK_SOFT)
    row.add_child(hp_text)
    hp_bar = UiTheme.hp_bar(UiTheme.GREEN, 16)
    box.add_child(hp_bar)
    wins_label = Label.new()
    wins_label.add_theme_font_size_override("font_size", 15)
    wins_label.add_theme_color_override("font_color", UiTheme.INK_SOFT)
    box.add_child(wins_label)

    var hint := PanelContainer.new()
    _place(hint, 1, 0, 1, 0, -308, 24, -24, 92)
    root.add_child(hint)
    var hint_label := Label.new()
    if _touch_device():
        hint_label.text = "Joystick tactile\nen bas à gauche"
    else:
        hint_label.text = "Flèches / ZQSD\npour se déplacer"
    hint_label.add_theme_font_size_override("font_size", 15)
    hint_label.add_theme_color_override("font_color", UiTheme.INK_SOFT)
    hint.add_child(hint_label)

    update_button = Button.new()
    update_button.text = "MAJ"
    update_button.custom_minimum_size = Vector2(84, 40)
    update_button.focus_mode = Control.FOCUS_ALL
    update_button.pressed.connect(_on_update_button_pressed)
    _place(update_button, 1, 0, 1, 0, -108, 100, -24, 140)
    root.add_child(update_button)

    toast = Label.new()
    _place(toast, 0.5, 0, 0.5, 0, -340, 142, 340, 192)
    toast.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    toast.add_theme_font_size_override("font_size", 24)
    toast.add_theme_color_override("font_color", Color("#fff8e7"))
    toast.add_theme_color_override("font_outline_color", Color("#3a2a1a"))
    toast.add_theme_constant_override("outline_size", 6)
    toast.modulate.a = 0.0
    root.add_child(toast)


func _update_hud() -> void:
    if hp_bar == null:
        return
    var max_hp := _max_hp()
    hp = clampi(hp, 0, max_hp)
    hp_bar.max_value = max_hp
    hp_bar.value = hp
    UiTheme.tint_hp(hp_bar, float(hp) / float(max_hp))
    name_label.text = "Kael  ·  Nv. %d" % level
    hp_text.text = "%d / %d PV" % [hp, max_hp]
    wins_label.text = "Créatures : %d / %d   ·   XP %d/%d" % [wins, GOAL_WINS, xp, xp_needed]


func _toast(text: String) -> void:
    if toast == null:
        return
    toast.text = text
    toast.modulate.a = 1.0
    if toast_tween != null and toast_tween.is_valid():
        toast_tween.kill()
    toast_tween = create_tween()
    toast_tween.tween_interval(1.8)
    toast_tween.tween_property(toast, "modulate:a", 0.0, 0.6)


func _touch_device() -> bool:
    return DisplayServer.is_touchscreen_available() or OS.has_feature("mobile") or OS.has_feature("android")


func _build_touch_controls(force: bool = false) -> void:
    if touch_layer != null:
        touch_layer.queue_free()
        touch_layer = null
        joystick = null
    if not force and not _touch_device():
        return
    touch_layer = CanvasLayer.new()
    touch_layer.name = "TouchControls"
    touch_layer.layer = 1
    add_child(touch_layer)

    joystick = VirtualJoystickScript.new()
    var visual_side: float = float(joystick.get("base_radius")) * 2.0
    var hit_padding := 18.0
    var side: float = visual_side + hit_padding * 2.0
    var margin := 18.0
    joystick.anchor_left = 0.0
    joystick.anchor_top = 1.0
    joystick.anchor_right = 0.0
    joystick.anchor_bottom = 1.0
    joystick.offset_left = margin
    joystick.offset_top = -(side + margin)
    joystick.offset_right = margin + side
    joystick.offset_bottom = -margin
    joystick.connect("direction_changed", _on_joystick_direction_changed)
    touch_layer.add_child(joystick)


func _on_joystick_direction_changed(dir: Vector2i) -> void:
    if state != State.EXPLORE:
        if dir == Vector2i.ZERO:
            held_dir = Vector2i.ZERO
        return
    held_dir = dir
    if dir != Vector2i.ZERO:
        step_cooldown = 0.0
        if hero != null and is_instance_valid(hero):
            facing = dir
            hero.set_facing(dir)

func _show_ending() -> void:
    state = State.ENDING
    held_dir = Vector2i.ZERO
    if touch_layer != null:
        touch_layer.visible = false

    ending = Control.new()
    ending.name = "Ending"
    ending.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    ending.mouse_filter = Control.MOUSE_FILTER_STOP
    ending.theme = game_theme
    hud_layer.add_child(ending)

    var dim := ColorRect.new()
    dim.color = Color(0.04, 0.05, 0.09, 0.72)
    dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    dim.mouse_filter = Control.MOUSE_FILTER_IGNORE
    ending.add_child(dim)

    var center := CenterContainer.new()
    center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    center.mouse_filter = Control.MOUSE_FILTER_IGNORE
    ending.add_child(center)

    var panel := PanelContainer.new()
    panel.custom_minimum_size = Vector2(620, 350)
    center.add_child(panel)

    var box := VBoxContainer.new()
    box.alignment = BoxContainer.ALIGNMENT_CENTER
    box.add_theme_constant_override("separation", 14)
    panel.add_child(box)

    var title := Label.new()
    title.text = "L'aube est apaisée"
    title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    title.add_theme_font_size_override("font_size", 34)
    title.add_theme_color_override("font_color", Color("#7a4a1f"))
    box.add_child(title)

    var body := Label.new()
    body.text = "Kael a repoussé %d créatures.\nLes herbes hautes murmurent à nouveau.\n\nNiveau atteint : %d" % [wins, level]
    body.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    body.add_theme_font_size_override("font_size", 20)
    box.add_child(body)

    var again := Button.new()
    again.text = "Rejouer"
    again.custom_minimum_size = Vector2(240, 58)
    again.focus_mode = Control.FOCUS_NONE
    again.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
    again.pressed.connect(_restart)
    box.add_child(again)


func _restart() -> void:
    if ending != null:
        ending.queue_free()
        ending = null
    level = 1
    xp = 0
    xp_needed = XP_BASE
    wins = 0
    hp = _max_hp()
    hero_cell = START_CELL
    hero.position = _cell_center(START_CELL)
    if camera != null:
        camera.reset_smoothing()
    facing = Vector2i.DOWN
    hero.set_facing(facing)
    step_cooldown = 0.2
    if touch_layer != null:
        touch_layer.visible = true
    state = State.EXPLORE
    _update_hud()
    _toast("Une nouvelle aube se lève.")


func _place(control: Control, al: float, at: float, ar: float, ab: float, ol: float, ot: float, orr: float, ob: float) -> void:
    control.anchor_left = al
    control.anchor_top = at
    control.anchor_right = ar
    control.anchor_bottom = ab
    control.offset_left = ol
    control.offset_top = ot
    control.offset_right = orr
    control.offset_bottom = ob


func _notification(what: int) -> void:
    if what == NOTIFICATION_APPLICATION_FOCUS_OUT or what == NOTIFICATION_WM_WINDOW_FOCUS_OUT:
        held_dir = Vector2i.ZERO

func _build_updater() -> void:
    update_service = UpdateService.new()
    add_child(update_service)
    update_panel = UpdatePanel.new()
    var update_layer := CanvasLayer.new()
    update_layer.name = "UpdateLayer"
    update_layer.layer = 10
    add_child(update_layer)
    update_layer.add_child(update_panel)

    update_service.check_finished.connect(_on_update_check_finished)
    update_service.download_progress.connect(update_panel.set_download_progress)
    update_service.download_finished.connect(_on_update_download_finished)

    update_panel.check_requested.connect(_on_update_check_requested)
    update_panel.download_requested.connect(_on_update_download_requested)
    update_panel.quit_requested.connect(_on_update_quit_requested)


func _confirm_boot() -> void:
    var boot := get_node_or_null("/root/UpdateBootstrap")
    if boot != null and boot.has_method("consume_failure_message"):
        var msg := str(boot.consume_failure_message())
        if not msg.is_empty():
            _toast(msg)
            if update_panel != null:
                update_panel.show_error(msg)
    if update_service != null and update_service.has_pending_restart():
        if update_panel != null:
            update_panel.show_pending(update_service.pending_info(), _installed_label())


func _startup_update_check() -> void:
    if _startup_check_done:
        return
    _startup_check_done = true
    if update_service == null:
        return
    if update_service.has_pending_restart():
        return
    update_service.check()


func _on_update_button_pressed() -> void:
    if update_panel == null or update_service == null:
        return
    if update_panel.is_open():
        update_panel.close_panel()
        return
    if update_service.has_pending_restart():
        update_panel.show_pending(update_service.pending_info(), _installed_label())
        return
    update_panel.show_checking(_installed_label())
    update_service.check()


func _on_update_check_requested() -> void:
    if update_service == null or update_panel == null:
        return
    update_panel.show_checking(_installed_label())
    update_service.check()


func _on_update_check_finished(result: Dictionary) -> void:
    if update_panel == null or update_service == null:
        return
    if not bool(result.get("ok", false)):
        if update_panel.is_open():
            update_panel.show_error(str(result.get("error", "Erreur inconnue.")))
        else:
            _toast(str(result.get("error", "Vérification impossible.")))
        return

    var remote: Dictionary = result.get("manifest", {})
    if not bool(result.get("available", false)):
        if update_panel.is_open():
            update_panel.show_latest(remote, _installed_label())
        return

    # Update available
    if update_service.has_pending_restart():
        if update_panel.is_open():
            update_panel.show_pending(update_service.pending_info(), _installed_label())
        else:
            _toast("Mise à jour prête · relance le jeu.")
        return

    if update_panel.is_open():
        update_panel.show_available(remote, _installed_label(), update_service.pck_compatible(remote))
    else:
        var build := int(remote.get("build", 0))
        update_button.text = "MAJ %d" % build
        _toast("Mise à jour build %d disponible." % build)


func _on_update_download_requested() -> void:
    if update_service == null or update_panel == null:
        return
    var remote: Dictionary = update_panel.manifest.duplicate(true)
    if remote.is_empty():
        return
    update_panel.show_downloading(remote)
    update_service.download(remote)


func _on_update_download_finished(ok: bool, message: String) -> void:
    if update_panel == null or update_service == null:
        return
    if ok:
        update_panel.show_downloaded(update_panel.manifest)
        _toast("Mise à jour prête · relance pour l'appliquer.")
    else:
        if update_panel.is_open() or update_panel.state == "downloading":
            update_panel.show_error(message)
        else:
            _toast(message)


func _on_update_quit_requested() -> void:
    if update_service != null and update_service.has_pending_restart():
        var boot := get_node_or_null("/root/UpdateBootstrap")
        if boot != null and boot.has_method("clear_attempts"):
            boot.clear_attempts()
        # Laisser UpdateBootstrap charger le PCK au prochain démarrage à froid.
        # Un reload en mémoire ne remplace pas les scripts GDScript déjà en cache.
        _quit_for_restart()
        return
    _quit_for_restart()


func _quit_for_restart() -> void:
    if OS.has_feature("android") or OS.has_feature("web"):
        # Tuer le processus pour garantir un redémarrage à froid
        # (le chargement du PCK pending se fait au prochain démarrage).
        OS.kill(OS.get_process_id())
        get_tree().quit()
        return
    OS.set_restart_on_exit(true, OS.get_cmdline_user_args())
    get_tree().quit()


func _installed_label() -> String:
    var build := 0
    if update_service != null:
        build = update_service.current_build()
    return "Build installé : %d" % build
