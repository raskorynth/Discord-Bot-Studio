package dev.botstudio

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import org.json.JSONObject
import java.io.File
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** Per-project environment variables, AES-GCM encrypted with an Android Keystore key. */
object Secrets {
    private const val ALIAS = "botstudio.secrets"

    private fun key(): SecretKey {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (store.getKey(ALIAS, null) as SecretKey?)?.let { return it }
        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        val purposes = KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT
        generator.init(
            KeyGenParameterSpec.Builder(ALIAS, purposes)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .build()
        )
        return generator.generateKey()
    }

    private fun file(context: Context, project: String) =
        File(context.filesDir, "secrets").apply { mkdirs() }.resolve("$project.bin")

    fun load(context: Context, project: String): JSONObject {
        val target = file(context, project)
        if (!target.exists()) return JSONObject()
        val data = target.readBytes()
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.DECRYPT_MODE, key(), GCMParameterSpec(128, data, 0, 12))
        return JSONObject(String(cipher.doFinal(data, 12, data.size - 12), Charsets.UTF_8))
    }

    fun set(context: Context, project: String, name: String, value: String?) {
        val all = load(context, project)
        if (value == null) all.remove(name) else all.put(name, value)
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, key())
        file(context, project).writeBytes(cipher.iv + cipher.doFinal(all.toString().toByteArray()))
    }

    fun delete(context: Context, project: String) {
        file(context, project).delete()
    }
}
