extends RefCounted
## Conditions déclaratives utilisées partout dans les données (cartes, scripts,
## boutiques, objectifs). `state` est l'autoload Game (ou tout objet qui expose
## flag(), item_count(), gold et level).
##
## Formes acceptées :
##   null / true / false        → valeur littérale
##   "drapeau" / "!drapeau"     → drapeau vrai / faux
##   [cond, cond]               → toutes vraies (ET)
##   {"all": [...]}             → ET
##   {"any": [...]}             → OU
##   {"not": cond}              → NON
##   {"flag": "x", "eq"|"ne"|"gt"|"gte"|"lt"|"lte": valeur}
##   {"item": "id", "gte": 3}   → quantité possédée (défaut : ≥ 1)
##   {"gold": 10} / {"level": 3} → au moins cette valeur

const COMPARATORS := ["eq", "ne", "gt", "gte", "lt", "lte"]
const KEYS := ["all", "any", "not", "flag", "item", "gold", "level"]


static func check(cond: Variant, state: Object) -> bool:
	match typeof(cond):
		TYPE_NIL:
			return true
		TYPE_BOOL:
			return cond
		TYPE_STRING, TYPE_STRING_NAME:
			var text := str(cond)
			if text.begins_with("!"):
				return not truthy(state.flag(text.substr(1)))
			return truthy(state.flag(text))
		TYPE_ARRAY:
			for sub in cond:
				if not check(sub, state):
					return false
			return true
		TYPE_DICTIONARY:
			return _check_dict(cond, state)
	return false


static func _check_dict(cond: Dictionary, state: Object) -> bool:
	if cond.has("all"):
		return check(cond["all"] if typeof(cond["all"]) == TYPE_ARRAY else [cond["all"]], state)
	if cond.has("any"):
		for sub in cond["any"]:
			if check(sub, state):
				return true
		return false
	if cond.has("not"):
		return not check(cond["not"], state)
	if cond.has("flag"):
		var value: Variant = state.flag(str(cond["flag"]), null)
		if not _has_comparator(cond):
			return truthy(value)
		return _compare(value, cond)
	if cond.has("item"):
		var count: int = state.item_count(str(cond["item"]))
		if not _has_comparator(cond):
			return count >= 1
		return _compare(count, cond)
	if cond.has("gold"):
		return state.gold >= int(cond["gold"])
	if cond.has("level"):
		return state.level >= int(cond["level"])
	return false


static func truthy(value: Variant) -> bool:
	match typeof(value):
		TYPE_NIL:
			return false
		TYPE_BOOL:
			return value
		TYPE_INT, TYPE_FLOAT:
			return value != 0
		TYPE_STRING, TYPE_STRING_NAME:
			return not str(value).is_empty()
	return true


## Renvoie les erreurs de forme d'une condition (pour la validation du contenu).
static func lint(cond: Variant) -> Array:
	var errors: Array = []
	match typeof(cond):
		TYPE_NIL, TYPE_BOOL, TYPE_STRING:
			pass
		TYPE_ARRAY:
			for sub in cond:
				errors.append_array(lint(sub))
		TYPE_DICTIONARY:
			var known := 0
			for key in cond:
				if KEYS.has(key):
					known += 1
				elif not COMPARATORS.has(key):
					errors.append("clé de condition inconnue « %s »" % key)
			if known != 1:
				errors.append("une condition doit avoir exactement une clé parmi %s" % [KEYS])
			for key in ["all", "any"]:
				if cond.has(key):
					if typeof(cond[key]) != TYPE_ARRAY:
						errors.append("« %s » attend une liste" % key)
					else:
						errors.append_array(lint(cond[key]))
			if cond.has("not"):
				errors.append_array(lint(cond["not"]))
		_:
			errors.append("condition de type invalide : %s" % type_string(typeof(cond)))
	return errors


static func _has_comparator(cond: Dictionary) -> bool:
	for key in COMPARATORS:
		if cond.has(key):
			return true
	return false


static func _compare(value: Variant, cond: Dictionary) -> bool:
	var numeric := typeof(value) in [TYPE_INT, TYPE_FLOAT, TYPE_NIL]
	var v := float(value) if numeric and value != null else 0.0
	for key in COMPARATORS:
		if not cond.has(key):
			continue
		var target: Variant = cond[key]
		var t_numeric := typeof(target) in [TYPE_INT, TYPE_FLOAT]
		match key:
			"eq":
				if numeric and t_numeric:
					if not is_equal_approx(v, float(target)):
						return false
				elif value != target:
					return false
			"ne":
				if numeric and t_numeric:
					if is_equal_approx(v, float(target)):
						return false
				elif value == target:
					return false
			"gt":
				if not (t_numeric and v > float(target)):
					return false
			"gte":
				if not (t_numeric and v >= float(target)):
					return false
			"lt":
				if not (t_numeric and v < float(target)):
					return false
			"lte":
				if not (t_numeric and v <= float(target)):
					return false
	return true
