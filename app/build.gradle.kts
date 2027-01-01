plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.chaquo.python")
}

android {
    namespace = "dev.botstudio"
    compileSdk = 35

    defaultConfig {
        applicationId = "dev.botstudio"
        minSdk = 24
        targetSdk = 35
        versionCode = 2
        versionName = "1.1"
        ndk { abiFilters += listOf("arm64-v8a", "x86_64") }
    }
    // Optional fixed key, so a newer build installs over the old one. Never commit it.
    // Without it, Gradle signs with the machine's own debug key.
    signingConfigs {
        getByName("debug") {
            if (file("debug.keystore").exists()) {
                storeFile = file("debug.keystore")
                storePassword = "android"
                keyAlias = "androiddebugkey"
                keyPassword = "android"
            }
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

kotlin {
    compilerOptions { jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17) }
}

chaquopy {
    defaultConfig {
        version = "3.11"
        pip {
            install("discord.py==2.7.1")
            install("aiohttp==3.9.1")
            install("packaging")
        }
    }
}
