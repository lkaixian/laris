import java.util.Properties

plugins {
    id("com.android.application")
    // The Flutter Gradle Plugin must be applied after the Android and Kotlin Gradle plugins.
    id("dev.flutter.flutter-gradle-plugin")
}

// The key every published copy is signed with (mobile/make-key.ps1). Not in the repository. Without it a release build uses this computer's debug key: fine for your own phone, never publish it.
val key = Properties().apply { rootProject.file("key.properties").let { if (it.exists()) it.inputStream().use(::load) } }

android {
    namespace = "my.laris.laris_approve"
    compileSdk = flutter.compileSdkVersion
    ndkVersion = flutter.ndkVersion

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    defaultConfig {
        // TODO: Specify your own unique Application ID (https://developer.android.com/studio/build/application-id.html).
        applicationId = "my.laris.laris_approve"
        // You can update the following values to match your application needs.
        // For more information, see: https://flutter.dev/to/review-gradle-config.
        minSdk = 30  // the fingerprint-or-screen-lock prompt that unlocks a key for a short time needs Android 11
        targetSdk = flutter.targetSdkVersion
        versionCode = flutter.versionCode
        versionName = "2026.3.BETA"  // what people see; pubspec.yaml holds it as 2026.3.0-beta
    }

    signingConfigs {
        if (!key.isEmpty) create("release") {
            storeFile = file(key.getProperty("storeFile"))
            storePassword = key.getProperty("storePassword")
            keyAlias = key.getProperty("keyAlias")
            keyPassword = key.getProperty("storePassword")
        }
    }

    buildTypes {
        release {
            signingConfig = signingConfigs.getByName(if (key.isEmpty) "debug" else "release")
        }
    }
}

kotlin {
    compilerOptions {
        jvmTarget = org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17
    }
}

// Push needs the project's own google-services.json (Firebase console > Project settings > Your apps > Android, package my.laris.laris_approve).
// It is not in the repository. Without it the app still builds and works; it just has no push and looks every 3 seconds while open.
if (file("google-services.json").exists()) {
    apply(plugin = "com.google.gms.google-services")
}

dependencies {
    implementation("androidx.biometric:biometric:1.1.0")
}

flutter {
    source = "../.."
}
