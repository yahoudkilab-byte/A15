from pathlib import Path
root = Path(".")
manifest = next(root.glob("**/app/src/main/AndroidManifest.xml"))
project = manifest.parent
service = project / "java/com/agon/app/service/FloatingStatsService.kt"
service.parent.mkdir(parents=True, exist_ok=True)
service.write_text(r'''package com.agon.app.service
import android.app.Service
import android.content.Context
import android.content.Intent
import android.graphics.Color
import android.graphics.PixelFormat
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Build
import android.os.IBinder
import android.provider.Settings
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.WindowManager
import android.widget.LinearLayout
import android.widget.TextView
import com.agon.app.MeferesApp
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch

class FloatingStatsService : Service() {
    private var wm: WindowManager? = null
    private var panel: LinearLayout? = null
    private var scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    override fun onBind(intent: Intent?): IBinder? = null
    override fun onCreate() {
        super.onCreate()
        if (!Settings.canDrawOverlays(this)) { stopSelf(); return }
        val manager = getSystemService(WINDOW_SERVICE) as WindowManager
        val coins = TextView(this)
        val free = TextView(this)
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(14), dp(9), dp(14), dp(9))
            background = GradientDrawable().apply {
                setColor(0xD9E65A00.toInt())
                cornerRadius = dp(16).toFloat()
                setStroke(dp(1), 0xFFFFA34A.toInt())
            }
            elevation = dp(8).toFloat()
        }
        listOf(coins, free).forEach {
            it.textSize = 14f
            it.setTextColor(Color.WHITE)
            it.typeface = Typeface.DEFAULT_BOLD
            it.gravity = Gravity.CENTER_VERTICAL
            root.addView(it)
        }
        val type = if (Build.VERSION.SDK_INT >= 26) WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
            else @Suppress("DEPRECATION") WindowManager.LayoutParams.TYPE_PHONE
        val lp = WindowManager.LayoutParams(WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.WRAP_CONTENT, type,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
            PixelFormat.TRANSLUCENT).apply { gravity = Gravity.TOP or Gravity.END; x = dp(12); y = dp(130) }
        root.setOnTouchListener(object : View.OnTouchListener {
            var sx=0f; var sy=0f; var ox=0; var oy=0
            override fun onTouch(v: View, e: MotionEvent): Boolean {
                when (e.action) {
                    MotionEvent.ACTION_DOWN -> { sx=e.rawX; sy=e.rawY; ox=lp.x; oy=lp.y; return true }
                    MotionEvent.ACTION_MOVE -> { lp.x=(ox+sx-e.rawX).toInt().coerceAtLeast(0); lp.y=(oy+e.rawY-sy).toInt().coerceAtLeast(0); try { manager.updateViewLayout(root,lp) } catch (_: Exception) {}; return true }
                }
                return true
            }
        })
        try { manager.addView(root,lp); wm=manager; panel=root } catch (_: Exception) { stopSelf(); return }
        scope.launch {
            MeferesApp.instance.engine.overlay.collect { state ->
                coins.text = "◆ ${state.balance} Coins"
                free.text = "◷ ${(state.credits + state.customTime).coerceAtLeast(0.0).toInt()} min free"
            }
        }
    }
    private fun dp(v:Int)=(v*resources.displayMetrics.density).toInt()
    override fun onDestroy() { scope.cancel(); try { panel?.let { wm?.removeView(it) } } catch (_:Exception) {}; panel=null; wm=null; super.onDestroy() }
    companion object {
        fun show(context:Context) { if (!Settings.canDrawOverlays(context)) return; try { context.startService(Intent(context,FloatingStatsService::class.java)) } catch (_:Exception) {} }
        fun hide(context:Context) { try { context.stopService(Intent(context,FloatingStatsService::class.java)) } catch (_:Exception) {} }
    }
}
''', encoding="utf-8")
text = manifest.read_text()
if ".service.FloatingStatsService" not in text:
    marker = '        <service\n            android:name=".service.OverlayService"\n            android:exported="false" />'
    if marker not in text: raise SystemExit("OverlayService manifest entry not found")
    text = text.replace(marker, marker + '\n\n        <service android:name=".service.FloatingStatsService" android:exported="false" />')
    manifest.write_text(text)
monitor = project / "java/com/agon/app/service/MonitorService.kt"
text = monitor.read_text()
if "FloatingStatsService.show(this)" not in text:
    text = text.replace("        promote()\n", "        promote()\n        FloatingStatsService.show(this)\n", 1)
if "FloatingStatsService.hide(this)" not in text:
    text = text.replace("            try {\n                stopForeground(true)", "            try {\n                FloatingStatsService.hide(this)\n                stopForeground(true)", 1)
    text = text.replace("        scope.cancel()\n        FloatingStatsService.hide(this)\n        super.onDestroy()", "        scope.cancel()\n        FloatingStatsService.hide(this)\n        super.onDestroy()")
