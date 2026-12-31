package dev.botstudio

import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.PowerManager
import android.provider.OpenableColumns
import android.provider.Settings
import android.webkit.JavascriptInterface
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import org.json.JSONArray
import org.json.JSONObject
import java.util.concurrent.Executors

private const val PAGE = "file:///android_asset/web/index.html"
private const val PICK_ZIP = 1
private const val PICK_FILE = 2
private const val SAVE_ZIP = 3
private const val SAVE_TEXT = 4

/** Hosts the bundled UI and answers its requests. No remote page is ever loaded. */
class MainActivity : Activity() {
    private lateinit var web: WebView
    private lateinit var projects: Projects
    private val worker = Executors.newSingleThreadExecutor()
    private var pendingProject = ""
    private var pendingText = ""

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        projects = Projects(this)
        pendingProject = savedInstanceState?.getString("project") ?: ""
        pendingText = savedInstanceState?.getString("text") ?: ""
        web = WebView(this)
        web.setBackgroundColor(0xFF111116.toInt())
        web.settings.javaScriptEnabled = true
        web.settings.domStorageEnabled = true
        web.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest) = true
        }
        web.addJavascriptInterface(Bridge(), "Native")
        setContentView(web)
        web.loadUrl(PAGE)
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        outState.putString("project", pendingProject)
        outState.putString("text", pendingText)
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        web.evaluateJavascript("window.onBack && window.onBack()") {
            if (it != "true") moveTaskToBack(true)
        }
    }

    inner class Bridge {
        @JavascriptInterface
        fun call(id: Int, method: String, args: String) {
            worker.execute {
                val reply = try {
                    JSONObject().put("ok", handle(method, JSONObject(args)) ?: JSONObject.NULL)
                } catch (error: Throwable) {
                    JSONObject().put("error", error.message ?: error.javaClass.simpleName)
                }
                runOnUiThread { web.evaluateJavascript("window.__reply($id, $reply)", null) }
            }
        }
    }

    private fun handle(method: String, a: JSONObject): Any? {
        val project = a.optString("project")
        val path = a.optString("path")
        return when (method) {
            "state" -> state()
            "create" -> projects.create(a.getString("name").trim())
            "delete" -> { Slots.stop(this, project); projects.delete(project) }
            "files" -> projects.files(project)
            "read" -> projects.path(project, path).let {
                require(it.length() < 500_000) { "File is too large for the editor" }
                it.readText()
            }
            "write" -> projects.path(project, path).writeText(a.getString("content"))
            "newFile" -> projects.path(project, path).let {
                require(!it.exists()) { "That already exists" }
                if (a.optBoolean("dir")) it.mkdirs() else { it.parentFile?.mkdirs(); it.createNewFile() }
                Unit
            }
            "rename" -> {
                val target = projects.path(project, a.getString("to"))
                require(!target.exists()) { "That name is taken" }
                target.parentFile?.mkdirs()
                require(projects.path(project, path).renameTo(target)) { "Could not rename" }
            }
            "remove" -> { projects.path(project, path).deleteRecursively(); Unit }
            "check" -> Py.module(this, "studio.tools").callAttr("check", a.getString("code"), path).toString()
            "start" -> Slots.start(this, project)
            "stop" -> Slots.stop(this, project)
            "restart" -> { Slots.stop(this, project); Slots.start(this, project) }
            "reload" -> Slots.send(this, project, Slots.RELOAD)
            "log" -> readLog(project)
            "clearLog" -> projects.log(project).writeText("")
            "exec" -> Slots.exec(this, project, a.getString("command"))
            "killTerminal" -> Slots.killTerminal(this)
            "catalog" -> projects.catalog()
            "config" -> projects.config(project)
            "saveConfig" -> {
                projects.saveConfig(project, a.getJSONObject("config"))
                if (a.optBoolean("presence")) Slots.send(this, project, Slots.PRESENCE)
                Unit
            }
            "addModule" -> projects.addModule(project, a.getString("id"))
            "removeModule" -> { projects.path(project, "modules/${a.getString("id")}.py").delete(); Unit }
            "secrets" -> JSONArray(Secrets.load(this, project).keys().asSequence().toList().sorted())
            "setSecret" -> {
                val name = a.getString("name").trim()
                require(name.matches(Regex("[A-Za-z_][A-Za-z0-9_]*"))) { "Use letters, numbers and _" }
                Secrets.set(this, projects.dir(project).name, name, a.getString("value").trim())
            }
            "deleteSecret" -> Secrets.set(this, projects.dir(project).name, a.getString("name"), null)
            "importZip" -> pick(PICK_ZIP, Intent(Intent.ACTION_OPEN_DOCUMENT), "*/*", null)
            "importFile" -> { pendingProject = project; pick(PICK_FILE, Intent(Intent.ACTION_OPEN_DOCUMENT), "*/*", null) }
            "export" -> { pendingProject = project; pick(SAVE_ZIP, Intent(Intent.ACTION_CREATE_DOCUMENT), "application/zip", "$project.zip") }
            "saveText" -> { pendingText = a.getString("content"); pick(SAVE_TEXT, Intent(Intent.ACTION_CREATE_DOCUMENT), "text/plain", a.getString("name")) }
            "open" -> {
                val url = Uri.parse(a.getString("url"))
                require(url.scheme == "https") { "Only https links" }
                runOnUiThread { startActivity(Intent(Intent.ACTION_VIEW, url)) }
            }
            "notifications" -> runOnUiThread {
                if (Build.VERSION.SDK_INT >= 33) requestPermissions(arrayOf("android.permission.POST_NOTIFICATIONS"), 1)
                else startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:$packageName")))
            }
            "battery" -> runOnUiThread {
                startActivity(Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:$packageName")))
            }
            else -> error("Unknown request $method")
        }
    }

    private fun state(): JSONObject {
        val slots = JSONArray()
        for (slot in 0..2) slots.put(Slots.status(this, slot))
        val power = getSystemService(POWER_SERVICE) as PowerManager
        return JSONObject().put("projects", JSONArray(projects.names())).put("slots", slots)
            .put("unrestricted", power.isIgnoringBatteryOptimizations(packageName))
            .put("android", Build.VERSION.RELEASE).put("now", System.currentTimeMillis() / 1000)
    }

    private fun readLog(project: String): String {
        val file = projects.log(project)
        if (!file.exists()) return ""
        return file.inputStream().use {
            it.skip(maxOf(0L, file.length() - 60_000))
            it.readBytes().toString(Charsets.UTF_8)
        }
    }

    private fun pick(code: Int, intent: Intent, type: String, title: String?) {
        intent.addCategory(Intent.CATEGORY_OPENABLE).type = type
        if (title != null) intent.putExtra(Intent.EXTRA_TITLE, title)
        runOnUiThread { startActivityForResult(intent, code) }
    }

    private fun displayName(uri: Uri): String =
        contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use {
            if (it.moveToFirst()) it.getString(0) else null
        } ?: "imported"

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        val uri = data?.data ?: return
        if (resultCode != RESULT_OK) return
        worker.execute {
            val message = try {
                when (requestCode) {
                    PICK_ZIP -> "Imported " + contentResolver.openInputStream(uri)!!.use {
                        projects.import(displayName(uri).removeSuffix(".zip"), it)
                    }
                    PICK_FILE -> {
                        val name = displayName(uri).replace('/', '_')
                        val target = projects.path(pendingProject, name)
                        require(!target.exists()) { "$name already exists" }
                        contentResolver.openInputStream(uri)!!.use { input -> target.outputStream().use { input.copyTo(it) } }
                        "Added $name"
                    }
                    SAVE_ZIP -> {
                        contentResolver.openOutputStream(uri)!!.use { projects.export(pendingProject, it) }
                        "Project exported"
                    }
                    else -> {
                        contentResolver.openOutputStream(uri)!!.use { it.write(pendingText.toByteArray()) }
                        "Saved"
                    }
                }
            } catch (error: Exception) {
                "Failed: ${error.message}"
            }
            runOnUiThread { web.evaluateJavascript("window.onNative(${JSONObject.quote(message)})", null) }
        }
    }
}
