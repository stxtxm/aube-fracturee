extends Control

signal item_requested(item_id: String)
signal closed

const UI := preload("res://scripts/ui_theme.gd")
const ITEMS := [
    {"id": "bronze_blade", "name": "Lame de bronze", "slot": "weapon", "tier": 1, "price": 24, "atk": 3, "defense": 0, "max_hp": 0, "detail": "+3 attaque"},
    {"id": "warden_blade", "name": "Lame du veilleur", "slot": "weapon", "tier": 2, "price": 52, "atk": 5, "defense": 0, "max_hp": 0, "detail": "+5 attaque · remplace la lame"},
    {"id": "leather_coat", "name": "Veste renforcée", "slot": "armor", "tier": 1, "price": 20, "atk": 0, "defense": 2, "max_hp": 0, "detail": "+2 défense"},
    {"id": "warden_coat", "name": "Manteau du veilleur", "slot": "armor", "tier": 2, "price": 48, "atk": 0, "defense": 4, "max_hp": 0, "detail": "+4 défense · remplace la veste"},
    {"id": "heart_charm", "name": "Talisman de vitalité", "slot": "charm", "tier": 1, "price": 32, "atk": 0, "defense": 0, "max_hp": 10, "detail": "+10 PV maximum"},
]

var overlay: ColorRect
var gold_label: Label
var item_buttons: Dictionary = {}
var _gold := 0
var _equipped: Array[String] = []


func _ready() -> void:
    set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    mouse_filter = Control.MOUSE_FILTER_IGNORE
    theme = UI.build_battle_theme()
    _build_interface()


static func item_by_id(item_id: String) -> Dictionary:
    for item: Dictionary in ITEMS:
        if str(item["id"]) == item_id:
            return item
    return {}


func is_open() -> bool:
    return overlay != null and overlay.visible


func open_shop(gold: int, equipped: Array[String]) -> void:
    _refresh_shop(gold, equipped)
    overlay.show()


func refresh_shop(gold: int, equipped: Array[String]) -> void:
    _refresh_shop(gold, equipped)


func close_shop() -> void:
    if not is_open():
        return
    overlay.hide()
    closed.emit()


func _refresh_shop(gold: int, equipped: Array[String]) -> void:
    _gold = maxi(gold, 0)
    _equipped = equipped.duplicate()
    if gold_label == null:
        return
    gold_label.text = "Or : %d G" % _gold
    for item: Dictionary in ITEMS:
        var item_id := str(item["id"])
        var button: Button = item_buttons[item_id]
        var current_tier := 0
        var is_equipped := false
        for owned_id in _equipped:
            var owned := item_by_id(owned_id)
            if str(owned.get("slot", "")) != str(item["slot"]):
                continue
            current_tier = maxi(current_tier, int(owned.get("tier", 0)))
            is_equipped = is_equipped or owned_id == item_id
        if is_equipped:
            button.text = "ÉQUIPÉ"
            button.disabled = true
        elif current_tier >= int(item["tier"]):
            button.text = "DÉPASSÉ"
            button.disabled = true
        elif _gold < int(item["price"]):
            button.text = "%d G MANQUANTS" % (int(item["price"]) - _gold)
            button.disabled = true
        else:
            button.text = "ACHETER · %d G" % int(item["price"])
            button.disabled = false


func _build_interface() -> void:
    overlay = ColorRect.new()
    overlay.color = Color(0.012, 0.016, 0.03, 0.86)
    overlay.mouse_filter = Control.MOUSE_FILTER_STOP
    overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    overlay.hide()
    add_child(overlay)

    var center := CenterContainer.new()
    center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    center.mouse_filter = Control.MOUSE_FILTER_IGNORE
    overlay.add_child(center)

    var panel := PanelContainer.new()
    panel.add_theme_stylebox_override("panel", UI.ff_panel_style(UI.FF_BG_DARK, UI.FF_BORDER_GOLD, 12, 3))
    center.add_child(panel)

    var column := VBoxContainer.new()
    column.custom_minimum_size.x = minf(650.0, get_viewport_rect().size.x * 0.9)
    column.add_theme_constant_override("separation", 8)
    panel.add_child(column)

    var title := Label.new()
    title.text = "ÉTAL DE MIRA"
    title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    title.add_theme_font_size_override("font_size", 25)
    title.add_theme_color_override("font_color", UI.GOLD)
    column.add_child(title)

    gold_label = Label.new()
    gold_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    gold_label.add_theme_font_size_override("font_size", 18)
    column.add_child(gold_label)

    var note := Label.new()
    note.text = "Les achats ne sont gardés qu'après une sauvegarde à la stèle."
    note.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    note.add_theme_font_size_override("font_size", 13)
    note.add_theme_color_override("font_color", UI.FF_TEXT_DIM)
    note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    column.add_child(note)

    for item: Dictionary in ITEMS:
        var row := HBoxContainer.new()
        row.add_theme_constant_override("separation", 10)
        column.add_child(row)
        var details := VBoxContainer.new()
        details.size_flags_horizontal = Control.SIZE_EXPAND_FILL
        details.add_theme_constant_override("separation", 1)
        row.add_child(details)
        var item_name := Label.new()
        item_name.text = str(item["name"])
        item_name.add_theme_font_size_override("font_size", 16)
        details.add_child(item_name)
        var description := Label.new()
        description.text = str(item["detail"])
        description.add_theme_font_size_override("font_size", 12)
        description.add_theme_color_override("font_color", UI.FF_TEXT_DIM)
        details.add_child(description)
        var button := Button.new()
        button.custom_minimum_size = Vector2(158, 42)
        button.add_theme_font_size_override("font_size", 14)
        var item_id := str(item["id"])
        button.pressed.connect(func() -> void: item_requested.emit(item_id))
        row.add_child(button)
        item_buttons[item_id] = button

    var close_button := Button.new()
    close_button.text = "FERMER"
    close_button.custom_minimum_size = Vector2(0, 42)
    close_button.pressed.connect(close_shop)
    column.add_child(close_button)


func _input(event: InputEvent) -> void:
    if not is_open() or not event.is_action_pressed("ui_cancel"):
        return
    get_viewport().set_input_as_handled()
    close_shop()
