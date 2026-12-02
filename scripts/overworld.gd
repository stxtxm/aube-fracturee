extends Node2D

# Exploration de l'île et combats aléatoires.

const MapView = preload("res://scripts/map_view.gd")
const HeroSprite = preload("res://scripts/hero_sprite.gd")
const UiTheme = preload("res://scripts/ui_theme.gd")
const BattleScene = preload("res://scenes/Battle.tscn")
const UpdateService = preload("res://scripts/update_service.gd")
const UpdatePanel = preload("res://scripts/update_panel.gd")
const IslandIntro = preload("res://scripts/island_intro.gd")
const IslandMap = preload("res://scripts/island_map.gd")
const SaveStore = preload("res://scripts/save_store.gd")
const SaveStele = preload("res://scripts/save_stele.gd")
const ShopPanel = preload("res://scripts/shop_panel.gd")
const Shopkeeper = preload("res://scripts/shopkeeper.gd")
const HERO_TEX := preload("res://assets/hero_overworld.png")

const TILE := 32
const START_CELL := Vector2i(9, 9)
const STELE_CELL := Vector2i(10, 9)
const SHOP_CELL := Vector2i(8, 8)
# Zoom entier 3x : pixel-art parfaitement net sur mobile et desktop sans scintillement.
const CAMERA_ZOOM := 3.0
const ENCOUNTER_CHANCE := 0.12
const GOAL_WINS := 6
const XP_BASE := 24
const XP_LEVEL_GROWTH := 18
const HEALS_PER_REST := 2
const STEP_DURATION := 0.118
const STEP_SPEED := float(TILE) / STEP_DURATION
const INPUT_BUFFER_DURATION := 0.12
const FIRST_WIN_BONUS := 15
const FIRST_FOE_HP := 36
const GUIDE_UPDATE_STEPS := 5

enum State { EXPLORE, BATTLE, CINEMATIC }

var map_width := 0
var map_height := 0
var tiles: Array = []

var hero_cell := START_CELL
var facing := Vector2i.DOWN
var moving := false
var step_cooldown := 0.0
var _move_target_pos := Vector2.ZERO
var _buffered_dir := Vector2i.ZERO
var _buffer_timer := 0.0
var _key_stack: Array[Vector2i] = []
var _tap_path: Array[Vector2i] = []
var _tap_navigation_active := false
var _tap_target_cell := Vector2i.ZERO
var state := State.EXPLORE

var level := 1
var xp := 0
var xp_needed := XP_BASE
var wins := 0
var hp := 36
var heals := HEALS_PER_REST
var gold := 0
var equipment: Array[String] = []

var rng := RandomNumberGenerator.new()
var game_theme: Theme

var map_view
var hero
var save_stele
var shopkeeper
var camera: Camera2D
var atmosphere_layer: CanvasLayer
var hud_layer: CanvasLayer
var touch_layer: CanvasLayer
var touch_hint: Label
var _tap_target_marker: Polygon2D
var grass_guide: Node2D
var _guide_ring: Line2D
var _guide_diamond: Polygon2D
var _guide_has_target := false
var _guide_steps := 0
var _guide_time := 0.0
var _first_encounter_done := false
var battle_layer: CanvasLayer
var battle
var intro: IslandIntro

var hp_bar: ProgressBar
var xp_bar: ProgressBar
var name_label: Label
var hp_text: Label
var wins_label: Label
var save_button: Button
var shop_button: Button
var toast_panel: PanelContainer
var toast: Label
var toast_tween: Tween
var _hp_tween: Tween

var _dust_pool: Array[CPUParticles2D] = []
var _dust_index := 0

var update_service
var update_panel
var update_button: Button
var version_label: Label
var shop_panel
var _startup_check_done := false
var _intro_pending := false
var _saved_signal_sent := false
var save_path := SaveStore.SAVE_PATH


func _ready() -> void:
    rng.randomize()
    _parse_map()
    game_theme = UiTheme.build()
    _build_ocean_backdrop()

    map_view = MapView.new()
    map_view.name = "MapView"
    add_child(map_view)
    map_view.setup(tiles, map_width, map_height)
    var save_loaded := _restore_saved_game(save_path)

    _build_dust_pool()
    _build_save_stele()
    _build_shopkeeper()

    hero = HeroSprite.new()
    hero.name = "Hero"
    hero.position = _cell_center(hero_cell)
    add_child(hero)
    hero.set_facing(facing)
    hero.footstep.connect(_spawn_dust)
    _build_tap_target_marker()
    _build_grass_guide()
    if not save_loaded:
        hp = _max_hp()

    camera = Camera2D.new()
    camera.name = "Camera"
    camera.zoom = Vector2(CAMERA_ZOOM, CAMERA_ZOOM)
    camera.process_callback = Camera2D.CAMERA2D_PROCESS_IDLE
    camera.position_smoothing_enabled = true
    camera.position_smoothing_speed = 12.0
    camera.limit_left = 0
    camera.limit_top = 0
    camera.limit_right = map_width * TILE
    camera.limit_bottom = map_height * TILE
    camera.limit_smoothed = true
    hero.add_child(camera)
    camera.make_current()

    _build_atmosphere()
    _build_hud()
    _build_touch_controls()
    _build_updater()
    _build_shop_panel()
    intro = IslandIntro.new()
    intro.name = "IslandIntro"
    add_child(intro)
    intro.setup(camera)
    intro.scene_changed.connect(_set_cinematic)
    update_panel.panel_closed.connect(_begin_intro)
    _update_hud(false)
    if save_loaded:
        intro.restore_progress(wins, GOAL_WINS, _saved_signal_sent)
        _intro_pending = false
        _set_cinematic(false)
    else:
        _intro_pending = true
        _set_cinematic(true)
    _confirm_boot()
    if _intro_pending:
        _begin_intro.call_deferred()
    call_deferred("_startup_update_check")


func _begin_intro() -> void:
    if _intro_pending and not update_panel.blocks_gameplay():
        _intro_pending = false
        intro.start()


func _set_cinematic(active: bool) -> void:
    if active:
        state = State.CINEMATIC
        moving = false
        _buffered_dir = Vector2i.ZERO
        _buffer_timer = 0.0
        _key_stack.clear()
        _clear_tap_navigation()
        hero.set_walking(false)
        if grass_guide != null:
            grass_guide.hide()
        hud_layer.hide()
        if touch_layer != null:
            touch_layer.hide()
    else:
        state = State.EXPLORE
        step_cooldown = 0.12
        hud_layer.show()
        if touch_layer != null:
            touch_layer.show()
        _update_grass_guide_target()


