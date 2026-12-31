package dev.botstudio

import android.app.ActivityManager
import android.content.Context
import android.content.Intent
import android.os.Build
import org.json.JSONObject
import java.io.File

/** Maps projects to the three bot processes and reads their published state. */
object Slots {
    const val START = "dev.botstudio.START"
    const val STOP = "dev.botstudio.STOP"
    const val RELOAD = "dev.botstudio.RELOAD"
    const val PRESENCE = "dev.botstudio.PRESENCE"
    const val EXEC = "dev.botstudio.EXEC"

    private val services = listOf(Bot0::class.java, Bot1::class.java, Bot2::class.java)

    fun dir(context: Context, slot: Int) = File(context.filesDir, "run/slot$slot").apply { mkdirs() }

    fun write(context: Context, slot: Int, project: String, state: String, message: String) {
        val data = JSONObject().put("project", project).put("state", state).put("message", message)
            .put("updated", System.currentTimeMillis() / 1000.0)
        File(dir(context, slot), "state.json").writeText(data.toString())
    }

    fun stopped(context: Context, slot: Int) = write(context, slot, read(context, slot).optString("project"), "stopped", "Stopped")

    private fun read(context: Context, slot: Int): JSONObject =
        runCatching { JSONObject(File(dir(context, slot), "state.json").readText()) }.getOrDefault(JSONObject())

    private fun alive(context: Context, slot: Int): Boolean {
        val manager = context.getSystemService(Context.ACTIVITY_SERVICE) as ActivityManager
        return manager.runningAppProcesses.orEmpty().any { it.processName == "${context.packageName}:bot$slot" }
    }

    /** State of one slot; a dead process is never reported as running. */
    fun status(context: Context, slot: Int): JSONObject {
        val data = read(context, slot)
        val state = data.optString("state", "stopped")
        val recent = System.currentTimeMillis() / 1000.0 - data.optDouble("updated", 0.0) < 20
        if (alive(context, slot)) {
            runCatching {
                val stats = JSONObject(File(dir(context, slot), "stats.json").readText())
                data.put("cpu", stats.opt("cpu")).put("mem", stats.opt("mem"))
            }
        } else if (state != "stopped" && state != "crashed" && !(state == "starting" && recent)) {
            data.put("state", "stopped").put("message", "The process was ended by Android")
        }
        return data.put("slot", slot)
    }

    fun active(status: JSONObject) = status.optString("state") in setOf("starting", "online", "reloading", "waiting")

    fun find(context: Context, project: String): Int? = services.indices.firstOrNull {
        val status = status(context, it)
        status.optString("project") == project && active(status)
    }

    private fun intent(context: Context, slot: Int, action: String) = Intent(context, services[slot]).setAction(action)

    private fun foreground(context: Context, intent: Intent) {
        if (Build.VERSION.SDK_INT >= 26) context.startForegroundService(intent) else context.startService(intent)
    }

    @Synchronized
    fun start(context: Context, project: String) {
        if (find(context, project) != null) return
        val statuses = services.indices.map { status(context, it) }
        // Prefer the slot that already shows this project, so its last error is replaced.
        val slot = services.indices.firstOrNull { statuses[it].optString("project") == project && !alive(context, it) }
            ?: services.indices.firstOrNull { !active(statuses[it]) && !alive(context, it) }
            ?: error("Three bots are already running. Stop one first.")
        File(dir(context, slot), "stats.json").delete()
        write(context, slot, project, "starting", "Starting Python…")
        foreground(context, intent(context, slot, START).putExtra("project", project))
    }

    fun send(context: Context, project: String, action: String) {
        val slot = find(context, project) ?: return
        context.startService(intent(context, slot, action))
    }

    /** Stops the bot and waits for its process to end. Call off the main thread. */
    fun stop(context: Context, project: String) {
        val slot = find(context, project) ?: return
        if (alive(context, slot)) {
            context.startService(intent(context, slot, STOP))
            var waited = 0
            while (alive(context, slot) && waited++ < 150) Thread.sleep(100)
        } else {
            context.stopService(intent(context, slot, STOP))
            stopped(context, slot)
        }
    }

    fun exec(context: Context, project: String, command: String) {
        foreground(context, Intent(context, TermService::class.java).setAction(EXEC)
            .putExtra("project", project).putExtra("command", command))
    }

    fun killTerminal(context: Context) {
        val manager = context.getSystemService(Context.ACTIVITY_SERVICE) as ActivityManager
        context.stopService(Intent(context, TermService::class.java))
        manager.runningAppProcesses.orEmpty().filter { it.processName == "${context.packageName}:term" }
            .forEach { android.os.Process.killProcess(it.pid) }
    }
}
