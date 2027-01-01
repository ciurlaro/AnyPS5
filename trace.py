p = "core/libs/tests/GuestPoll.cpp"
s = open(p).read()
a = "static void Require(bool value) { if (!value) std::abort(); }"
assert s.count(a) == 1
s = s.replace(a, """static const auto traceStart = std::chrono::steady_clock::now();
static void Require(bool value, int line = __builtin_LINE()) {
    if (value) return;
    std::fprintf(stderr, "FAILED line %d after %lld ms\\n", line, static_cast<long long>(std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - traceStart).count()));
    std::fflush(stderr);
    std::abort();
}""")
a = "    TestPipes(listener);\n"
assert s.count(a) == 1
s = s.replace(a, """    if (std::getenv("EARLY_ONLY")) { std::fprintf(stderr, "early part done after %lld ms\\n", static_cast<long long>(std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now() - traceStart).count())); std::_Exit(0); }
""" + a)
a = "    PollsAPipeClosedDuringTheWait();\n"
assert s.count(a) == 1
s = s.replace(a, '    if (std::getenv("FRONT_ONLY")) std::_Exit(0);\n' + a)
open(p, "w").write(s)