if "FloatingStatsService.show(this@MonitorService)" not in text:
    text = text.replace(
        "            val start = System.currentTimeMillis()\\n",
        "            val start = System.currentTimeMillis()\\n            if (start - lastFloatingShow >= 10_000L) {\\n                FloatingStatsService.show(this@MonitorService)\\n                lastFloatingShow = start\\n            }\\n",
        1
    )
    text = text.replace(
        "        var lastNotif = 0L\\n",
        "        var lastNotif = 0L\\n        var lastFloatingShow = 0L\\n",
        1
    )
monitor.write_text(text)
print("Floating orange coin/free-time overlay added.")


# Request overlay permission from a visible user action and restart the panel on return.
main = project / "java/com/agon/app/MainActivity.kt"
src = main.read_text(encoding="utf-8")
if "FloatingStatsService" not in src:
    src = src.replace(
        "import com.agon.app.service.MonitorService",
        "import com.agon.app.service.MonitorService\nimport com.agon.app.service.FloatingStatsService",
        1,
    )
if "import androidx.compose.material3.AlertDialog" not in src:
    src = src.replace(
        "import androidx.compose.material3.Icon",
        "import androidx.compose.material3.AlertDialog\nimport androidx.compose.material3.TextButton\nimport androidx.compose.material3.Icon",
        1,
    )
anchor = '    val notifLauncher = rememberLauncherForActivityResult(\n        ActivityResultContracts.RequestPermission(),\n    ) { }\n'
if "overlayPermissionLauncher" not in src:
    addition = anchor + '''
    var showOverlayPermissionDialog by remember {
        mutableStateOf(!Settings.canDrawOverlays(context))
    }
    val overlayPermissionLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.StartActivityForResult(),
    ) {
        if (Settings.canDrawOverlays(context)) {
            showOverlayPermissionDialog = false
            FloatingStatsService.show(context)
        } else {
            showOverlayPermissionDialog = false
        }
    }
'''
    if anchor not in src:
        raise SystemExit("Notification launcher anchor not found in MainActivity")
    src = src.replace(anchor, addition, 1)
dialog_anchor = '    CompositionLocalProvider(LocalBridge provides bridge) {\n'
if "السماح بالظهور فوق التطبيقات" not in src:
    dialog = '''    if (showOverlayPermissionDialog && !Settings.canDrawOverlays(context)) {
        AlertDialog(
            onDismissRequest = { showOverlayPermissionDialog = false },
            title = { Text("تفعيل الواجهة العائمة") },
            text = { Text("اسمح للتطبيق بالظهور فوق التطبيقات الأخرى لعرض رصيد Coins والوقت المجاني أثناء استخدام التطبيقات.") },
            confirmButton = {
                TextButton(onClick = {
                    try {
                        val intent = Intent(
                            Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
                            Uri.parse("package:" + context.packageName),
                        )
                        overlayPermissionLauncher.launch(intent)
                    } catch (_: Exception) {
                        showOverlayPermissionDialog = false
                    }
                }) { Text("فتح الإعدادات") }
            },
            dismissButton = {
                TextButton(onClick = { showOverlayPermissionDialog = false }) {
                    Text("لاحقاً")
                }
            },
        )
    }

'''
    if dialog_anchor not in src:
        raise SystemExit("MainActivity dialog insertion anchor not found")
    src = src.replace(dialog_anchor, dialog + dialog_anchor, 1)
main.write_text(src, encoding="utf-8")

# Retry the floating panel periodically, including after permission is granted later.
monitor = project / "java/com/agon/app/service/MonitorService.kt"
ms = monitor.read_text(encoding="utf-8")
if "var lastFloatingShow" not in ms:
    ms = ms.replace("        var lastNotif = 0L\n", "        var lastNotif = 0L\n        var lastFloatingShow = 0L\n", 1)
if "FloatingStatsService.show(this@MonitorService)" not in ms:
    marker = "            val start = System.currentTimeMillis()\n"
    retry = marker + """            if (start - lastFloatingShow >= 10_000L) {
                FloatingStatsService.show(this@MonitorService)
                lastFloatingShow = start
            }
"""
    if marker not in ms:
        raise SystemExit("MonitorService loop anchor not found")
    ms = ms.replace(marker, retry, 1)
if "override fun onDestroy()" in ms and "FloatingStatsService.hide(this)" not in ms.split("override fun onDestroy()",1)[1]:
    ms = ms.replace(
        "    override fun onDestroy() {\n        running = false\n        scope.cancel()\n",
        "    override fun onDestroy() {\n        running = false\n        scope.cancel()\n        FloatingStatsService.hide(this)\n",
        1,
    )
monitor.write_text(ms, encoding="utf-8")
print("Overlay permission flow and service retry installed.")