func _build_ocean_backdrop() -> void:
    var margin := 320.0
    var backdrop := ColorRect.new()
    backdrop.z_index = -3
    backdrop.color = Color("#245878")
    backdrop.position = Vector2(-margin, -margin)
    backdrop.size = Vector2(map_width, map_height) * TILE + Vector2.ONE * margin * 2.0
    backdrop.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(backdrop)


func _parse_map() -> void:
    map_height = IslandMap.ROWS.size()
    tiles.clear()
    map_width = 0
    for y in map_height:
        var row_text: String = IslandMap.ROWS[y]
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


func _restore_saved_game(path: String) -> bool:
    var data := SaveStore.read_data(path)
    if data.is_empty():
        return false
    var saved_cell := Vector2i(int(data["hero_x"]), int(data["hero_y"]))
    var saved_level := int(data["level"])
    var saved_xp := int(data["xp"])
    var saved_xp_needed := _xp_required_for_level(saved_level)
    if not _is_walkable(saved_cell):
        push_warning("Position ou niveau de sauvegarde invalide; une nouvelle partie sera lancée.")
        return false
    if saved_xp >= saved_xp_needed:
        push_warning("Progression d'expérience invalide; une nouvelle partie sera lancée.")
        return false

    var saved_equipment: Array[String] = []
    var equipped_slots: Dictionary = {}
    for saved_item_id in data.get("equipment", []):
        var item_id := str(saved_item_id)
        var item := ShopPanel.item_by_id(item_id)
        var slot := str(item.get("slot", ""))
        if item.is_empty() or equipped_slots.has(slot):
            push_warning("Équipement de sauvegarde invalide; une nouvelle partie sera lancée.")
            return false
        equipped_slots[slot] = true
        saved_equipment.append(item_id)

    level = saved_level
    xp = saved_xp
    xp_needed = saved_xp_needed
    wins = int(data["wins"])
    heals = clampi(int(data.get("heals", HEALS_PER_REST)), 0, HEALS_PER_REST)
    gold = int(data.get("gold", 0))
    equipment = saved_equipment
    hp = mini(int(data["hp"]), _max_hp())
    hero_cell = saved_cell
    _saved_signal_sent = bool(data["signal_sent"])
    _first_encounter_done = wins > 0 or bool(data.get("first_encounter_done", false))
    return true


func _max_hp() -> int:
    return 30 + level * 6 + _equipment_bonus("max_hp")


func _xp_required_for_level(target_level: int) -> int:
    return XP_BASE + maxi(target_level - 1, 0) * XP_LEVEL_GROWTH


func _atk() -> int:
    return 9 + level * 2 + _equipment_bonus("atk")


func _defense() -> int:
    return 2 + level + _equipment_bonus("defense")


func _cell_center(cell: Vector2i) -> Vector2:
    return Vector2(cell.x + 0.5, cell.y + 0.5) * float(TILE)


func tile_at(cell: Vector2i) -> int:
    if map_view == null:
        return MapView.Tile.TREE
    return map_view.tile_at(cell)


func _is_tall_grass(cell: Vector2i) -> bool:
    return tile_at(cell) == MapView.Tile.TALL


func _is_walkable(cell: Vector2i) -> bool:
    if cell.x < 0 or cell.y < 0 or cell.x >= map_width or cell.y >= map_height:
        return false
    if cell == STELE_CELL or cell == SHOP_CELL:
        return false
    return not MapView.solid(tile_at(cell))


func _unhandled_input(event: InputEvent) -> void:
    if state != State.EXPLORE or (update_panel != null and update_panel.blocks_gameplay()) or (shop_panel != null and shop_panel.is_open()):
        return
    if event is InputEventScreenTouch:
        var touch := event as InputEventScreenTouch
        if touch.pressed:
            _request_tap_move(touch.position)
            get_viewport().set_input_as_handled()
        return
    if event is InputEventMouseButton:
        var mouse := event as InputEventMouseButton
        if mouse.button_index == MOUSE_BUTTON_LEFT and mouse.pressed:
            _request_tap_move(mouse.position)
            get_viewport().set_input_as_handled()
        elif mouse.button_index == MOUSE_BUTTON_RIGHT and mouse.pressed:
            _clear_tap_navigation()
            get_viewport().set_input_as_handled()
        return
    if event is InputEventKey and not event.echo:
        if event.pressed and event.keycode == KEY_E:
            if _near_shop():
                _open_shop()
            else:
                _save_at_stele()
            get_viewport().set_input_as_handled()
            return
        var dir := _dir_from_keycode(event.keycode)
        if dir != Vector2i.ZERO:
            if event.pressed:
                _clear_tap_navigation()
                _key_stack.erase(dir)
                _key_stack.append(dir)
                if moving:
                    _buffered_dir = dir
                    _buffer_timer = INPUT_BUFFER_DURATION
                elif dir != facing and step_cooldown > 0.0:
                    step_cooldown = 0.0
            else:
                _key_stack.erase(dir)


func _request_tap_move(screen_position: Vector2) -> bool:
    var local_position := get_global_transform_with_canvas().affine_inverse() * screen_position
    var cell := Vector2i(floori(local_position.x / float(TILE)), floori(local_position.y / float(TILE)))
    return _request_path_to_cell(cell)


func _request_path_to_cell(target: Vector2i) -> bool:
    if state != State.EXPLORE or not _is_walkable(target):
        _clear_tap_navigation()
        _toast("Kael ne peut pas atteindre cet endroit.")
        return false
    if target == hero_cell:
        _clear_tap_navigation()
        return true

    var path := _find_walk_path(hero_cell, target)
    if path.is_empty():
        _clear_tap_navigation()
        _toast("Aucun chemin accessible.")
        return false

    _tap_path = path
    _tap_navigation_active = true
    _tap_target_cell = target
    _update_tap_target_marker()
    return true


