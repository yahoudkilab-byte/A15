from pathlib import Path

root = Path(".")
settings_file = next(root.rglob("settings.gradle.kts"), None)
if settings_file is None:
    settings_file = next(root.rglob("settings.gradle"), None)
if settings_file is None:
    raise SystemExit("Android project not found")
base = settings_file.parent / "app/src/main/java/com/agon/app"

settings_path = base / "ui/screens/SettingsScreen.kt"
settings = settings_path.read_text(encoding="utf-8")
start = '        Spacer(Modifier.height(14.dp))\n        SectionCard(s.t("spin_settings"), icon = Icons.Default.Tune, initiallyExpanded = true) {'
i = settings.find(start)
if i < 0:
    raise SystemExit("Spin Win settings section not found")
end_marker = '\n\n        Spacer(Modifier.height(14.dp))\n        SectionCard(s.t("diagnostics")'
j = settings.find(end_marker, i)
if j < 0:
    raise SystemExit("Diagnostics section after Spin Win settings not found")
settings = settings[:i] + settings[j+2:]
settings_path.write_text(settings, encoding="utf-8")

main_vm_path = base / "viewmodel/MainViewModel.kt"
main_vm = main_vm_path.read_text(encoding="utf-8")
old = '            if (s.spinDailyLimit > 0 && spinsToday >= s.spinDailyLimit) {'
new = '            if (spinsToday >= 1) {'
if old not in main_vm:
    raise SystemExit("Spin limit enforcement condition not found")
main_vm = main_vm.replace(old, new, 1)
main_vm_path.write_text(main_vm, encoding="utf-8")

spin_path = base / "ui/screens/SpinScreen.kt"
spin = spin_path.read_text(encoding="utf-8")
old = '''        if (settings.spinDailyLimit > 0) {
            Text(
                s.t("spins_today", "n" to settings.spinsToday, "m" to settings.spinDailyLimit),'''
new = '''        run {
            Text(
                s.t("spins_today", "n" to settings.spinsToday.coerceAtMost(1), "m" to 1),'''
if old not in spin:
    raise SystemExit("Spin count display block not found")
spin = spin.replace(old, new, 1)
spin_path.write_text(spin, encoding="utf-8")

print("Removed Spin Win settings control and enforced one spin per calendar day.")
