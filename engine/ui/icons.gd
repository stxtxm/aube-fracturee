extends RefCounted
## Icônes 16×16 de assets/ui/icons.png (une rangée) et émotes de assets/ui/emotes.png.
## L'ordre est un contrat avec tools/gen_ui_art.py : ajouter à la fin uniquement.

const ICONS_PATH := "res://assets/ui/icons.png"
const EMOTES_PATH := "res://assets/ui/emotes.png"
const SIZE := 16
const NAMES := [
	"injecteur", "injecteur_plus", "antivirus", "cellule", "cafe",
	"decoupeur", "pistolet", "carabine", "arc", "lance",
	"veste", "gilet", "manteau", "exo", "module", "prisme",
	"coin", "heart", "star", "attack", "shield", "run", "bag", "scroll", "gear", "person",
	"map", "echo", "badge", "cassette", "fusible", "colis", "ampoule",
]
const EMOTES := ["exclaim", "question", "dots", "music", "heart", "anger", "sweat", "sparkle"]

static var _cache: Dictionary = {}


static func texture(icon_name: String) -> Texture2D:
	return _region(ICONS_PATH, NAMES.find(icon_name))


static func emote(emote_name: String) -> Texture2D:
	return _region(EMOTES_PATH, EMOTES.find(emote_name))


static func _region(path: String, index: int) -> Texture2D:
	if index < 0 or not ResourceLoader.exists(path):
		return null
	var key := "%s#%d" % [path, index]
	if not _cache.has(key):
		var atlas := AtlasTexture.new()
		atlas.atlas = load(path)
		atlas.region = Rect2(index * SIZE, 0, SIZE, SIZE)
		_cache[key] = atlas
	return _cache[key]
