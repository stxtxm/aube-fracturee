extends RefCounted
## Classe de base des suites de tests. Chaque méthode test_* est exécutée
## (éventuellement en coroutine) entre before_each() et after_each().
## Les nœuds ajoutés via add() sont libérés automatiquement après chaque test.
## Voir docs/TESTING.md.

var tree: SceneTree
var suite_name := ""
var current_test := ""
var failures: Array[String] = []
var assertions := 0
var _owned: Array[Node] = []


func before_all() -> void:
	pass


func before_each() -> void:
	pass


func after_each() -> void:
	pass


func after_all() -> void:
	pass


# --- Assertions ------------------------------------------------------------

func ok(condition: bool, message: String = "") -> void:
	assertions += 1
	if not condition:
		_fail(message if not message.is_empty() else "condition fausse")


func eq(actual: Variant, expected: Variant, message: String = "") -> void:
	assertions += 1
	if not _same(actual, expected):
		_fail("%s — obtenu %s, attendu %s" % [message, var_to_str(actual), var_to_str(expected)])


func ne(actual: Variant, unexpected: Variant, message: String = "") -> void:
	assertions += 1
	if _same(actual, unexpected):
		_fail("%s — valeur à éviter obtenue : %s" % [message, var_to_str(actual)])


func near(actual: float, expected: float, tolerance: float = 0.001, message: String = "") -> void:
	assertions += 1
	if absf(actual - expected) > tolerance:
		_fail("%s — obtenu %.4f, attendu %.4f ± %.4f" % [message, actual, expected, tolerance])


func between(actual: float, low: float, high: float, message: String = "") -> void:
	assertions += 1
	if actual < low or actual > high:
		_fail("%s — %.3f hors de [%.3f, %.3f]" % [message, actual, low, high])


func contains(container: Variant, value: Variant, message: String = "") -> void:
	assertions += 1
	var found := false
	if typeof(container) == TYPE_STRING:
		found = str(container).contains(str(value))
	elif container is Array or container is Dictionary or typeof(container) >= TYPE_PACKED_BYTE_ARRAY:
		found = container.has(value)
	if not found:
		_fail("%s — %s ne contient pas %s" % [message, var_to_str(container).left(200), var_to_str(value)])


func fail(message: String) -> void:
	assertions += 1
	_fail(message)


# --- Outils ----------------------------------------------------------------

## Ajoute un nœud à l'arbre ; il sera libéré après le test.
func add(node: Node) -> Node:
	tree.root.add_child(node)
	_owned.append(node)
	return node


func frames(count: int = 1) -> void:
	for i in count:
		await tree.process_frame


func seconds(duration: float) -> void:
	await tree.create_timer(duration).timeout


## Attend qu'une condition devienne vraie (au plus `timeout` secondes réelles).
func until(predicate: Callable, timeout: float = 5.0) -> bool:
	var deadline := Time.get_ticks_msec() + int(timeout * 1000.0)
	while not predicate.call():
		if Time.get_ticks_msec() > deadline:
			return false
		await tree.process_frame
	return true


## Simule une action (A, B, menu, direction) comme le ferait un joueur.
func press(action: String, hold: float = 0.0) -> void:
	var down := InputEventAction.new()
	down.action = action
	down.pressed = true
	Input.parse_input_event(down)
	await tree.process_frame
	if hold > 0.0:
		await tree.create_timer(hold).timeout
	var up := InputEventAction.new()
	up.action = action
	up.pressed = false
	Input.parse_input_event(up)
	await tree.process_frame


## Retrouve un bouton par son libellé (les menus sont reconstruits à chaque ouverture).
func find_button(node: Node, label: String) -> Button:
	for child in node.get_children():
		if child is Button and (child as Button).text == label:
			return child as Button
		var found := find_button(child, label)
		if found != null:
			return found
	return null


func cleanup() -> void:
	for node in _owned:
		if is_instance_valid(node):
			node.queue_free()
	_owned.clear()


func _fail(message: String) -> void:
	failures.append("%s › %s : %s" % [suite_name, current_test, message])


static func _same(a: Variant, b: Variant) -> bool:
	var numeric := [TYPE_INT, TYPE_FLOAT]
	if typeof(a) in numeric and typeof(b) in numeric:
		return is_equal_approx(float(a), float(b))
	if typeof(a) != typeof(b):
		return false
	return a == b
