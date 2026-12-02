extends RefCounted

const SAVE_PATH := "user://aube_fracturee_save.json"
const FORMAT_VERSION := 1


static func write_data(path: String, data: Dictionary) -> bool:
    if not is_valid(data):
        push_error("Refus d'écrire une sauvegarde invalide.")
        return false
    var file := FileAccess.open(path, FileAccess.WRITE)
    if file == null:
        push_error("Ouverture de la sauvegarde impossible (%s)." % error_string(FileAccess.get_open_error()))
        return false
    file.store_string(JSON.stringify(data))
    file.flush()
    var error := file.get_error()
    file.close()
    if error != OK:
        push_error("Écriture de la sauvegarde impossible (%s)." % error_string(error))
        return false
    return true


static func read_data(path: String) -> Dictionary:
    if not FileAccess.file_exists(path):
        return {}
    var file := FileAccess.open(path, FileAccess.READ)
    if file == null:
        push_warning("Lecture de la sauvegarde impossible (%s)." % error_string(FileAccess.get_open_error()))
        return {}
    var text := file.get_as_text()
    file.close()
    var parsed = JSON.parse_string(text)
    if typeof(parsed) != TYPE_DICTIONARY or not is_valid(parsed):
        push_warning("La sauvegarde est invalide ou incompatible; une nouvelle partie sera lancée.")
        return {}
    return parsed


static func is_valid(data: Dictionary) -> bool:
    if not _is_integer(data.get("format_version", null)) or int(data["format_version"]) != FORMAT_VERSION:
        return false
    for key in ["level", "xp", "wins", "hp", "hero_x", "hero_y"]:
        if not _is_integer(data.get(key, null)):
            return false
    if typeof(data.get("signal_sent", null)) != TYPE_BOOL:
        return false
    if data.has("gold") and (not _is_integer(data["gold"]) or int(data["gold"]) < 0):
        return false
    if data.has("heals") and (not _is_integer(data["heals"]) or int(data["heals"]) < 0 or int(data["heals"]) > 2):
        return false
    if data.has("equipment"):
        if typeof(data["equipment"]) != TYPE_ARRAY:
            return false
        for item_id in data["equipment"]:
            if typeof(item_id) != TYPE_STRING:
                return false
    return (
        int(data["level"]) >= 1
        and int(data["level"]) <= 99
        and int(data["xp"]) >= 0
        and int(data["wins"]) >= 0
        and int(data["hp"]) > 0
        and int(data["hero_x"]) >= 0
        and int(data["hero_y"]) >= 0
    )


static func _is_integer(value: Variant) -> bool:
    if typeof(value) == TYPE_INT:
        return true
    return typeof(value) == TYPE_FLOAT and is_finite(value) and floorf(value) == value
