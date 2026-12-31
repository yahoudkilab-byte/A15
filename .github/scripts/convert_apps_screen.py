from pathlib import Path
repo = Path(__file__).resolve().parents[2]
settings_file = next(repo.rglob("settings.gradle.kts"), None)
if settings_file is None:
    settings_file = next(repo.rglob("settings.gradle"), None)
if settings_file is None:
    raise SystemExit("Could not locate extracted Android project")
root = settings_file.parent
src = root / "app/src/main/java/com/agon/app/ui/screens/AppsScreen.kt"
strings = root / "app/src/main/java/com/agon/app/i18n/Strings.kt"
s = src.read_text(encoding="utf-8")

def replace_once(old, new, label):
    global s
    if old not in s:
        raise SystemExit(f"Could not find expected AppsScreen block: {label}")
    s = s.replace(old, new, 1)

replace_once("import androidx.compose.foundation.clickable\n", "import androidx.compose.foundation.clickable\nimport androidx.compose.foundation.combinedClickable\n", "combinedClickable")
replace_once("import androidx.compose.material.icons.filled.Add\n", "import androidx.compose.material.icons.filled.Add\nimport androidx.compose.material.icons.filled.ArrowBack\n", "arrow back")
replace_once("import androidx.compose.material.icons.filled.CreateNewFolder\n", "import androidx.compose.material.icons.filled.CreateNewFolder\nimport androidx.compose.material.icons.filled.Delete\n", "delete")
replace_once("import com.agon.app.ui.components.AppWheel\n", "", "wheel import")
replace_once("    val centerRadius = if (folder == null) 56.dp else 74.dp\n", "", "wheel radius")

replace_once('''            FilledTonalIconButton(onClick = {
                showHidden = true
                hiddenUnlocked = false
                hiddenPw = ""
                hiddenError = null
            }) {
                Icon(Icons.Default.VisibilityOff, s.t("hidden_apps"))
            }
''', '''            FilledTonalIconButton(onClick = {
                newFolderName = ""
                newFolderPw = ""
                askNewFolder = true
            }) {
                Icon(Icons.Default.CreateNewFolder, s.t("add_folder"))
            }
            Spacer(Modifier.width(6.dp))
            FilledTonalIconButton(onClick = {
                showHidden = true
                hiddenUnlocked = false
                hiddenPw = ""
                hiddenError = null
            }) {
                Icon(Icons.Default.VisibilityOff, s.t("hidden_apps"))
            }
''', "toolbar")

start = s.index("        if (folder != null) {\n            Row(", s.index("fun AppsScreen"))
end = s.index("\n    if (askNewFolder) {", start)
replacement = '''        if (folder != null) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                modifier = Modifier.fillMaxWidth().padding(top = 8.dp, bottom = 4.dp),
            ) {
                IconButton(onClick = {
                    vm.openFolderId.value = null
                    vm.unlockedFolders.value = vm.unlockedFolders.value - folder.id
                }) { Icon(Icons.Default.ArrowBack, s.t("close")) }
                Text(folder.name, style = MaterialTheme.typography.titleMedium,
                    maxLines = 1, overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f))
                IconButton(onClick = {
                    pwError = null
                    if (folder.locked) askUnlock = true else askLock = true
                }) {
                    Icon(if (folder.locked) Icons.Default.LockOpen else Icons.Default.Lock,
                        if (folder.locked) s.t("unlock") else s.t("lock"))
                }
                IconButton(onClick = { askAddApps = true }) { Icon(Icons.Default.Add, s.t("add_apps")) }
                IconButton(onClick = { askRename = true }) { Icon(Icons.Default.Edit, s.t("rename")) }
                IconButton(onClick = { vm.deleteFolder(folder) }) { Icon(Icons.Default.Delete, s.t("delete")) }
            }
        }

        LazyColumn(
            modifier = Modifier.weight(1f).fillMaxWidth(),
            verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            if (folder == null) {
                val folderItems = wheelItems.filter { it.folderId != null }
                val appItems = wheelItems.filter { it.packageName != null }
                if (folderItems.isNotEmpty()) {
                    item {
                        Text(s.t("folders"), style = MaterialTheme.typography.titleSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.padding(start = 8.dp, top = 8.dp, bottom = 2.dp))
                    }
                    items(folderItems, key = { "folder-" + it.folderId }) { item ->
                        Row(
                            modifier = Modifier.fillMaxWidth()
                                .clip(RoundedCornerShape(14.dp))
                                .background(MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.55f))
                                .clickable { vm.folderById(item.folderId)?.let { openFolder(it) } }
                                .padding(horizontal = 14.dp, vertical = 12.dp),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Icon(Icons.Default.CreateNewFolder, null,
                                tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(30.dp))
                            Spacer(Modifier.width(12.dp))
                            Text(item.label, modifier = Modifier.weight(1f),
                                style = MaterialTheme.typography.bodyLarge, maxLines = 1,
                                overflow = TextOverflow.Ellipsis)
                            if (item.locked) Icon(Icons.Default.Lock, s.t("lock"),
                                tint = MaterialTheme.colorScheme.error)
                        }
                    }
                }
                if (appItems.isNotEmpty()) {
                    item {
                        Text(s.t("all_apps"), style = MaterialTheme.typography.titleSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.padding(start = 8.dp, top = 10.dp, bottom = 2.dp))
                    }
                    items(appItems, key = { it.packageName!! }) { item ->
                        AppListRow(item = item, iconSize = iconSize,
                            onClick = { vm.launch(item.packageName!!) },
                            onLongClick = { optionItem = item })
                    }
                }
            } else {
                if (wheelItems.isEmpty()) {
                    item { Text(s.t("no_apps"), modifier = Modifier.fillMaxWidth().padding(24.dp),
                        textAlign = TextAlign.Center, color = MaterialTheme.colorScheme.onSurfaceVariant) }
                } else {
                    items(wheelItems.filter { it.packageName != null }, key = { it.packageName!! }) { item ->
                        AppListRow(item = item, iconSize = iconSize,
                            onClick = { vm.launch(item.packageName!!) },
                            onLongClick = { optionItem = item })
                    }
                }
            }
            if (loading && wheelItems.isEmpty()) {
                item { Box(Modifier.fillMaxWidth().padding(24.dp), contentAlignment = Alignment.Center) {
                    CircularProgressIndicator()
                } }
            }
        }
    }
'''
s = s[:start] + replacement + s[end:]

