extends Node
## Lecteur de scripts : exécute une liste de commandes (voir script_schema.gd et
## docs/SCRIPTING.md) en attendant la fin de chacune (dialogue, déplacement,
## combat…). `host` est game_root.gd : il fournit world, dialogue, start_battle(),
## open_shop(), travel(). Un seul script tourne à la fois ; `busy` bloque le héros.

signal started
signal finished

const MAX_CALL_DEPTH := 16
## Commandes pendant lesquelles la boîte de dialogue peut rester ouverte.
const KEEPS_DIALOGUE := [
	"say", "choice", "if", "call", "wait", "sfx", "emote", "face", "jump", "pose",
	"set_flag", "give_item", "take_item", "give_gold", "take_gold", "heal", "notify",
	"music", "shake", "flash", "end",
]

var host: Node
var busy := false
var _depth := 0
var _ended := false


func run(commands: Array, context: Dictionary = {}) -> void:
	if _depth == 0:
		_ended = false
		busy = true
		started.emit()
	_depth += 1
	await _run_list(commands, context, 0)
	_depth -= 1
	if _depth == 0:
		if host != null and host.dialogue != null:
			await host.dialogue.close()
		busy = false
		finished.emit()


func run_script(id: String, context: Dictionary = {}) -> void:
	await run(Content.script_commands(id), context)


func _run_list(list: Array, ctx: Dictionary, depth: int) -> void:
	for cmd in list:
		if _ended:
			return
		if typeof(cmd) != TYPE_DICTIONARY:
			continue
		if cmd.has("if") and not Game.check(cmd["if"]):
			continue
		var name := str(cmd.get("cmd", ""))
		if not KEEPS_DIALOGUE.has(name) and host != null and host.dialogue != null:
			await host.dialogue.close()
		await _exec(name, cmd, ctx, depth)


