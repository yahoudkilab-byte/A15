from pathlib import Path

repo = Path(__file__).resolve().parents[2]
settings = next(repo.rglob("settings.gradle.kts"), None) or next(repo.rglob("settings.gradle"), None)
if settings is None:
    raise SystemExit("Android project not found")
app_dir = settings.parent / "app"
base = app_dir / "src/main/java/com/agon/app/service/Guards.kt"
s = base.read_text(encoding="utf-8")

gradle = app_dir / "build.gradle.kts"
g = gradle.read_text(encoding="utf-8")
dep = '    implementation("com.rmtheis:tess-two:9.1.0")\n'
if "com.rmtheis:tess-two" not in g:
    marker = 'dependencies {\n'
    if marker not in g:
        raise SystemExit("Gradle dependencies block not found")
    gradle.write_text(g.replace(marker, marker + dep, 1), encoding="utf-8")

imports = '''import android.graphics.Bitmap
import android.os.Build
import com.googlecode.tesseract.android.TessBaseAPI
import java.io.File
'''
if "import com.googlecode.tesseract.android.TessBaseAPI" not in s:
    anchor = "import android.content.Intent\n"
    if anchor not in s:
        raise SystemExit("Guards.kt import anchor not found")
    s = s.replace(anchor, anchor + imports, 1)

fields = '''    private val ocrScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    @Volatile private var lastOcrRequestAt: Long = 0L
    @Volatile private var tessApi: TessBaseAPI? = null
    private val tessLock = Any()
'''
anchor = '    @Volatile private var lastKeywordSignature: String = ""\n'
if "lastOcrRequestAt" not in s:
    if anchor not in s:
        raise SystemExit("Guards.kt service fields anchor not found")
    s = s.replace(anchor, anchor + fields, 1)

original_anchor = '''        if (blockedWords.isNotEmpty()) {
            val visibleText = try { collectText(rootInActiveWindow, 0) } catch (_: Exception) { "" }
            val lowerText = visibleText.lowercase()
            val matched = blockedWords.firstOrNull { lowerText.contains(it.lowercase()) }
            if (matched != null) {
                val keywordNow = System.currentTimeMillis()
                val signature = "$pkg:${matched.lowercase()}"
                if (signature != lastKeywordSignature || keywordNow - lastKeywordActionAt > 1800L) {
                    lastKeywordSignature = signature
                    lastKeywordActionAt = keywordNow
                    performGlobalAction(GLOBAL_ACTION_BACK)
                }
                return
            }
        }
'''
guarded_anchor = original_anchor.replace(
    "if (blockedWords.isNotEmpty()) {",
    "if (pkg != packageName && blockedWords.isNotEmpty()) {",
    1,
)
if "requestKeywordOcr(blockedWords, pkg)" not in s:
    if original_anchor in s:
        s = s.replace(original_anchor, guarded_anchor, 1)
    elif guarded_anchor not in s:
        raise SystemExit("Existing keyword matching block not found")
    s = s.replace(
        guarded_anchor,
        guarded_anchor + '''        if (pkg != packageName && blockedWords.isNotEmpty()) {
            requestKeywordOcr(blockedWords, pkg)
        }
''',
        1,
    )