replace_once("val items by vm.wheelItems.collectAsState()", "val wheelItems by vm.wheelItems.collectAsState()", "wheel state rename")
s = s.replace("items.filter { it.folderId != null }", "wheelItems.filter { it.folderId != null }")
s = s.replace("items.filter { it.packageName != null }", "wheelItems.filter { it.packageName != null }")
s = s.replace("if (items.isEmpty())", "if (wheelItems.isEmpty())")
s = s.replace("items(items.filter { it.packageName != null }", "items(wheelItems.filter { it.packageName != null }")
s = s.replace("if (loading && items.isEmpty())", "if (loading && wheelItems.isEmpty())")

helper = '''@Composable
private fun AppListRow(
    item: WheelItem,
    iconSize: androidx.compose.ui.unit.Dp,
    onClick: () -> Unit,
    onLongClick: () -> Unit,
) {
    Row(
        modifier = Modifier.fillMaxWidth()
            .clip(RoundedCornerShape(14.dp))
            .combinedClickable(onClick = onClick, onLongClick = onLongClick)
            .padding(horizontal = 12.dp, vertical = 9.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (item.icon != null) {
            Image(bitmap = item.icon, contentDescription = item.label,
                modifier = Modifier.size(iconSize).clip(RoundedCornerShape(11.dp)))
        } else {
            Box(Modifier.size(iconSize).clip(RoundedCornerShape(11.dp))
                .background(MaterialTheme.colorScheme.surfaceVariant), contentAlignment = Alignment.Center) {
                Text(item.label.take(1), style = MaterialTheme.typography.titleMedium)
            }
        }
        Spacer(Modifier.width(12.dp))
        Text(item.label, modifier = Modifier.weight(1f), maxLines = 1,
            overflow = TextOverflow.Ellipsis, style = MaterialTheme.typography.bodyLarge)
    }
}

'''
marker = "@Composable\nprivate fun MiniOption"
if marker not in s:
    raise SystemExit("Could not find MiniOption marker")
s = s.replace(marker, helper, 1)
# Remove the old wheel-only MiniOption composable, including its parameter tail.
mini = s.find("\\n(icon: ImageVector")
if mini >= 0:
    s = s[:mini] + "\\n"
src.write_text(s, encoding="utf-8")

t = strings.read_text(encoding="utf-8")
if '"folders" to "Folders"' not in t:
    t = t.replace('"all_apps" to "All Apps",', '"all_apps" to "All Apps",\n        "folders" to "Folders",', 1)
if '"folders" to "المجلدات"' not in t:
    t = t.replace('"all_apps" to "كل التطبيقات",', '"all_apps" to "كل التطبيقات",\n        "folders" to "المجلدات",', 1)
strings.write_text(t, encoding="utf-8")
print("Apps screen converted to a standard app list with folders, search, and Hidden Apps.")