func _find_walk_path(start: Vector2i, target: Vector2i) -> Array[Vector2i]:
    var path: Array[Vector2i] = []
    if not _is_walkable(start) or not _is_walkable(target):
        return path

    var frontier: Array[Vector2i] = [start]
    var came_from: Dictionary = {start: start}
    var cursor := 0
    var directions := [Vector2i.UP, Vector2i.RIGHT, Vector2i.DOWN, Vector2i.LEFT]
    while cursor < frontier.size():
        var current := frontier[cursor]
        cursor += 1
        if current == target:
            break
        for direction: Vector2i in directions:
            var next := current + direction
            if not _is_walkable(next) or came_from.has(next):
                continue
            came_from[next] = current
            frontier.append(next)

    if not came_from.has(target):
        return path
    var step := target
    while step != start:
        path.push_front(step)
        var previous: Vector2i = came_from[step]
        step = previous
    return path


func _build_tap_target_marker() -> void:
    _tap_target_marker = Polygon2D.new()
    _tap_target_marker.name = "TapTarget"
    _tap_target_marker.polygon = PackedVector2Array([
        Vector2(0, -11), Vector2(11, 0), Vector2(0, 11), Vector2(-11, 0)
    ])
    _tap_target_marker.color = Color(1.0, 0.91, 0.53, 0.95)
    _tap_target_marker.z_index = 5
    _tap_target_marker.visible = false
    add_child(_tap_target_marker)


func _build_grass_guide() -> void:
    grass_guide = Node2D.new()
    grass_guide.name = "GrassGuide"
    grass_guide.z_index = 5
    grass_guide.visible = false
    add_child(grass_guide)

    _guide_ring = Line2D.new()
    _guide_ring.width = 2.0
    _guide_ring.default_color = Color("#b9f28c")
    _guide_ring.closed = true
    for i in 28:
        var angle := TAU * float(i) / 28.0
        _guide_ring.add_point(Vector2(cos(angle), sin(angle)) * 13.0 + Vector2(0, 2))
    grass_guide.add_child(_guide_ring)

    _guide_diamond = Polygon2D.new()
    _guide_diamond.polygon = PackedVector2Array([
        Vector2(0, -30), Vector2(7, -21), Vector2(0, -12), Vector2(-7, -21)
    ])
    _guide_diamond.color = Color(1.0, 0.91, 0.53, 0.95)
    grass_guide.add_child(_guide_diamond)

    var label := Label.new()
    label.text = "Herbes hautes"
    label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    label.add_theme_font_size_override("font_size", 10)
    label.add_theme_color_override("font_color", Color("#f6ffdd"))
    label.add_theme_color_override("font_outline_color", Color(0.06, 0.1, 0.06, 0.9))
    label.add_theme_constant_override("outline_size", 4)
    label.position = Vector2(-60, -56)
    label.size = Vector2(120, 16)
    label.pivot_offset = Vector2(60, 8)
    label.scale = Vector2(0.55, 0.55)
    grass_guide.add_child(label)


func _update_grass_guide_target() -> void:
    if grass_guide == null:
        return
    if wins > 0 or intro == null or intro.phase != IslandIntro.Phase.COMPLETE:
        _guide_has_target = false
        grass_guide.hide()
        return
    var nearest := _nearest_tall_grass()
    if nearest.is_empty():
        _guide_has_target = false
        grass_guide.hide()
        return
    _guide_has_target = true
    grass_guide.position = _cell_center(nearest["cell"])
    grass_guide.show()


func _nearest_tall_grass() -> Dictionary:
    if _is_tall_grass(hero_cell):
        return {"cell": hero_cell, "distance": 0}
    var frontier: Array[Vector2i] = [hero_cell]
    var visited: Dictionary = {hero_cell: true}
    var cursor := 0
    var distance := 0
    while cursor < frontier.size():
        var layer_end := frontier.size()
        while cursor < layer_end:
            var current := frontier[cursor]
            cursor += 1
            for direction: Vector2i in [Vector2i.UP, Vector2i.RIGHT, Vector2i.DOWN, Vector2i.LEFT]:
                var next := current + direction
                if not _is_walkable(next) or visited.has(next):
                    continue
                if _is_tall_grass(next):
                    return {"cell": next, "distance": distance + 1}
                visited[next] = true
                frontier.append(next)
        distance += 1
    return {}


func _build_save_stele() -> void:
    save_stele = SaveStele.new()
    save_stele.name = "SaveStele"
    save_stele.position = _cell_center(STELE_CELL)
    add_child(save_stele)


func _build_shopkeeper() -> void:
    shopkeeper = Shopkeeper.new()
    shopkeeper.name = "Shopkeeper"
    shopkeeper.position = _cell_center(SHOP_CELL)
    add_child(shopkeeper)


func _near_save_stele() -> bool:
    return absi(hero_cell.x - STELE_CELL.x) + absi(hero_cell.y - STELE_CELL.y) <= 1


func _near_shop() -> bool:
    return maxi(absi(hero_cell.x - SHOP_CELL.x), absi(hero_cell.y - SHOP_CELL.y)) <= 1


func _open_shop() -> void:
    if state != State.EXPLORE or not _near_shop() or shop_panel == null:
        return
    _clear_tap_navigation()
    shop_panel.open_shop(gold, equipment)


func _buy_shop_item(item_id: String) -> void:
    var item := ShopPanel.item_by_id(item_id)
    if item.is_empty() or not shop_panel.is_open() or not _near_shop():
        return
    var slot := str(item["slot"])
    var item_tier := int(item["tier"])
    var current_tier := 0
    for owned_id in equipment:
        var owned := ShopPanel.item_by_id(owned_id)
        if str(owned.get("slot", "")) == slot:
            current_tier = maxi(current_tier, int(owned.get("tier", 0)))
    var price := int(item["price"])
    if gold < price or current_tier >= item_tier:
        shop_panel.refresh_shop(gold, equipment)
        return
    gold -= price
    for index in range(equipment.size() - 1, -1, -1):
        var owned_item := ShopPanel.item_by_id(equipment[index])
        if str(owned_item.get("slot", "")) == slot:
            equipment.remove_at(index)
    equipment.append(item_id)
    shop_panel.refresh_shop(gold, equipment)
    _update_hud()
    _toast("%s équipé." % str(item["name"]))


func _equipment_bonus(stat: String) -> int:
    var bonus := 0
    for item_id in equipment:
        bonus += int(ShopPanel.item_by_id(item_id).get(stat, 0))
    return bonus


