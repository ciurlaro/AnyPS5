import sys
F = "core/libs/prx/libSceFios2/src/"
FAULTS = {
    "ignored": (F + "PathOperations.cpp", "work(Fios::ResolveOverlay(target, intent), completion);", "work(intent == ReadIntent ? target : Fios::ResolveOverlay(target, intent), completion);"),
    "remembered": (F + "Control.cpp", "    auto target = OverlayTarget(path, flag);\n    if (!target) return path;\n", "    static std::mutex mutex;\n    static std::vector<std::pair<std::string, std::optional<std::string>>> known;\n    const std::lock_guard lock(mutex);\n    const std::string key = path + std::to_string(flag) + std::to_string(OverlaySnapshot()->size());\n    std::optional<std::string> target;\n    bool found = false;\n    for (const auto& entry : known) if (entry.first == key) { target = entry.second; found = true; }\n    if (!found) known.emplace_back(key, target = OverlayTarget(path, flag));\n    if (!target) return path;\n"),
}
path, old, new = FAULTS[sys.argv[1]]
text = open(path, encoding="utf-8", newline="").read().replace("\r\n", "\n")
assert text.count(old) == 1
open(path, "w", encoding="utf-8", newline="\n").write(text.replace(old, new))
