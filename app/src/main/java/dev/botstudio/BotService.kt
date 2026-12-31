package dev.botstudio

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.net.wifi.WifiManager
import android.os.Build
import android.os.Debug
import android.os.IBinder
import android.os.PowerManager
import android.os.Process
import android.os.SystemClock
import com.chaquo.python.PyObject
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import org.json.JSONObject
import java.io.File
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicInteger
import kotlin.concurrent.thread

object Py {
    @Synchronized
    fun module(context: Context, name: String): PyObject {
        if (!Python.isStarted()) Python.start(AndroidPlatform(context.applicationContext))
        return Python.getInstance().getModule(name)
    }
}

private const val CHANNEL = "bots"

/** Promotes a service to the foreground with a notification on every Android version. */
private fun Service.goForeground(id: Int, text: String, stopAction: Intent) {
    val manager = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
    if (Build.VERSION.SDK_INT >= 26) {
        manager.createNotificationChannel(NotificationChannel(CHANNEL, "Running bots", NotificationManager.IMPORTANCE_LOW))
    }
    val flags = PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
    val open = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java), flags)
    val stop = PendingIntent.getService(this, id, stopAction, flags)
    @Suppress("DEPRECATION")
    val builder = if (Build.VERSION.SDK_INT >= 26) Notification.Builder(this, CHANNEL) else Notification.Builder(this)
    @Suppress("DEPRECATION")
    val notification = builder.setSmallIcon(R.drawable.ic_bot).setContentTitle("Bot Studio").setContentText(text)
        .setContentIntent(open).setOngoing(true)
        .addAction(android.R.drawable.ic_media_pause, "Stop", stop)
        .build()
    if (Build.VERSION.SDK_INT >= 34) startForeground(id, notification, 1 shl 30 /* specialUse */)
    else startForeground(id, notification)
}

/** Hosts one running bot in its own process. */
abstract class BotService(private val slot: Int) : Service() {
    private var worker: Thread? = null
    @Volatile private var stopping = false
    private var wakeLock: PowerManager.WakeLock? = null
    private var wifiLock: WifiManager.WifiLock? = null

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            Slots.START -> start(intent.getStringExtra("project") ?: return START_NOT_STICKY)
            Slots.STOP -> shutdown()
            Slots.RELOAD -> control("reload")
            Slots.PRESENCE -> control("update_presence")
            else -> stopSelf()
        }
        // If Android kills the process, it redelivers START and the bot comes back.
        return START_REDELIVER_INTENT
    }

    private fun control(function: String) {
        if (worker == null) stopSelf() else thread { Py.module(this, "studio.runner").callAttr(function) }
    }

    private fun start(project: String) {
        goForeground(slot + 1, "Running $project", Intent(this, javaClass).setAction(Slots.STOP))
        if (worker != null) return
        acquireLocks()
        val runner = Py.module(this, "studio.runner")
        val directory = Slots.dir(this, slot)
        startStats(directory)
        worker = thread(name = "bot") {
            val projects = Projects(this)
            var failures = 0
            while (!stopping) {
                val began = SystemClock.elapsedRealtime()
                val outcome = try {
                    val env = Secrets.load(this, project)
                    if (env.optString("DISCORD_TOKEN").isEmpty()) {
                        Slots.write(this, slot, project, "crashed", "Add the DISCORD_TOKEN secret in Settings first.")
                        "fatal"
                    } else {
                        runner.callAttr("run", projects.dir(project).path, directory.path, projects.log(project).path, env.toString()).toString()
                    }
                } catch (error: Exception) {
                    Slots.write(this, slot, project, "crashed", error.javaClass.simpleName + ": " + error.message)
                    "fatal"
                }
                val restart = runCatching { projects.config(project).optBoolean("autoRestart", true) }.getOrDefault(false)
                if (outcome != "crashed" || !restart || stopping) break
                if (SystemClock.elapsedRealtime() - began > 5 * 60_000) failures = 0
                if (++failures > 6) break
                val wait = minOf(300, 5 shl (failures - 1))
                Slots.write(this, slot, project, "waiting", "Crashed. Restart $failures of 6 in ${wait}s")
                var slept = 0
                while (slept++ < wait && !stopping) Thread.sleep(1000)
            }
            if (!stopping) finish()
        }
    }

    private fun startStats(directory: File) {
        thread(isDaemon = true) {
            var cpu = Process.getElapsedCpuTime()
            var time = SystemClock.elapsedRealtime()
            while (true) {
                Thread.sleep(2000)
                val nowCpu = Process.getElapsedCpuTime()
                val now = SystemClock.elapsedRealtime()
                val stats = JSONObject().put("cpu", (nowCpu - cpu) * 100 / maxOf(1L, now - time)).put("mem", Debug.getPss() / 1024)
                runCatching { File(directory, "stats.json").writeText(stats.toString()) }
                cpu = nowCpu
                time = now
            }
        }
    }

    private fun shutdown() {
        if (stopping) return
        stopping = true
        thread {
            val running = worker
            if (running != null) {
                runCatching { Py.module(this, "studio.runner").callAttr("stop") }
                running.join(10_000)
            }
            Slots.stopped(this, slot)
            finish()
        }
    }

    /** Ends the service and its process so the next start gets a fresh interpreter. */
    private fun finish() {
        releaseLocks()
        @Suppress("DEPRECATION")
        stopForeground(true)
        stopSelf()
        Thread.sleep(300)
        Process.killProcess(Process.myPid())
    }

    @Suppress("DEPRECATION")
    private fun acquireLocks() {
        wakeLock = (getSystemService(Context.POWER_SERVICE) as PowerManager)
            .newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "botstudio:bot$slot").apply { acquire() }
        wifiLock = (applicationContext.getSystemService(Context.WIFI_SERVICE) as WifiManager)
            .createWifiLock(WifiManager.WIFI_MODE_FULL_HIGH_PERF, "botstudio:bot$slot").apply { acquire() }
    }

    private fun releaseLocks() {
        wakeLock?.takeIf { it.isHeld }?.release()
        wifiLock?.takeIf { it.isHeld }?.release()
    }
}

class Bot0 : BotService(0)
class Bot1 : BotService(1)
class Bot2 : BotService(2)

/** Runs console commands in a separate process so a stuck script can be killed. */
class TermService : Service() {
    private val queue = Executors.newSingleThreadExecutor()
    private val pending = AtomicInteger()

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action != Slots.EXEC) {
            Process.killProcess(Process.myPid())
            return START_NOT_STICKY
        }
        goForeground(50, "Running a console command", Intent(this, TermService::class.java).setAction(Slots.STOP))
        val project = intent.getStringExtra("project") ?: return START_NOT_STICKY
        val command = intent.getStringExtra("command") ?: return START_NOT_STICKY
        pending.incrementAndGet()
        queue.execute {
            val projects = Projects(this)
            try {
                Py.module(this, "studio.terminal").callAttr("execute", command, projects.dir(project).path, projects.log(project).path)
            } catch (error: Exception) {
                projects.log(project).appendText("Console error: ${error.message}\n")
            }
            if (pending.decrementAndGet() == 0) {
                @Suppress("DEPRECATION")
                stopForeground(true)
                stopSelf()
            }
        }
        return START_NOT_STICKY
    }
}