func _save_at_stele(path: String = "") -> bool:
    if state != State.EXPLORE or moving or not _near_save_stele():
        return false
    var target_path := save_path if path.is_empty() else path
    var previous_hp := hp
    var previous_heals := heals
    hp = _max_hp()
    heals = HEALS_PER_REST
    var data := {
        "format_version": SaveStore.FORMAT_VERSION,
        "level": level,
        "xp": xp,
        "wins": wins,
        "hp": hp,
        "heals": heals,
        "hero_x": hero_cell.x,
        "hero_y": hero_cell.y,
        "signal_sent": intro.signal_sent if intro != null else false,
        "gold": gold,
        "equipment": equipment.duplicate(),
        "first_encounter_done": _first_encounter_done,
    }
    if not SaveStore.write_data(target_path, data):
        hp = previous_hp
        heals = previous_heals
        _toast("Impossible d'écrire la sauvegarde.")
        return false
    if hero != null:
        hero.play_rest()
    _update_hud(false)
    _toast("Sauvegarde · PV et soins restaurés.")
    return true


func _update_tap_target_marker() -> void:
    if _tap_target_marker == null:
        return
    if not _tap_navigation_active:
        _tap_target_marker.hide()
        return
    _tap_target_marker.position = _cell_center(_tap_target_cell)
    _tap_target_marker.show()


func _clear_tap_navigation() -> void:
    _tap_navigation_active = false
    _tap_path.clear()
    _update_tap_target_marker()


func _dir_from_keycode(keycode: int) -> Vector2i:
    match keycode:
        KEY_UP, KEY_W, KEY_Z:
            return Vector2i.UP
        KEY_DOWN, KEY_S:
            return Vector2i.DOWN
        KEY_LEFT, KEY_A, KEY_Q:
            return Vector2i.LEFT
        KEY_RIGHT, KEY_D:
            return Vector2i.RIGHT
        _:
            return Vector2i.ZERO


func _process(delta: float) -> void:
    _enforce_camera_zoom()
    _guide_time += delta
    var shop_open: bool = shop_panel != null and shop_panel.is_open()
    var gameplay_blocked: bool = (update_panel != null and update_panel.blocks_gameplay()) or shop_open
    _refresh_grass_guide_visual(gameplay_blocked)
    if save_button != null:
        save_button.visible = not gameplay_blocked and state == State.EXPLORE and _near_save_stele()
    if shop_button != null:
        shop_button.visible = not gameplay_blocked and state == State.EXPLORE and _near_shop()
    if touch_layer != null:
        touch_layer.visible = not gameplay_blocked and state == State.EXPLORE
    if gameplay_blocked:
        _buffered_dir = Vector2i.ZERO
        _buffer_timer = 0.0
        _clear_tap_navigation()
        if not moving and hero != null:
            hero.set_walking(false)
        return
    if state != State.EXPLORE:
        return
    if map_view != null and hero != null and is_instance_valid(hero):
        map_view.set_motes_center(hero.position)
    if camera != null and is_instance_valid(camera):
        var look_target := Vector2(facing) * 7.0
        camera.offset = camera.offset.lerp(look_target, clampf(delta * 5.0, 0.0, 1.0))
    if _buffer_timer > 0.0:
        _buffer_timer = maxf(0.0, _buffer_timer - delta)
        if _buffer_timer == 0.0:
            _buffered_dir = Vector2i.ZERO
    step_cooldown = maxf(0.0, step_cooldown - delta)
    if moving:
        _advance_move(delta)
        return
    if step_cooldown > 0.0:
        if hero != null:
            hero.set_walking(false)
        return
    var dir := _desired_dir()
    if dir != Vector2i.ZERO:
        _try_step(dir)
    else:
        if hero != null:
            hero.set_walking(false)


func _refresh_grass_guide_visual(gameplay_blocked: bool) -> void:
    if grass_guide == null:
        return
    var active := (
        _guide_has_target
        and wins == 0
        and state == State.EXPLORE
        and not gameplay_blocked
        and intro != null
        and intro.phase == IslandIntro.Phase.COMPLETE
    )
    if grass_guide.visible != active:
        grass_guide.visible = active
    if not active:
        return
    var pulse := 1.0 + 0.07 * sin(_guide_time * 4.0)
    grass_guide.scale = Vector2.ONE * pulse
    if _guide_ring != null:
        _guide_ring.modulate.a = 0.65 + 0.35 * sin(_guide_time * 3.2)


func _desired_dir() -> Vector2i:
    var k := _keyboard_dir()
    if k != Vector2i.ZERO:
        return k
    if _buffer_timer > 0.0 and _buffered_dir != Vector2i.ZERO:
        var b := _buffered_dir
        _buffered_dir = Vector2i.ZERO
        _buffer_timer = 0.0
        return b
    if _tap_path.is_empty():
        return Vector2i.ZERO
    var delta := _tap_path[0] - hero_cell
    if absi(delta.x) + absi(delta.y) == 1:
        return delta
    _clear_tap_navigation()
    return Vector2i.ZERO


func _advance_move(delta: float) -> void:
    if hero == null or not is_instance_valid(hero):
        moving = false
        return
    var speed := STEP_SPEED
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
        var step_dist := speed * remaining
        if dist <= step_dist:
            var used := dist / speed
            hero.position = _move_target_pos
            remaining -= used
            _on_step_finished()
            if not moving or remaining <= 0.0:
                return
            continue
        hero.position += (to_target / dist) * step_dist
        return


func _enforce_camera_zoom() -> void:
    if camera == null or not is_instance_valid(camera):
        return
    var target_zoom := Vector2(CAMERA_ZOOM, CAMERA_ZOOM)
    if camera.zoom != target_zoom:
        camera.zoom = target_zoom


func _keyboard_dir() -> Vector2i:
    for i in range(_key_stack.size() - 1, -1, -1):
        var d := _key_stack[i]
        if _is_dir_key_pressed(d):
            return d
        _key_stack.remove_at(i)
    if Input.is_key_pressed(KEY_UP) or Input.is_key_pressed(KEY_W) or Input.is_key_pressed(KEY_Z):
        return Vector2i.UP
    if Input.is_key_pressed(KEY_DOWN) or Input.is_key_pressed(KEY_S):
        return Vector2i.DOWN
    if Input.is_key_pressed(KEY_LEFT) or Input.is_key_pressed(KEY_A) or Input.is_key_pressed(KEY_Q):
        return Vector2i.LEFT
    if Input.is_key_pressed(KEY_RIGHT) or Input.is_key_pressed(KEY_D):
        return Vector2i.RIGHT
    return Vector2i.ZERO


