package dev.botstudio

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.io.InputStream
import java.io.OutputStream
import java.util.zip.ZipEntry
import java.util.zip.ZipInputStream
import java.util.zip.ZipOutputStream

/** Project files on private storage. Every path from the UI is checked. */
class Projects(private val context: Context) {
    private val root = File(context.filesDir, "projects").apply { mkdirs() }
    private val skipped = setOf(".packages", "__pycache__", ".env")

    fun names(): List<String> = root.listFiles()?.filter { it.isDirectory }?.map { it.name }?.sorted() ?: emptyList()

    fun dir(name: String): File {
        require(name.matches(Regex("[A-Za-z0-9 _-]{1,40}"))) { "Use letters, numbers, spaces, - and _ (max 40)" }
        return File(root, name)
    }

    fun log(name: String): File = File(context.filesDir, "logs").apply { mkdirs() }.resolve("${dir(name).name}.log")

    fun path(project: String, relative: String): File {
        val base = dir(project).canonicalFile
        val file = File(base, relative).canonicalFile
        require(file.path.startsWith(base.path + File.separator)) { "Invalid path" }
        return file
    }

    fun create(name: String) {
        val target = dir(name)
        require(!target.exists()) { "A project with that name already exists" }
        File(target, "modules").mkdirs()
        for (file in listOf("main.py", "botkit.py", "requirements.txt")) copyAsset("template/$file", File(target, file))
        val config = JSONObject().put("prefix", "!").put("autoRestart", true)
            .put("intents", JSONObject().put("members", true).put("message_content", true))
            .put("modules", JSONObject())
        saveConfig(name, config)
    }

    fun delete(name: String) {
        dir(name).deleteRecursively()
        log(name).delete()
        Secrets.delete(context, name)
    }

    fun files(project: String): JSONArray {
        val base = dir(project)
        val result = JSONArray()
        base.walkTopDown().onEnter { it.name !in skipped }
            .filter { it != base && it.name !in skipped && !it.name.startsWith("data.db") }
            .sortedBy { it.relativeTo(base).invariantSeparatorsPath }
            .forEach { result.put(JSONObject().put("path", it.relativeTo(base).invariantSeparatorsPath).put("dir", it.isDirectory)) }
        return result
    }

    fun config(project: String): JSONObject {
        val file = File(dir(project), "config.json")
        return if (file.exists()) JSONObject(file.readText()) else JSONObject()
    }

    fun saveConfig(project: String, config: JSONObject) {
        File(dir(project), "config.json").writeText(config.toString(2))
    }

    fun catalog() = JSONArray(context.assets.open("modules/catalog.json").bufferedReader().use { it.readText() })

    fun addModule(project: String, id: String) {
        val catalog = catalog()
        val module = (0 until catalog.length()).map { catalog.getJSONObject(it) }.first { it.getString("id") == id }
        File(dir(project), "modules").mkdirs()
        val target = path(project, "modules/$id.py")
        if (!target.exists()) copyAsset("modules/$id.py", target) // never overwrite the user's edits
        val config = config(project)
        val all = config.optJSONObject("modules") ?: JSONObject()
        if (!all.has(id)) {
            val defaults = JSONObject()
            val settings = module.getJSONArray("settings")
            for (i in 0 until settings.length()) settings.getJSONObject(i).let { defaults.put(it.getString("key"), it.get("default")) }
            all.put(id, defaults)
        }
        saveConfig(project, config.put("modules", all))
    }

    private fun copyAsset(asset: String, target: File) {
        context.assets.open(asset).use { input -> target.outputStream().use { input.copyTo(it) } }
    }

    fun export(project: String, out: OutputStream) {
        val base = dir(project)
        ZipOutputStream(out).use { zip ->
            base.walkTopDown().onEnter { it.name !in skipped }.filter { it.isFile && it.name !in skipped }.forEach { file ->
                zip.putNextEntry(ZipEntry(file.relativeTo(base).invariantSeparatorsPath))
                file.inputStream().use { it.copyTo(zip) }
                zip.closeEntry()
            }
        }
    }

    /** Unpacks a ZIP into a new project, rejecting path traversal and oversized archives. */
    fun import(name: String, input: InputStream): String {
        var finalName = name.replace(Regex("[^A-Za-z0-9 _-]"), "_").take(36).ifBlank { "imported" }
        var n = 2
        while (dir(finalName).exists()) finalName = "${finalName.take(36)}-${n++}"
        val temp = File(context.cacheDir, "import").apply { deleteRecursively(); mkdirs() }.canonicalFile
        var total = 0L
        var count = 0
        ZipInputStream(input).use { zip ->
            val buffer = ByteArray(16384)
            while (true) {
                val entry = zip.nextEntry ?: break
                val target = File(temp, entry.name).canonicalFile
                require(target.path.startsWith(temp.path + File.separator)) { "Unsafe path in ZIP" }
                require(++count <= 3000) { "ZIP has too many files" }
                if (entry.isDirectory) {
                    target.mkdirs()
                    continue
                }
                target.parentFile?.mkdirs()
                target.outputStream().use { out ->
                    while (true) {
                        val read = zip.read(buffer)
                        if (read < 0) break
                        total += read
                        require(total <= 100L * 1024 * 1024) { "ZIP is larger than 100 MB unpacked" }
                        out.write(buffer, 0, read)
                    }
                }
            }
        }
        require(count > 0) { "That is not a ZIP file, or it is empty" }
        val children = temp.listFiles().orEmpty()
        val source = if (children.size == 1 && children[0].isDirectory) children[0] else temp
        source.copyRecursively(dir(finalName))
        temp.deleteRecursively()
        return finalName
    }
}