methods = r'''
    /** OCR supplements accessibility text for image-rendered words. Android blocks screenshots
     * from secure/DRM windows; screenshot OCR requires Android 11 or newer. */
    private fun requestKeywordOcr(blockedWords: List<String>, pkg: String) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R) return
        val now = System.currentTimeMillis()
        if (now - lastOcrRequestAt < 2500L) return
        lastOcrRequestAt = now
        try {
            takeScreenshot(android.view.Display.DEFAULT_DISPLAY, mainExecutor,
                object : TakeScreenshotCallback {
                    override fun onSuccess(result: ScreenshotResult) {
                        val bitmap = try {
                            val hardware = result.hardwareBuffer
                            try {
                                Bitmap.wrapHardwareBuffer(hardware, result.colorSpace)
                                    ?.copy(Bitmap.Config.ARGB_8888, false)
                            } finally {
                                hardware.close()
                            }
                        } catch (_: Exception) {
                            null
                        } ?: return
                        ocrScope.launch {
                            try {
                                // A screenshot is asynchronous: discard it unless the same
                                // foreground app is still visible before and after OCR.
                                val packageBeforeOcr = rootInActiveWindow?.packageName?.toString()
                                if (packageBeforeOcr != pkg || packageBeforeOcr == packageName) return@launch
                                val recognized = recognizeText(bitmap)
                                val packageAfterOcr = rootInActiveWindow?.packageName?.toString()
                                if (packageAfterOcr != pkg || packageAfterOcr == packageName) return@launch
                                val lower = recognized.lowercase()
                                val matched = blockedWords.firstOrNull { lower.contains(it.lowercase()) }
                                if (matched != null) {
                                    val actionAt = System.currentTimeMillis()
                                    val signature = "$pkg:${matched.lowercase()}"
                                    if (signature != lastKeywordSignature || actionAt - lastKeywordActionAt > 1800L) {
                                        lastKeywordSignature = signature
                                        lastKeywordActionAt = actionAt
                                        performGlobalAction(GLOBAL_ACTION_BACK)
                                    }
                                }
                            } finally {
                                bitmap.recycle()
                            }
                        }
                    }

                    override fun onFailure(errorCode: Int) {
                        // Android can deny screenshots for secure or protected windows.
                    }
                })
        } catch (_: Exception) {
            // Keep accessibility-based keyword blocking available when OCR is unavailable.
        }
    }

    private fun recognizeText(bitmap: Bitmap): String {
        val api = synchronized(tessLock) {
            tessApi ?: run {
                val root = File(filesDir, "meferes-ocr")
                val data = File(root, "tessdata")
                if (!data.exists()) data.mkdirs()
                listOf("ara", "eng").forEach { language ->
                    val target = File(data, "$language.traineddata")
                    if (!target.exists()) assets.open("tessdata/$language.traineddata").use { input ->
                        target.outputStream().use { output -> input.copyTo(output) }
                    }
                }
                TessBaseAPI().also { engine ->
                    if (!engine.init(root.absolutePath, "ara+eng")) {
                        engine.end()
                        throw IllegalStateException("Tesseract initialization failed")
                    }
                    tessApi = engine
                }
            }
        }
        synchronized(tessLock) {
            api.setImage(bitmap)
            return try { api.getUTF8Text() ?: "" } finally { api.clear() }
        }
    }
'''
# Use the actual foreground window package, not the keyboard package from the event.
# When the user types in Meferes settings, the IME may emit the event while the
# launcher is still the active window. Never scan or OCR the launcher's own UI.
foreground_patch = '''        val pkg = event.packageName?.toString() ?: return
        if (pkg == packageName) return
'''
foreground_replacement = '''        val eventPkg = event.packageName?.toString() ?: return
        // Ignore IME/keyboard events when Android cannot identify the active app.
        val activeRoot = rootInActiveWindow ?: return
        val pkg = activeRoot.packageName?.toString() ?: return
        if (pkg == packageName) return
'''
if foreground_patch in s:
    s = s.replace(foreground_patch, foreground_replacement, 1)
elif foreground_replacement not in s:
    raise SystemExit("Foreground package patch anchor not found")

if "private fun requestKeywordOcr" not in s:
    anchor = "    override fun onInterrupt() {\n"
    if anchor not in s:
        raise SystemExit("Guards.kt method insertion point not found")
    s = s.replace(anchor, methods + "\n" + anchor, 1)
base.write_text(s, encoding="utf-8")

assets = app_dir / "src/main/assets/tessdata"
for language in ("ara", "eng"):
    trained = assets / f"{language}.traineddata"
    if not trained.exists() or trained.stat().st_size < 100_000:
        raise SystemExit(f"Missing or invalid OCR model: {trained}")
config = app_dir / "src/main/res/xml/accessibility_service_config.xml"
xml = config.read_text(encoding="utf-8")
if "android:canTakeScreenshot" not in xml:
    xml = xml.replace(
        "<accessibility-service",
        '<accessibility-service\n    android:canTakeScreenshot="true"',
        1,
    )
    config.write_text(xml, encoding="utf-8")
print("Arabic/English offline OCR keyword guard applied.")