func _is_dir_key_pressed(dir: Vector2i) -> bool:
    match dir:
        Vector2i.UP:
            return Input.is_key_pressed(KEY_UP) or Input.is_key_pressed(KEY_W) or Input.is_key_pressed(KEY_Z)
        Vector2i.DOWN:
            return Input.is_key_pressed(KEY_DOWN) or Input.is_key_pressed(KEY_S)
        Vector2i.LEFT:
            return Input.is_key_pressed(KEY_LEFT) or Input.is_key_pressed(KEY_A) or Input.is_key_pressed(KEY_Q)
        Vector2i.RIGHT:
            return Input.is_key_pressed(KEY_RIGHT) or Input.is_key_pressed(KEY_D)
        _:
            return false


func _try_step(dir: Vector2i) -> void:
    if state != State.EXPLORE or dir == Vector2i.ZERO:
        return
    var target := hero_cell + dir
    facing = dir
    hero.set_facing(dir)
    if not _is_walkable(target):
        if _tap_navigation_active:
            _clear_tap_navigation()
        hero.bump(dir)
        step_cooldown = 0.11
        return
    hero_cell = target
    moving = true
    step_cooldown = 0.0
    _move_target_pos = _cell_center(target)
    hero.set_in_tall_grass(_is_tall_grass(target))
    hero.set_walking(true, dir)
    if _tap_navigation_active and not _tap_path.is_empty() and _tap_path[0] == target:
        _tap_path.pop_front()
        _update_tap_target_marker()


func _on_step_finished() -> void:
    moving = false
    if hero != null:
        hero.position = _move_target_pos
    if state != State.EXPLORE:
        if hero != null:
            hero.set_walking(false)
        return
    var can_encounter := intro.phase == IslandIntro.Phase.COMPLETE
    if _is_tall_grass(hero_cell):
        if map_view != null:
            map_view.trigger_grass_rustle(hero_cell)
        if can_encounter:
            # La toute première entrée dans les herbes déclenche un combat tutoriel,
            # quel que soit le tirage aléatoire.
            if not _first_encounter_done:
                _first_encounter_done = true
                _start_battle(true)
                return
            if rng.randf() < ENCOUNTER_CHANCE:
                _start_battle()
                return
    _guide_steps += 1
    if _guide_steps % GUIDE_UPDATE_STEPS == 0:
        _update_grass_guide_target()
    var dir := _desired_dir()
    if dir != Vector2i.ZERO:
        _try_step(dir)
        if moving:
            return
    elif _tap_navigation_active:
        _clear_tap_navigation()
    if hero != null:
        hero.set_walking(false)


func _build_dust_pool() -> void:
    for i in 6:
        var dust := CPUParticles2D.new()
        dust.emitting = false
        dust.one_shot = true
        dust.explosiveness = 0.92
        dust.amount = 4
        dust.lifetime = 0.30
        dust.direction = Vector2(0, -1)
        dust.spread = 65.0
        dust.gravity = Vector2(0, 26)
        dust.initial_velocity_min = 7.0
        dust.initial_velocity_max = 16.0
        dust.scale_amount_min = 1.4
        dust.scale_amount_max = 2.6
        dust.color = Color(0.86, 0.80, 0.65, 0.50)
        dust.z_index = 1
        add_child(dust)
        _dust_pool.append(dust)


func _spawn_dust(pos: Vector2) -> void:
    if state != State.EXPLORE or _dust_pool.is_empty():
        return
    var dust := _dust_pool[_dust_index]
    _dust_index = (_dust_index + 1) % _dust_pool.size()
    dust.position = pos
    if _is_tall_grass(hero_cell):
        dust.color = Color(0.54, 0.84, 0.42, 0.62)
    else:
        dust.color = Color(0.86, 0.80, 0.65, 0.48)
    dust.restart()
    dust.emitting = true


func _tier_for_wins() -> int:
    if wins >= 5:
        return 3
    if wins >= 2:
        return 2
    return 1


func _foe_for_tier(tier: int) -> Dictionary:
    var pick := rng.randi() % 2
    match tier:
        2:
            if pick == 0:
                return {"name": "Loup cendré", "kind": "loup"}
            return {"name": "Corbeau crépusculaire", "kind": "corbeau"}
        3:
            if pick == 0:
                return {"name": "Spectre d'aube", "kind": "spectre"}
            return {"name": "Golem sylvestre", "kind": "golem"}
        _:
            if pick == 0:
                return {"name": "Gobelin mousse", "kind": "gobelin"}
            return {"name": "Slime d'ambre", "kind": "slime"}


func _biome_at(cell: Vector2i) -> String:
    for dy in range(-3, 4):
        for dx in range(-4, 5):
            var t := tile_at(cell + Vector2i(dx, dy))
            if t == MapView.Tile.WATER or t == MapView.Tile.SAND:
                return "shore"
    if cell.y >= 25 or cell.x >= 30:
        return "forest"
    return "meadow"


func _start_battle(tutorial: bool = false) -> void:
    if state != State.EXPLORE:
        return
    state = State.BATTLE
    _buffered_dir = Vector2i.ZERO
    _buffer_timer = 0.0
    _clear_tap_navigation()
    moving = false
    hero.set_walking(false)
    if grass_guide != null:
        grass_guide.hide()
    var tier := 1 if tutorial else _tier_for_wins()
    var foe := {"name": "Gobelin mousse", "kind": "gobelin"} if tutorial else _foe_for_tier(tier)
    var biome := _biome_at(hero_cell)
    # En headless (tests CI), on saute la transition visuelle.
    if DisplayServer.get_name() == "headless":
        _spawn_battle_layer(tier, foe, biome, tutorial)
        return
    var flash_layer := CanvasLayer.new()
    flash_layer.layer = 5
    add_child(flash_layer)
    var flash := ColorRect.new()
    flash.color = Color(1.0, 0.96, 0.85, 0.0)
    flash.set_anchors_preset(Control.PRESET_FULL_RECT)
    flash.mouse_filter = Control.MOUSE_FILTER_IGNORE
    flash_layer.add_child(flash)
    var ft := create_tween()
    ft.tween_property(flash, "color:a", 0.65, 0.11)
    ft.tween_property(flash, "color:a", 0.0, 0.17)
    ft.finished.connect(func():
        if not is_instance_valid(flash_layer) or not is_inside_tree():
            if is_instance_valid(flash_layer):
                flash_layer.queue_free()
            return
        flash_layer.queue_free()
        if state != State.BATTLE:
            return
        _spawn_battle_layer(tier, foe, biome, tutorial)
    )


