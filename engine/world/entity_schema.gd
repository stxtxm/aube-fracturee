extends RefCounted
## Types d'entités posables sur une carte (data/maps/*.json → "entities").
## Clés communes à toutes : id, kind, cell [x, y], if (condition de présence),
## size [l, h] (emprise en cases, l'ancre est la case en bas à gauche),
## solid (bloque le passage), interact (id de script ou liste de commandes),
## name (nom affiché dans l'invite d'interaction).
## Référence complète : docs/CONTENT.md

const COMMON := ["id", "kind", "cell", "if", "size", "solid", "interact", "name", "prompt"]
const KINDS := {
	# Personnage animé (planche comme celle du héros). wander = rayon de balade en cases.
	"npc": {"req": ["sprite"], "opt": ["facing", "wander", "portrait", "pitch"]},
	# Étal : décor en deux couches (dos/devant) avec le marchand entre les deux.
	"shop": {"req": ["shop", "keeper"], "opt": ["sprite"]},
	# Borne d'aube : soigne et propose de sauvegarder (comportement par défaut).
	"stele": {"req": [], "opt": ["sprite"]},
	# Caisse : s'ouvre une fois (drapeau "chest:<id>").
	"chest": {"req": [], "opt": ["item", "count", "gold", "sprite"]},
	# Décor quelconque. states = image et halo selon des conditions ; span = gardien (planche
	# de combat), large d'autant de cases. Sans sprite : point d'intérêt invisible (porte, vue…).
	"prop": {"req": [], "opt": ["sprite", "states", "glow", "light", "span"]},
	# Terminal d'information : affiche un texte.
	"sign": {"req": ["text"], "opt": ["sprite"]},
	# Passage vers la case « to » de la carte « map », en marchant vers « dir » (chevrons
	# au sol). Le guidage s'en sert pour mener le joueur d'une carte à l'autre.
	"exit": {"req": ["map", "to", "dir"], "opt": []},
	# Zone invisible : lance "touch" quand le héros y entre ("once" = une seule fois).
	"trigger": {"req": ["touch"], "opt": ["once"]},
}

const DEFAULT_SPRITES := {
	"stele": "res://assets/props/borne.webp",
	"chest": "res://assets/props/caisse.webp",
	"shop": "res://assets/props/etal.webp",
	"sign": "res://assets/props/terminal.webp",
}
const EXIT_SPRITES := {
	"up": "res://assets/props/sortie_haut.webp",
	"down": "res://assets/props/sortie_bas.webp",
	"left": "res://assets/props/sortie_gauche.webp",
	"right": "res://assets/props/sortie_droite.webp",
}


static func lint(entity: Variant, where: String) -> Array:
	var errors: Array = []
	if typeof(entity) != TYPE_DICTIONARY:
		errors.append("%s : objet attendu" % where)
		return errors
	var kind := str(entity.get("kind", ""))
	if not KINDS.has(kind):
		errors.append("%s : type d'entité inconnu « %s »" % [where, kind])
		return errors
	var spec: Dictionary = KINDS[kind]
	for key in ["id", "cell"] + Array(spec["req"]):
		if not entity.has(key):
			errors.append("%s (%s) : clé obligatoire « %s » manquante" % [where, kind, key])
	for key in entity:
		if not COMMON.has(key) and not spec["req"].has(key) and not spec["opt"].has(key):
			errors.append("%s (%s) : clé inconnue « %s »" % [where, kind, key])
	return errors
