plugins {
    id("com.android.library")
}

android {
    namespace = "com.stxtxm.aubefracturee.installer"
    compileSdk = 35

    defaultConfig {
        minSdk = 23
        manifestPlaceholders["godotPluginName"] = "ApkInstaller"
        manifestPlaceholders["godotPluginClass"] = "com.stxtxm.aubefracturee.installer.ApkInstallerPlugin"
        manifestPlaceholders["applicationId"] = "com.stxtxm.aubefracturee"
        setProperty("archivesBaseName", "ApkInstaller")
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

dependencies {
    implementation("org.godotengine:godot:4.7.2.stable")
}