func _spawn_battle_layer(tier: int, foe: Dictionary, biome: String = "meadow", tutorial: bool = false) -> void:
    if state != State.BATTLE:
        return
    battle_layer = CanvasLayer.new()
    battle_layer.name = "BattleLayer"
    battle_layer.layer = 6
    add_child(battle_layer)
    battle = BattleScene.instantiate()
    battle_layer.add_child(battle)
    battle.finished.connect(_on_battle_finished)
    var battle_data := {
        "hero_name": "Kael",
        "level": level,
        "hp": hp,
        "max_hp": _max_hp(),
        "atk": _atk(),
        "defense": _defense(),
        "tier": tier,
        "foe_name": foe["name"],
        "foe_kind": foe["kind"],
        "biome": biome,
        "heals": heals,
        "seed": rng.randi(),
    }
    if tutorial:
        battle_data["foe_max_hp"] = FIRST_FOE_HP
        battle_data["tutorial"] = true
    battle.setup(battle_data)


func _on_battle_finished(result: Dictionary) -> void:
    if battle_layer != null:
        battle_layer.queue_free()
        battle_layer = null
        battle = null
    if state != State.BATTLE:
        return
    state = State.EXPLORE
    step_cooldown = 0.18
    hp = clampi(int(result.get("hp", hp)), 0, _max_hp())
    heals = clampi(int(result.get("heals", heals)), 0, HEALS_PER_REST)
    if bool(result.get("won", false)):
        var was_first_win := wins == 0
        var earned_gold := 8 + _tier_for_wins() * 4
        if was_first_win:
            earned_gold += FIRST_WIN_BONUS
        var earned_xp := int(result.get("xp", 0))
        wins += 1
        gold += earned_gold
        xp += earned_xp
        hp = mini(_max_hp(), hp + 6)
        var old_max_hp := _max_hp()
        var old_atk := _atk()
        var leveled := false
        while xp >= xp_needed:
            xp -= xp_needed
            level += 1
            xp_needed = _xp_required_for_level(level)
            leveled = true
        if leveled:
            _toast("Niveau %d ! +%d PV max · +%d ATQ · +%d G" % [
                level, _max_hp() - old_max_hp, _atk() - old_atk, earned_gold
            ])
        elif was_first_win:
            _toast("Première victoire ! +%d G (prime) · +%d XP · Mira est au rivage." % [earned_gold, earned_xp])
        else:
            _toast("Victoire ! +%d G · +%d XP" % [earned_gold, earned_xp])
        intro.update_progress(wins, GOAL_WINS)
        _update_hud()
        if wins >= GOAL_WINS:
            intro.show_signal_scene()
    elif bool(result.get("lost", false)):
        if _restore_saved_game(save_path):
            intro.restore_progress(wins, GOAL_WINS, _saved_signal_sent)
            _set_cinematic(false)
            _toast("Défaite : partie restaurée. L'or et l'équipement non sauvegardés sont perdus.")
        else:
            _reset_new_game()
            intro.restore_progress(0, GOAL_WINS, false)
            _set_cinematic(false)
            _toast("Défaite : aucune sauvegarde. Kael reprend son souffle au rivage.")
        hero.position = _cell_center(hero_cell)
        hero.set_in_tall_grass(_is_tall_grass(hero_cell))
        if camera != null:
            camera.reset_smoothing()
        _update_hud(false)
    else:
        _toast("Kael s'échappe.")
        _update_hud()
    _update_grass_guide_target()


func _reset_new_game() -> void:
    level = 1
    xp = 0
    xp_needed = XP_BASE
    wins = 0
    heals = HEALS_PER_REST
    gold = 0
    equipment.clear()
    hero_cell = START_CELL
    hp = _max_hp()
    _saved_signal_sent = false
    _first_encounter_done = false
    _guide_steps = 0