func _exec(name: String, cmd: Dictionary, ctx: Dictionary, depth: int) -> void:
	var world: Node = host.world if host != null else null
	match name:
		"if":
			var branch: Array = cmd.get("then", []) if Game.check(cmd["cond"]) else cmd.get("else", [])
			await _run_list(branch, ctx, depth)
		"call":
			if depth >= MAX_CALL_DEPTH:
				push_error("Script : trop d'appels imbriqués (%s)" % cmd["script"])
				return
			await _run_list(Content.script_commands(str(cmd["script"])), ctx, depth + 1)
		"wait":
			await get_tree().create_timer(float(cmd["time"])).timeout
		"end":
			_ended = true
		"say":
			var speaker := _speaker(cmd)
			await host.dialogue.say(Game.format_text(str(cmd["text"])), speaker)
		"choice":
			var options: Array = []
			for option in cmd["options"]:
				if Game.check(option.get("if")):
					options.append(option)
			var labels: Array = options.map(func(o: Dictionary) -> String: return Game.format_text(str(o["text"])))
			var text := Game.format_text(str(cmd.get("text", "")))
			var index: int = await host.dialogue.choose(labels, text, _speaker(cmd))
			if index >= 0 and index < options.size():
				await _run_list(options[index].get("then", []), ctx, depth)
		"notify":
			Game.notify(Game.format_text(str(cmd["text"])), str(cmd.get("icon", "")))
		"banner":
			await Screen.banner(Game.format_text(str(cmd["title"])), Game.format_text(str(cmd.get("subtitle", ""))), float(cmd.get("time", 2.4)))
		"move":
			await _move(world, cmd, ctx)
		"face":
			var who: Node = _actor(world, cmd["actor"], ctx)
			if who != null:
				var dir := str(cmd["dir"])
				if Game.DIRS.has(dir):
					who.face(Game.DIRS[dir])
				else:
					var target: Variant = world.entity_cell(_resolve(dir, ctx))
					if target != null:
						who.face_toward(target)
		"emote":
			var who: Node = _actor(world, cmd["actor"], ctx)
			if who != null:
				if bool(cmd.get("wait", true)):
					await who.emote(str(cmd["icon"]))
				else:
					who.emote(str(cmd["icon"]))
		"jump":
			var who: Node = _actor(world, cmd["actor"], ctx)
			if who != null:
				await who.jump(float(cmd.get("height", 10.0)))
		"pose":
			var who: Node = _actor(world, cmd["actor"], ctx)
			if who != null:
				who.set_pose(str(cmd["pose"]))
		"teleport":
			var who: Node = _actor(world, cmd["actor"], ctx)
			if who != null:
				who.place(_cell(cmd["to"]))
				if cmd.has("face"):
					who.face(Game.DIRS.get(str(cmd["face"]), who.facing))
				if who == world.player:
					Game.cell = who.cell
		"travel":
			await host.travel(str(cmd["map"]), _cell(cmd["to"]), str(cmd.get("face", "down")), bool(cmd.get("fade", true)))
		"camera":
			await _camera(world, cmd, ctx)
		"shake":
			world.shake(float(cmd.get("power", 5.0)), float(cmd.get("time", 0.35)))
			Controls.vibrate("medium")
		"fade":
			var color := Color(str(cmd.get("color", "#000000")))
			if bool(cmd.get("wait", true)):
				await Screen.fade(float(cmd["to"]), float(cmd.get("time", 0.5)), color)
			else:
				Screen.fade(float(cmd["to"]), float(cmd.get("time", 0.5)), color)
		"flash":
			Screen.flash(Color(str(cmd.get("color", "#ffffff"))), float(cmd.get("time", 0.3)))
		"tint":
			var color: Color = world.dawn_color() if bool(cmd.get("dawn", false)) else Color(str(cmd.get("color", "#ffffff")))
			await world.tint_to(color, float(cmd.get("time", 1.0)))
		"letterbox":
			await Screen.letterbox(bool(cmd["on"]), float(cmd.get("time", 0.45)))
		"picture":
			var id: Variant = cmd.get("id")
			await Screen.picture("" if id == null else str(id), float(cmd.get("time", 0.9)))
		"weather":
			world.set_weather(str(cmd["type"]))
		"music":
			var id: Variant = cmd.get("id")
			Audio.play_music("" if id == null else str(id), float(cmd.get("fade", 0.8)))
		"sfx":
			Audio.play_sfx(str(cmd["id"]), float(cmd.get("pitch", 1.0)), float(cmd.get("volume", 0.0)))
		"ambience":
			var id: Variant = cmd.get("id")
			Audio.play_ambience("" if id == null else str(id))
		"set_flag":
			var flag := str(cmd["flag"])
			if cmd.has("add"):
				Game.set_flag(flag, int(Game.flag(flag, 0)) + int(cmd["add"]))
			else:
				Game.set_flag(flag, cmd.get("value", true))
		"give_item":
			var count := int(cmd.get("count", 1))
			var worn: bool = Game.acquire(str(cmd["item"]), count)
			if not bool(cmd.get("quiet", false)):
				var item := Content.item(str(cmd["item"]))
				Audio.jingle("item_get")
				Game.notify(("Équipé : %s" if worn else "%s ×" + str(count) if count > 1 else "%s") % item.get("name", cmd["item"]), str(item.get("icon", "bag")))
		"take_item":
			Game.remove_item(str(cmd["item"]), int(cmd.get("count", 1)))
		"give_gold":
			Game.add_gold(int(cmd["amount"]))
			if not bool(cmd.get("quiet", false)):
				Audio.play_sfx("coin")
				Game.notify("+%d crédits" % int(cmd["amount"]), "coin")
		"take_gold":
			Game.spend_gold(mini(int(cmd["amount"]), Game.gold))
		"heal":
			Game.heal_full()
			Audio.play_sfx("heal")
			if world != null:
				world.player.flash(Color(0.7, 1.6, 0.9))
		"save":
			if bool(cmd.get("ask", false)):
				var answer: int = await host.dialogue.choose(["Sauvegarder", "Plus tard"], "Veux-tu sauvegarder ta progression ?", {})
				if answer != 0:
					return
			if Game.save_game():
				Audio.play_sfx("save")
				Game.notify("Partie sauvegardée", "scroll")
			else:
				Audio.play_sfx("ui_error")
				Game.notify("Échec de la sauvegarde !", "gear")
		"shop":
			await host.open_shop(str(cmd["id"]))
		"battle":
			var result: String = await host.start_battle(str(cmd["enemy"]), cmd)
			var key: String = {"win": "on_win", "lose": "on_lose", "flee": "on_flee"}.get(result, "")
			if cmd.has(key):
				await _run_list(cmd[key], ctx, depth)
			elif result == "lose":
				_ended = true
		_:
			push_error("Script : commande inconnue « %s »" % name)


