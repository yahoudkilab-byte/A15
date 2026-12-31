from pathlib import Path

repo = Path(__file__).resolve().parents[2]
settings = next(repo.rglob("settings.gradle.kts"), None) or next(repo.rglob("settings.gradle"), None)
if settings is None:
    raise SystemExit("Android project not found")
base = settings.parent / "app/src/main/java/com/agon/app"

# Persist the blocked-word list.
p = base / "data/Prefs.kt"
s = p.read_text(encoding="utf-8")
repls = [
    ('    val lastSpinAt: Long = 0,\n', '    val lastSpinAt: Long = 0,\n    val blockedWords: String = "",\n'),
    ('        val LAST_SPIN = longPreferencesKey("last_spin")\n', '        val LAST_SPIN = longPreferencesKey("last_spin")\n        val BLOCKED_WORDS = stringPreferencesKey("blocked_words")\n'),
    ('        lastSpinAt = p[K.LAST_SPIN] ?: 0,\n', '        lastSpinAt = p[K.LAST_SPIN] ?: 0,\n        blockedWords = p[K.BLOCKED_WORDS] ?: "",\n'),
    ('        p[K.LAST_SPIN] = s.lastSpinAt\n', '        p[K.LAST_SPIN] = s.lastSpinAt\n        p[K.BLOCKED_WORDS] = s.blockedWords\n'),
]
for old, new in repls:
    if old not in s:
        raise SystemExit("Prefs insertion point missing: " + old[:40])
    s = s.replace(old, new, 1)
p.write_text(s, encoding="utf-8")

# Removing a saved word costs 10,000 coins. It remains saved if payment fails.
p = base / "viewmodel/SettingsViewModel.kt"
s = p.read_text(encoding="utf-8")
needle = "    // ---------------------------------------------------------------- protection\n"
methods = '''    fun addBlockedWord(raw: String) {
        val word = raw.trim()
        if (word.isBlank()) return
        update { current ->
            val words = current.blockedWords.split("\\n").map { it.trim() }.filter { it.isNotBlank() }
            if (words.any { it.equals(word, ignoreCase = true) }) current
            else current.copy(blockedWords = (words + word).joinToString("\\n"))
        }
    }

    fun removeBlockedWord(word: String) {
        viewModelScope.launch {
            if (!app.economy.debit(10_000L, "KEYWORD_FINE", "Remove saved blocked word",
                    "keyword-remove:${word.lowercase()}:${System.currentTimeMillis()}")) {
                Toaster.say("Not enough coins: 10,000 required")
                return@launch
            }
            app.prefs.update { current ->
                val words = current.blockedWords.split("\\n").map { it.trim() }
                    .filter { it.isNotBlank() && !it.equals(word, ignoreCase = true) }
                current.copy(blockedWords = words.joinToString("\\n"))
            }
            Toaster.say("10,000 coins paid. Word removed.")
        }
    }

'''
if needle not in s:
    raise SystemExit("SettingsViewModel insertion point missing")
s = s.replace(needle, methods + needle, 1)
p.write_text(s, encoding="utf-8")

# Add the management section to Settings.
p = base / "ui/screens/SettingsScreen.kt"
s = p.read_text(encoding="utf-8")
needle = '    var showPermissions by remember { mutableStateOf(false) }\n'
if needle not in s:
    raise SystemExit("SettingsScreen state insertion point missing")
s = s.replace(needle, needle + '    var blockedWordDraft by remember { mutableStateOf("") }\n', 1)
needle = '''        Spacer(Modifier.height(14.dp))
        SectionCard(
            s.t("permissions"),'''
ui = '''        Spacer(Modifier.height(14.dp))
        SectionCard("حظر الكلمات", icon = Icons.Default.Security, initiallyExpanded = true) {
            Text(
                "تتم مراقبة النصوص الظاهرة في التطبيقات. عند اكتشاف كلمة محفوظة، يعود الهاتف إلى Meferes Launcher.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Row(verticalAlignment = Alignment.CenterVertically) {
                OutlinedTextField(
                    value = blockedWordDraft,
                    onValueChange = { blockedWordDraft = it },
                    label = { Text("الكلمة أو العبارة المحظورة") },
                    modifier = Modifier.weight(1f),
                    singleLine = true,
                )
                IconButton(onClick = {
                    vm.addBlockedWord(blockedWordDraft)
                    blockedWordDraft = ""
                }) { Icon(Icons.Default.Add, "حفظ الكلمة") }
            }
            val savedBlockedWords = settings.blockedWords.split("\\n").map { it.trim() }.filter { it.isNotBlank() }
            savedBlockedWords.forEach { word ->
                Row(
                    modifier = Modifier.fillMaxWidth().padding(vertical = 3.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(word, modifier = Modifier.weight(1f), style = MaterialTheme.typography.bodyMedium)
                    TextButton(onClick = { vm.removeBlockedWord(word) }) {
                        Icon(Icons.Default.Delete, null)
                        Text("إزالة (10,000)")
                    }
                }
            }
            Text(
                "بعد حفظ الكلمة، تتطلب إزالتها دفع غرامة 10,000 كوينز. إذا لم يكن الرصيد كافياً تبقى الكلمة محفوظة.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.error,
            )
        }

'''
if needle not in s:
    raise SystemExit("SettingsScreen section insertion point missing")
s = s.replace(needle, ui + needle, 1)
p.write_text(s, encoding="utf-8")

# Detect text changes in other apps and return to the launcher when a keyword appears.
p = base / "service/Guards.kt"
s = p.read_text(encoding="utf-8")
needle = '    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)\n'
if needle not in s:
    raise SystemExit("Accessibility service field insertion point missing")
s = s.replace(needle, needle + '    @Volatile private var lastKeywordActionAt: Long = 0L\n    @Volatile private var lastKeywordSignature: String = ""\n', 1)
old_filter = '''        if (type != AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED &&
            type != AccessibilityEvent.TYPE_WINDOWS_CHANGED
        ) {'''
new_filter = '''        if (type != AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED &&
            type != AccessibilityEvent.TYPE_WINDOWS_CHANGED &&
            type != AccessibilityEvent.TYPE_WINDOW_CONTENT_CHANGED &&
            type != AccessibilityEvent.TYPE_VIEW_TEXT_CHANGED
        ) {'''
if old_filter not in s:
    raise SystemExit("Accessibility event filter not found")
s = s.replace(old_filter, new_filter, 1)
needle = '''        val settings = app.settings.value
        val now = System.currentTimeMillis()
'''
replacement = '''        val settings = app.settings.value
        val blockedWords = settings.blockedWords.split("\\n").map { it.trim() }.filter { it.isNotBlank() }
        if (blockedWords.isNotEmpty()) {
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
        val now = System.currentTimeMillis()
'''
if needle not in s:
    raise SystemExit("Accessibility keyword insertion point missing")
s = s.replace(needle, replacement, 1)
p.write_text(s, encoding="utf-8")

# Ask Android to deliver content-change and text-change events.
p = settings.parent / "app/src/main/res/xml/accessibility_service_config.xml"
s = p.read_text(encoding="utf-8")
old = 'android:accessibilityEventTypes="typeWindowStateChanged|typeWindowsChanged"'
new = 'android:accessibilityEventTypes="typeWindowStateChanged|typeWindowsChanged|typeWindowContentChanged|typeViewTextChanged"'
if old not in s:
    raise SystemExit("Accessibility XML event declaration not found")
p.write_text(s.replace(old, new, 1), encoding="utf-8")
print("Keyword blocking and 10,000-coin removal fine patch applied.")