func _build_atmosphere() -> void:
    atmosphere_layer = CanvasLayer.new()
    atmosphere_layer.name = "Atmosphere"
    atmosphere_layer.layer = 0
    add_child(atmosphere_layer)

    var grad := Gradient.new()
    grad.colors = PackedColorArray([Color(1.0, 0.89, 0.62, 0.14), Color(0.14, 0.20, 0.36, 0.09)])
    var tex := GradientTexture2D.new()
    tex.gradient = grad
    tex.fill_from = Vector2(0.0, 0.0)
    tex.fill_to = Vector2(0.85, 0.95)
    tex.width = 64
    tex.height = 64

    var wash := TextureRect.new()
    wash.texture = tex
    wash.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
    wash.stretch_mode = TextureRect.STRETCH_SCALE
    wash.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    wash.mouse_filter = Control.MOUSE_FILTER_IGNORE
    atmosphere_layer.add_child(wash)

    # Rayons d'aube légers en diagonale (1 quad GPU)
    var rays := ColorRect.new()
    rays.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    rays.mouse_filter = Control.MOUSE_FILTER_IGNORE
    var ray_shader := Shader.new()
    ray_shader.code = """
shader_type canvas_item;
void fragment() {
	float diag = UV.x * 0.72 + UV.y * 0.42;
	float beam = 0.5 + 0.5 * sin(diag * 18.0 - TIME * 0.35);
	float fade = clamp(1.0 - (UV.x * 0.65 + UV.y * 0.85), 0.0, 1.0);
	float a = pow(beam, 3.0) * fade * 0.055;
	COLOR = vec4(1.0, 0.92, 0.68, a);
}
"""
    var ray_mat := ShaderMaterial.new()
    ray_mat.shader = ray_shader
    rays.material = ray_mat
    atmosphere_layer.add_child(rays)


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

    # Fiche héros haut-gauche avec portrait pixel-art
    var panel := PanelContainer.new()
    panel.add_theme_stylebox_override("panel", UiTheme.panel_style(UiTheme.CREAM, UiTheme.BORDER, 14, 3))
    _place(panel, 0, 0, 0, 0, 20, 20, 412, 138)
    root.add_child(panel)

    var hbox := HBoxContainer.new()
    hbox.add_theme_constant_override("separation", 12)
    panel.add_child(hbox)

    var portrait_frame := PanelContainer.new()
    portrait_frame.custom_minimum_size = Vector2(72, 72)
    portrait_frame.size_flags_vertical = Control.SIZE_SHRINK_CENTER
    portrait_frame.add_theme_stylebox_override("panel", UiTheme.panel_style(Color("#2a3759"), UiTheme.GOLD, 10, 2))
    hbox.add_child(portrait_frame)

    var atlas := AtlasTexture.new()
    atlas.atlas = HERO_TEX
    atlas.region = Rect2(0, 0, 32, 30)
    var portrait := TextureRect.new()
    portrait.texture = atlas
    portrait.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
    portrait.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
    portrait.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
    portrait_frame.add_child(portrait)

    var box := VBoxContainer.new()
    box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    box.add_theme_constant_override("separation", 4)
    hbox.add_child(box)

    var row := HBoxContainer.new()
    box.add_child(row)
    name_label = Label.new()
    name_label.text = "Kael  ·  Nv. 1"
    name_label.add_theme_font_size_override("font_size", 20)
    name_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    row.add_child(name_label)
    hp_text = Label.new()
    hp_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
    hp_text.add_theme_font_size_override("font_size", 15)
    hp_text.add_theme_color_override("font_color", UiTheme.INK_SOFT)
    row.add_child(hp_text)

    hp_bar = UiTheme.hp_bar(UiTheme.GREEN, 16)
    box.add_child(hp_bar)

    xp_bar = UiTheme.hp_bar(UiTheme.BLUE, 7)
    box.add_child(xp_bar)

    wins_label = Label.new()
    wins_label.add_theme_font_size_override("font_size", 14)
    wins_label.add_theme_color_override("font_color", UiTheme.INK_SOFT)
    box.add_child(wins_label)

    # Barre haut-droite : aide contrôles + bouton MAJ alignés proprement
    var top_right := HBoxContainer.new()
    top_right.alignment = BoxContainer.ALIGNMENT_END
    top_right.add_theme_constant_override("separation", 10)
    _place(top_right, 1, 0, 1, 0, -400, 20, -20, 80)
    root.add_child(top_right)

    var hint := PanelContainer.new()
    hint.add_theme_stylebox_override("panel", UiTheme.panel_style(Color(0.99, 0.96, 0.89, 0.92), UiTheme.BORDER, 12, 2))
    top_right.add_child(hint)
    var hint_label := Label.new()
    if _touch_device():
        hint_label.text = "Touchez pour déplacer"
    else:
        hint_label.text = "Clic pour déplacer · Flèches / ZQSD / WASD"
    hint_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
    hint_label.add_theme_font_size_override("font_size", 14)
    hint_label.add_theme_color_override("font_color", UiTheme.INK_SOFT)
    hint.add_child(hint_label)

    update_button = Button.new()
    update_button.text = "MAJ"
    update_button.custom_minimum_size = Vector2(92, 52)
    update_button.focus_mode = Control.FOCUS_ALL
    update_button.pressed.connect(_on_update_button_pressed)
    top_right.add_child(update_button)

    version_label = Label.new()
    version_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
    version_label.add_theme_font_size_override("font_size", 12)
    version_label.add_theme_color_override("font_color", Color(1.0, 0.96, 0.86, 0.75))
    version_label.add_theme_color_override("font_outline_color", Color(0.08, 0.08, 0.14, 0.85))
    version_label.add_theme_constant_override("outline_size", 3)
    _place(version_label, 1, 0, 1, 0, -240, 82, -22, 102)
    root.add_child(version_label)

    save_button = Button.new()
    save_button.text = "SAUVEGARDER"
    save_button.custom_minimum_size = Vector2(190, 48)
    save_button.focus_mode = Control.FOCUS_ALL
    save_button.visible = false
    save_button.pressed.connect(func() -> void: _save_at_stele())
    _place(save_button, 1, 0, 1, 0, -210, 112, -20, 160)
    root.add_child(save_button)

    shop_button = Button.new()
    shop_button.text = "SHOP"
    shop_button.custom_minimum_size = Vector2(190, 48)
    shop_button.focus_mode = Control.FOCUS_ALL
    shop_button.visible = false
    shop_button.pressed.connect(_open_shop)
    _place(shop_button, 1, 0, 1, 0, -210, 166, -20, 214)
    root.add_child(shop_button)

    # Bannière toast centrée
    toast_panel = PanelContainer.new()
    toast_panel.add_theme_stylebox_override("panel", UiTheme.ff_panel_style(Color(0.08, 0.11, 0.22, 0.88), UiTheme.FF_BORDER_GOLD, 14, 2))
    _place(toast_panel, 0.5, 0, 0.5, 0, -320, 148, 320, 198)
    toast_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
    toast_panel.modulate.a = 0.0
    root.add_child(toast_panel)

    toast = Label.new()
    toast.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    toast.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
    toast.add_theme_font_size_override("font_size", 19)
    toast.add_theme_color_override("font_color", Color("#fff8e7"))
    toast_panel.add_child(toast)


func _update_hud(animate: bool = true) -> void:
    if hp_bar == null:
        return
    var max_hp := _max_hp()
    hp = clampi(hp, 0, max_hp)
    hp_bar.max_value = max_hp
    if animate and is_inside_tree():
        if _hp_tween != null and _hp_tween.is_valid():
            _hp_tween.kill()
        _hp_tween = create_tween()
        _hp_tween.tween_property(hp_bar, "value", float(hp), 0.28).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
    else:
        hp_bar.value = hp
    UiTheme.tint_hp(hp_bar, float(hp) / float(max_hp))
    if xp_bar != null:
        xp_bar.max_value = xp_needed
        xp_bar.value = xp
    name_label.text = "Kael  ·  Nv. %d" % level
    hp_text.text = "%d / %d PV" % [hp, max_hp]
    wins_label.text = "%d G · %d/%d victoires · XP %d/%d" % [gold, wins, GOAL_WINS, xp, xp_needed]


func _toast(text: String) -> void:
    if toast == null or toast_panel == null:
        return
    toast.text = text
    toast_panel.modulate.a = 1.0
    if toast_tween != null and toast_tween.is_valid():
        toast_tween.kill()
    toast_tween = create_tween()
    toast_tween.tween_interval(1.9)
    toast_tween.tween_property(toast_panel, "modulate:a", 0.0, 0.55)


func _touch_device() -> bool:
    return DisplayServer.is_touchscreen_available() or OS.has_feature("mobile") or OS.has_feature("android")


