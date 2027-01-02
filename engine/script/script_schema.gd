extends RefCounted
## Schéma des commandes du langage de script (mise en scène, dialogues, effets).
## Source unique utilisée par le validateur de contenu ET par le lecteur de
## scripts : une commande absente d'ici est refusée au chargement.
##
## req    : clés obligatoires
## opt    : clés facultatives
## blocks : clés qui contiennent des listes de commandes imbriquées
## Toute commande accepte aussi "if" (condition) : elle est ignorée si fausse.
## Référence complète et exemples : docs/SCRIPTING.md

const COMMANDS := {
	# Déroulement
	"if": {"req": ["cond"], "opt": ["then", "else"], "blocks": ["then", "else"]},
	"call": {"req": ["script"], "opt": []},
	"wait": {"req": ["time"], "opt": []},
	"end": {"req": [], "opt": []},
	# Dialogues et textes
	"say": {"req": ["text"], "opt": ["who", "portrait", "expr", "pitch"]},
	"choice": {"req": ["options"], "opt": ["text", "who", "portrait", "expr"]},
	"notify": {"req": ["text"], "opt": ["icon"]},
	"banner": {"req": ["title"], "opt": ["subtitle", "time"]},
	# Acteurs ("player" ou id d'entité)
	"move": {"req": ["actor"], "opt": ["to", "by", "path", "run", "wait", "face"]},
	"face": {"req": ["actor", "dir"], "opt": []},
	"emote": {"req": ["actor", "icon"], "opt": ["wait"]},
	"jump": {"req": ["actor"], "opt": ["height"]},
	"pose": {"req": ["actor", "pose"], "opt": []},
	"teleport": {"req": ["actor", "to"], "opt": ["face"]},
	# Change de carte. fade = false : le script gère lui-même le noir (réveil, cinématique…)
	"travel": {"req": ["map", "to"], "opt": ["face", "fade"]},
	# Caméra et écran
	"camera": {"req": [], "opt": ["to", "actor", "follow", "time", "zoom", "wait"]},
	"shake": {"req": [], "opt": ["power", "time"]},
	"fade": {"req": ["to"], "opt": ["time", "color", "wait"]},
	"flash": {"req": [], "opt": ["color", "time"]},
	"tint": {"req": [], "opt": ["color", "time", "dawn"]},
	"letterbox": {"req": ["on"], "opt": ["time"]},
	# Image plein écran sous les dialogues (assets/pictures/<id>.webp) ; sans id, elle s'efface.
	"picture": {"req": [], "opt": ["id", "time"]},
	"weather": {"req": ["type"], "opt": []},
	# Audio
	"music": {"req": [], "opt": ["id", "fade"]},
	"sfx": {"req": ["id"], "opt": ["pitch", "volume"]},
	"ambience": {"req": [], "opt": ["id"]},
	# État de la partie
	"set_flag": {"req": ["flag"], "opt": ["value", "add"]},
	"give_item": {"req": ["item"], "opt": ["count", "quiet"]},
	"take_item": {"req": ["item"], "opt": ["count"]},
	"give_gold": {"req": ["amount"], "opt": ["quiet"]},
	"take_gold": {"req": ["amount"], "opt": []},
	"heal": {"req": [], "opt": []},
	"save": {"req": [], "opt": ["ask"]},
	"shop": {"req": ["id"], "opt": []},
	"battle": {"req": ["enemy"], "opt": ["bg", "music", "can_flee", "tutorial", "on_win", "on_lose", "on_flee"], "blocks": ["on_win", "on_lose", "on_flee"]},
}

const DIRS := ["up", "down", "left", "right"]
const POSES := ["stand", "lie", "gesture"]
const WEATHERS := ["none", "rain", "storm"]
const EMOTES := ["exclaim", "question", "dots", "music", "heart", "anger", "sweat", "sparkle"]


## Valide une liste de commandes (récursivement) et renvoie les erreurs.
static func lint_commands(list: Variant, where: String) -> Array:
	var errors: Array = []
	if typeof(list) != TYPE_ARRAY:
		errors.append("%s : une liste de commandes est attendue" % where)
		return errors
	for i in list.size():
		var cmd: Variant = list[i]
		var here := "%s[%d]" % [where, i]
		if typeof(cmd) != TYPE_DICTIONARY or not cmd.has("cmd"):
			errors.append("%s : objet {\"cmd\": …} attendu" % here)
			continue
		var name := str(cmd["cmd"])
		if not COMMANDS.has(name):
			errors.append("%s : commande inconnue « %s »" % [here, name])
			continue
		var spec: Dictionary = COMMANDS[name]
		for key in spec["req"]:
			if not cmd.has(key):
				errors.append("%s (%s) : clé obligatoire « %s » manquante" % [here, name, key])
		for key in cmd:
			if key == "cmd" or key == "if" or spec["req"].has(key) or spec["opt"].has(key):
				continue
			errors.append("%s (%s) : clé inconnue « %s »" % [here, name, key])
		for key in spec.get("blocks", []):
			if cmd.has(key):
				errors.append_array(lint_commands(cmd[key], "%s.%s" % [here, key]))
		if name == "choice":
			if typeof(cmd.get("options")) != TYPE_ARRAY or cmd["options"].is_empty():
				errors.append("%s (choice) : « options » doit être une liste non vide" % here)
			else:
				for j in cmd["options"].size():
					var option: Variant = cmd["options"][j]
					if typeof(option) != TYPE_DICTIONARY or not option.has("text"):
						errors.append("%s.options[%d] : {\"text\": …} attendu" % [here, j])
					elif option.has("then"):
						errors.append_array(lint_commands(option["then"], "%s.options[%d].then" % [here, j]))
		if name == "face" and typeof(cmd.get("dir")) != TYPE_STRING:
			errors.append("%s (face) : « dir » = direction (up/down/left/right) ou id d'acteur" % here)
		if name == "pose" and not POSES.has(str(cmd.get("pose", ""))):
			errors.append("%s (pose) : pose inconnue « %s »" % [here, cmd.get("pose")])
		if name == "weather" and not WEATHERS.has(str(cmd.get("type", ""))):
			errors.append("%s (weather) : météo inconnue « %s »" % [here, cmd.get("type")])
		if name == "emote" and not EMOTES.has(str(cmd.get("icon", ""))):
			errors.append("%s (emote) : émote inconnue « %s »" % [here, cmd.get("icon")])
	return errors


## Parcourt toutes les commandes (imbriquées comprises) : utile pour vérifier les références.
static func walk(list: Variant, visitor: Callable) -> void:
	if typeof(list) != TYPE_ARRAY:
		return
	for cmd in list:
		if typeof(cmd) != TYPE_DICTIONARY:
			continue
		visitor.call(cmd)
		var spec: Dictionary = COMMANDS.get(str(cmd.get("cmd", "")), {})
		for key in spec.get("blocks", []):
			walk(cmd.get(key), visitor)
		if str(cmd.get("cmd", "")) == "choice" and typeof(cmd.get("options")) == TYPE_ARRAY:
			for option in cmd["options"]:
				if typeof(option) == TYPE_DICTIONARY:
					walk(option.get("then"), visitor)
