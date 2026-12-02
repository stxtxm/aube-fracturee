extends SceneTree
## Lanceur de tests headless : découvre tests/unit/test_*.gd puis
## tests/integration/test_*.gd et exécute chaque méthode test_*.
##
##   ./test.sh                         toute la suite
##   ./test.sh --filter=battle         suites/tests dont le nom contient « battle »
##
## Chaque test démarre avec une partie neuve et des fichiers utilisateur isolés.

const SUITE_DIRS := ["res://tests/unit", "res://tests/integration"]
const TEST_SAVE := "user://test_save.json"
const TEST_SETTINGS := "user://test_settings.cfg"


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var filter := ""
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--filter="):
			filter = arg.substr(9)
	var game: Node = root.get_node("Game")
	var settings: Node = root.get_node("Settings")
	var content: Node = root.get_node("Content")
	game.save_path = TEST_SAVE
	settings.path = TEST_SETTINGS
	var failures: Array[String] = []
	var tests_run := 0
	var assertions := 0
	var started := Time.get_ticks_msec()
	for path in _suite_files():
		var script: GDScript = load(path)
		if script == null:
			failures.append("%s : impossible de charger la suite (erreur de syntaxe ?)" % path)
			continue
		var suite_name := path.get_file().get_basename()
		var methods: Array[String] = []
		for method in script.get_script_method_list():
			var name := str(method["name"])
			if name.begins_with("test_") and not methods.has(name):
				if filter.is_empty() or suite_name.contains(filter) or name.contains(filter):
					methods.append(name)
		if methods.is_empty():
			continue
		print("● %s" % suite_name)
		var suite = script.new()
		suite.tree = self
		suite.suite_name = suite_name
		await suite.before_all()
		for method in methods:
			_reset_state(game, settings, content)
			suite.current_test = method
			var before: int = suite.failures.size()
			await suite.before_each()
			await suite.call(method)
			await suite.after_each()
			suite.cleanup()
			Engine.time_scale = 1.0
			await process_frame
			tests_run += 1
			if suite.failures.size() == before:
				print("  ✓ %s" % method)
			else:
				for i in range(before, suite.failures.size()):
					printerr("  ✗ %s" % suite.failures[i])
		await suite.after_all()
		failures.append_array(suite.failures)
		assertions += suite.assertions
	_reset_state(game, settings, content)
	var elapsed := (Time.get_ticks_msec() - started) / 1000.0
	if failures.is_empty() and tests_run > 0:
		print("TESTS: PASS (%d tests, %d vérifications, %.1fs)" % [tests_run, assertions, elapsed])
		quit(0)
	else:
		printerr("TESTS: FAIL (%d échec(s) sur %d tests)" % [failures.size(), tests_run])
		for failure in failures:
			printerr("  - " + failure)
		quit(1)


func _suite_files() -> Array[String]:
	var files: Array[String] = []
	for dir in SUITE_DIRS:
		var names := DirAccess.get_files_at(dir)
		names.sort()
		for file_name in names:
			if file_name.begins_with("test_") and file_name.ends_with(".gd"):
				files.append(dir.path_join(file_name))
	return files


func _reset_state(game: Node, settings: Node, content: Node) -> void:
	paused = false
	Engine.time_scale = 1.0
	for path in [TEST_SAVE, TEST_SETTINGS]:
		if FileAccess.file_exists(path):
			DirAccess.remove_absolute(ProjectSettings.globalize_path(path))
	settings.load_settings()
	game.new_game()