func _move(world: Node, cmd: Dictionary, ctx: Dictionary) -> void:
	var who: Node = _actor(world, cmd["actor"], ctx)
	if who == null:
		return
	var cells: Array = []
	if cmd.has("path"):
		for point in cmd["path"]:
			cells.append(_cell(point))
	elif cmd.has("to"):
		cells.append(_cell(cmd["to"]))
	elif cmd.has("by"):
		cells.append(who.cell + _cell(cmd["by"]))
	var duration: float = who.step_time * (0.62 if bool(cmd.get("run", false)) else 1.0)
	if bool(cmd.get("wait", true)):
		await _walk_actor(world, who, cells, duration, str(cmd.get("face", "")))
	else:
		_walk_actor(world, who, cells, duration, str(cmd.get("face", "")))


func _walk_actor(world: Node, who: Node, cells: Array, duration: float, face: String) -> void:
	await who.walk_path(_straight(who.cell, cells), duration)
	if Game.DIRS.has(face):
		who.face(Game.DIRS[face])
	if who == world.player:
		Game.cell = who.cell


## Décompose un trajet en segments horizontaux puis verticaux (pas de diagonales).
static func _straight(from: Vector2i, points: Array) -> Array:
	var result: Array = []
	var current := from
	for point in points:
		var target: Vector2i = point
		if target.x != current.x and target.y != current.y:
			result.append(Vector2i(target.x, current.y))
		result.append(target)
		current = target
	return result


func _camera(world: Node, cmd: Dictionary, ctx: Dictionary) -> void:
	var time := float(cmd.get("time", 0.8))
	var zoom := float(cmd.get("zoom", 0.0))
	var target: Variant = null
	if cmd.has("actor"):
		target = _actor(world, cmd["actor"], ctx)
	elif cmd.has("to"):
		target = _cell(cmd["to"])
	elif bool(cmd.get("follow", false)) or cmd.get("follow") == "player":
		target = world.player
	if target == null and zoom <= 0.0:
		return
	if target == null:
		target = world.camera.global_position
	if bool(cmd.get("wait", true)):
		await world.camera_to(target, time, zoom)
	else:
		world.camera_to(target, time, zoom)


func _actor(world: Node, id: Variant, ctx: Dictionary) -> Node:
	if world == null:
		return null
	var node: Node = world.actor(_resolve(str(id), ctx))
	if node == null:
		push_warning("Script : acteur introuvable « %s »" % id)
	return node


static func _resolve(id: String, ctx: Dictionary) -> String:
	return str(ctx.get("self", id)) if id == "self" else id


## Infos d'affichage de l'orateur : clé de data/game.json "speakers" ou nom libre.
func _speaker(cmd: Dictionary) -> Dictionary:
	var who := str(cmd.get("who", ""))
	var speakers: Dictionary = Content.config.get("speakers", {})
	var info: Dictionary = speakers.get(who, {"name": who}).duplicate()
	info["name"] = Game.format_text(str(info.get("name", "")))
	for key in ["portrait", "pitch"]:
		if cmd.has(key):
			info[key] = cmd[key]
	info["expr"] = str(cmd.get("expr", "neutral"))
	return info


static func _cell(value: Variant) -> Vector2i:
	if typeof(value) == TYPE_ARRAY and value.size() == 2:
		return Vector2i(int(value[0]), int(value[1]))
	return Vector2i.ZERO
