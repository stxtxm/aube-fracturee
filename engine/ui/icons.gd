extends RefCounted
## Icônes : objets (assets/icons/<nom>.webp, voir tools/art/icons.py) et pictogrammes
## blancs de l'interface (.svg) ; émotes dans assets/emotes/<nom>.svg.

const FOLDERS := ["res://assets/icons/%s.webp", "res://assets/icons/%s.svg"]
const EMOTE := "res://assets/emotes/%s.svg"


## Image d'une icône ; null si elle n'existe pas.
static func texture(icon_name: String) -> Texture2D:
	for path: String in FOLDERS:
		if ResourceLoader.exists(path % icon_name):
			return load(path % icon_name)
	return null


static func emote(emote_name: String) -> Texture2D:
	return load(EMOTE % emote_name)
