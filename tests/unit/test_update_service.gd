extends "res://tests/lib/test_case.gd"
## Détection des méthodes Java exposées par les singletons Android.

const UpdateService = preload("res://scripts/update_service.gd")


class InstallerSingletonMock extends RefCounted:
	var java_methods: Array[String] = []

	func has_java_method(method_name: String) -> bool:
		return java_methods.has(method_name)


func test_android_singleton_method_detection() -> void:
	var installer := InstallerSingletonMock.new()
	installer.java_methods.assign(["installApk", "install_apk"])
	eq(UpdateService.installer_method_name(installer), "installApk", "nom Java prioritaire")

	installer.java_methods.assign(["install_apk"])
	eq(UpdateService.installer_method_name(installer), "install_apk", "alias Java de secours")

	installer.java_methods.clear()
	eq(UpdateService.installer_method_name(installer), "", "singleton sans méthode d'installation")
