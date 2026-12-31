extends RefCounted
## Types d'entités posables sur une carte (data/maps/*.json → "entities").
## Clés communes à toutes : id, kind, cell [x, y], if (condition de présence),
## size [l, h] (emprise en cases, l'ancre est la case en bas à gauche),
## solid (bloque le passage), interact (id de script ou liste de commandes),
## name (nom affiché dans l'invite d'interaction).
## Référence complète : docs/CONTENT.md

const COMMON := ["id", "kind", "cell", "if", "size", "solid", "interact", "name", "prompt"]
const KINDS := {
	# Personnage animé (feuille 8×4 comme le héros). wander = rayon de balade en cases.
	"npc": {"req": ["sprite"], "opt": ["facing", "wander", "portrait", "pitch"]},
	# Étal : décor en deux couches (dos/devant) avec le marchand entre les deux.
	"shop": {"req": ["shop", "keeper"], "opt": ["sprite"]},
	# Borne d'aube : soigne et propose de sauvegarder (comportement par défaut).
	"stele": {"req": [], "opt": ["sprite"]},
	# Caisse : s'ouvre une fois (drapeau "chest:<id>").
	"chest": {"req": [], "opt": ["item", "count", "gold", "sprite"]},
	# Décor quelconque, éventuellement animé (loop = seules les premières images bouclent).
	# Sans sprite : point d'intérêt invisible (porte, affiche, vue…).
	"prop": {"req": [], "opt": ["sprite", "frames", "frame", "fps", "loop", "states", "glow", "light"]},
	# Fissure gardée : décor animé spectaculaire, l'interaction lance son script.
	"fracture": {"req": ["interact"], "opt": ["sprite", "frames", "fps", "glow", "light"]},
	# Terminal d'information : affiche un texte.
	"sign": {"req": ["text"], "opt": ["sprite"]},
	# Passage vers la case « to » de la carte « map », en marchant vers « dir » (chevrons
	# au sol). Le guidage s'en sert pour mener le joueur d'une carte à l'autre.
	"exit": {"req": ["map", "to", "dir"], "opt": []},
	# Zone invisible : lance "touch" quand le héros y entre ("once" = une seule fois).
	"trigger": {"req": ["touch"], "opt": ["once"]},
}

const DEFAULT_SPRITES := {
	"stele": "res://assets/props/borne.png",
	"chest": "res://assets/props/caisse.png",
	"fracture": "res://assets/props/fissure.png",
	"shop": "res://assets/props/etal.png",
	"sign": "res://assets/props/terminal.png",
}
const DEFAULT_FRAMES := {"stele": 4, "chest": 2, "fracture": 6, "shop": 2, "sign": 2}
const EXIT_SPRITES := {
	"up": "res://assets/props/sortie_haut.png",
	"down": "res://assets/props/sortie_bas.png",
	"left": "res://assets/props/sortie_gauche.png",
	"right": "res://assets/props/sortie_droite.png",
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
