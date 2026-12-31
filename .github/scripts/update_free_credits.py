from pathlib import Path

root = Path(".")
settings_file = next(root.rglob("settings.gradle.kts"), None)
if settings_file is None:
    settings_file = next(root.rglob("settings.gradle"), None)
if settings_file is None:
    raise SystemExit("Android project not found")
project = settings_file.parent
base = project / "app/src/main/java/com/agon/app"
prefs_path = base / "data/Prefs.kt"
engine_path = base / "domain/Engine.kt"

prefs = prefs_path.read_text(encoding="utf-8")
prefs = prefs.replace(
    '    val lastSpinAt: Long = 0,\n',
    '    val lastSpinAt: Long = 0,\n'
    '    val usageCreditsGrantedToday: Int = 0,\n'
    '    val usageCreditsDay: Long = 0,\n'
)
prefs = prefs.replace(
    '        val LAST_SPIN = longPreferencesKey("last_spin")\n',
    '        val LAST_SPIN = longPreferencesKey("last_spin")\n'
    '        val USAGE_CREDITS_TODAY = intPreferencesKey("usage_credits_today")\n'
    '        val USAGE_CREDITS_DAY = longPreferencesKey("usage_credits_day")\n'
)
prefs = prefs.replace(
    '        lastSpinAt = p[K.LAST_SPIN] ?: 0,\n',
    '        lastSpinAt = p[K.LAST_SPIN] ?: 0,\n'
    '        usageCreditsGrantedToday = p[K.USAGE_CREDITS_TODAY] ?: 0,\n'
    '        usageCreditsDay = p[K.USAGE_CREDITS_DAY] ?: 0,\n'
)
prefs = prefs.replace(
    '        p[K.LAST_SPIN] = s.lastSpinAt\n',
    '        p[K.LAST_SPIN] = s.lastSpinAt\n'
    '        p[K.USAGE_CREDITS_TODAY] = s.usageCreditsGrantedToday\n'
    '        p[K.USAGE_CREDITS_DAY] = s.usageCreditsDay\n'
)
needle = '    private fun read(p: Preferences): Settings = Settings(\n'
method = '''    /** Grants free app-use minutes, with a shared daily cap of 60. */
    suspend fun grantUsageCredits(requested: Int, now: Long): Int {
        var granted = 0
        context.dataStore.edit { p ->
            val today = TimeUtil.dayKey(now)
            val used = if ((p[K.USAGE_CREDITS_DAY] ?: 0L) == today) {
                p[K.USAGE_CREDITS_TODAY] ?: 0
            } else 0
            granted = requested.coerceAtLeast(0).coerceAtMost((60 - used).coerceAtLeast(0))
            p[K.USAGE_CREDITS_DAY] = today
            p[K.USAGE_CREDITS_TODAY] = used + granted
        }
        return granted
    }

'''
if method.strip() not in prefs:
    prefs = prefs.replace(needle, method + needle)
prefs_path.write_text(prefs, encoding="utf-8")

engine = engine_path.read_text(encoding="utf-8")
old_screen = '''                if (rt.screenOffCreditsSession < 30) {
                    rt = rt.copy(
                        usageCredits = rt.usageCredits + 1.0,
                        screenOffCreditsSession = rt.screenOffCreditsSession + 1,
                    )
                }'''
new_screen = '''                val granted = prefs.grantUsageCredits(1, now)
                if (granted > 0) {
                    rt = rt.copy(
                        usageCredits = rt.usageCredits + granted.toDouble(),
                        screenOffCreditsSession = rt.screenOffCreditsSession + granted,
                    )
                }'''
if old_screen not in engine:
    raise SystemExit("Screen-off credit block not found; refusing partial patch")
engine = engine.replace(old_screen, new_screen, 1)
engine = engine.replace(
    'if (rt.breakActive && now >= rt.breakEndAt) rt = completeBreak(rt)',
    'if (rt.breakActive && now >= rt.breakEndAt) rt = completeBreak(rt, now)',
    1
)
old_break = '''    private fun completeBreak(rt: RuntimeEntity): RuntimeEntity {
        val minutes = if (rt.breakMinutes > 0) rt.breakMinutes else BREAK_MINUTES
        val granted = 2 * minutes
        notify(tr("break_done_title"), tr("break_done_msg", "n" to granted))
        return rt.copy(
            breakActive = false,
            breakCredited = true,
            usageCredits = rt.usageCredits + granted.toDouble(),'''
new_break = '''    private suspend fun completeBreak(rt: RuntimeEntity, now: Long): RuntimeEntity {
        // A fully completed break grants 30 minutes, subject to the shared 60-minute daily cap.
        val granted = prefs.grantUsageCredits(30, now)
        notify(tr("break_done_title"), tr("break_done_msg", "n" to granted))
        return rt.copy(
            breakActive = false,
            breakCredited = true,
            usageCredits = rt.usageCredits + granted.toDouble(),'''
if old_break not in engine:
    raise SystemExit("Break reward block not found; refusing partial patch")
engine = engine.replace(old_break, new_break, 1)
engine_path.write_text(engine, encoding="utf-8")
print("Applied daily free-credit cap and fixed 30-minute break reward.")