func _build_touch_controls(force: bool = false) -> void:
    if touch_layer != null:
        touch_layer.queue_free()
        touch_layer = null
        touch_hint = null
    if not force and not _touch_device():
        return
    touch_layer = CanvasLayer.new()
    touch_layer.name = "TouchControls"
    touch_layer.layer = 3
    add_child(touch_layer)

    var overlay := Control.new()
    overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    overlay.mouse_filter = Control.MOUSE_FILTER_IGNORE
    touch_layer.add_child(overlay)

    var hint_panel := PanelContainer.new()
    hint_panel.add_theme_stylebox_override("panel", UiTheme.panel_style(Color(0.08, 0.11, 0.22, 0.78), UiTheme.FF_BORDER_GOLD, 12, 2))
    _place(hint_panel, 0.5, 1.0, 0.5, 1.0, -180, -68, 180, -18)
    hint_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
    overlay.add_child(hint_panel)
    touch_hint = Label.new()
    touch_hint.text = "Touchez un endroit accessible pour déplacer Kael"
    touch_hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    touch_hint.add_theme_font_size_override("font_size", 15)
    touch_hint.add_theme_color_override("font_color", UiTheme.CREAM)
    touch_hint.mouse_filter = Control.MOUSE_FILTER_IGNORE
    hint_panel.add_child(touch_hint)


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
        _buffered_dir = Vector2i.ZERO
        _buffer_timer = 0.0
        _key_stack.clear()
        _clear_tap_navigation()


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
    update_panel.apk_download_requested.connect(_on_update_apk_download_requested)
    update_panel.apk_install_requested.connect(_on_update_apk_install_requested)
    update_panel.quit_requested.connect(_on_update_quit_requested)
    _refresh_version_badge()


func _build_shop_panel() -> void:
    shop_panel = ShopPanel.new()
    shop_panel.name = "ShopPanel"
    var shop_layer := CanvasLayer.new()
    shop_layer.name = "ShopLayer"
    shop_layer.layer = 11
    add_child(shop_layer)
    shop_layer.add_child(shop_panel)
    shop_panel.item_requested.connect(_buy_shop_item)


func _refresh_version_badge() -> void:
    if version_label == null or update_service == null:
        return
    var ver: String = str(update_service.current_version())
    var build: int = int(update_service.current_build())
    if not ver.is_empty() and build > 0:
        version_label.text = "v%s · b%d" % [ver, build]
    elif not ver.is_empty():
        version_label.text = "v%s" % ver
    elif build > 0:
        version_label.text = "build %d" % build
    else:
        version_label.text = ""


func _confirm_boot() -> void:
    var boot := get_node_or_null("/root/UpdateBootstrap")
    if boot != null:
        if boot.has_method("confirm_boot_success"):
            boot.confirm_boot_success()
        if boot.has_method("consume_failure_message"):
            var msg := str(boot.consume_failure_message())
            if not msg.is_empty():
                _toast(msg)
                if update_panel != null:
                    update_panel.show_error(msg)
    if update_service != null and update_service.has_downloaded_apk():
        if update_panel != null:
            update_panel.show_apk_install_status(
                "Un APK téléchargé est prêt. Appuie sur Installer pour continuer.",
                update_service.downloaded_apk_info()
            )
    elif update_service != null and update_service.has_pending_restart():
        if update_panel != null:
            update_panel.show_pending(update_service.pending_info(), _installed_label())


func _startup_update_check() -> void:
    if _startup_check_done:
        return
    _startup_check_done = true
    if update_service == null:
        return
    if update_service.has_pending_restart() or update_service.has_downloaded_apk():
        return
    update_service.check(true)


func _on_update_button_pressed() -> void:
    if update_panel == null or update_service == null:
        return
    if update_panel.is_open():
        update_panel.close_panel()
        return
    if update_service.has_pending_restart():
        update_panel.show_pending(update_service.pending_info(), _installed_label())
        return
    if update_service.has_downloaded_apk():
        update_panel.show_apk_install_status(
            "Un APK téléchargé est prêt. Appuie sur Installer pour continuer.",
            update_service.downloaded_apk_info()
        )
        return
    update_panel.show_checking(_installed_label())
    update_service.check(false)


func _on_update_check_requested() -> void:
    if update_service == null or update_panel == null:
        return
    update_panel.show_checking(_installed_label())
    update_service.check(false)


func _on_update_check_finished(result: Dictionary) -> void:
    if update_panel == null or update_service == null:
        return
    if not bool(result.get("ok", false)):
        if update_panel.is_open():
            update_panel.show_error(str(result.get("error", "Erreur inconnue.")))
        elif not bool(result.get("silent", false)):
            _toast(str(result.get("error", "Vérification impossible.")))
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
            _toast("Mise à jour prête · relance le jeu.")
        return
    if update_service.has_downloaded_apk():
        if update_panel.is_open():
            update_panel.show_apk_install_status(
                "Un APK téléchargé est prêt. Appuie sur Installer pour continuer.",
                update_service.downloaded_apk_info()
            )
        else:
            _toast("Un APK téléchargé est prêt à être installé.")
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


func _on_update_apk_download_requested() -> void:
    if update_service == null or update_panel == null:
        return
    var remote: Dictionary = update_panel.manifest.duplicate(true)
    update_panel.show_apk_downloading(remote)
    update_service.download_apk(remote)


func _on_update_apk_install_requested() -> void:
    if update_service == null or update_panel == null:
        return
    var result: String = update_service.install_downloaded_apk()
    var status := ""
    match result:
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
    update_panel.show_apk_install_status(status)


func _on_update_download_finished(ok: bool, message: String) -> void:
    if update_panel == null or update_service == null:
        return
    if ok:
        if update_panel.state == "apk_downloading":
            update_panel.show_apk_install_status("APK vérifié. Appuie sur Installer pour continuer.")
        else:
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
        _quit_for_restart()
        return
    _quit_for_restart()


func _quit_for_restart() -> void:
    if OS.has_feature("android") or OS.has_feature("web"):
        await get_tree().process_frame
        OS.kill(OS.get_process_id())
        return
    OS.set_restart_on_exit(true, OS.get_cmdline_user_args())
    get_tree().quit()


func _installed_label() -> String:
    var build := 0
    var ver := ""
    if update_service != null:
        build = update_service.current_build()
        ver = update_service.current_version()
    var boot := get_node_or_null("/root/UpdateBootstrap")
    var patch_note := ""
    if boot != null and bool(boot.get("active_pack_applied")):
        patch_note = " · patch actif"
    if not ver.is_empty():
        return "Version %s (build %d%s)" % [ver, build, patch_note]
    return "Build installé : %d%s" % [build, patch_note]
