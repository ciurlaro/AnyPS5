p = "core/libs/prx/libSceAgcDriver/tests/Recorder.cpp"
s = open(p).read()
a = "    void* other = allocate(otherBytes);\n    Require(block != nullptr && other != nullptr, \"cannot allocate the untracked comparison blocks\");\n"
assert s.count(a) == 1
open(p, "w").write("#include <sys/mman.h>\n" + s.replace(a, a.replace("allocate(otherBytes)", "::mmap(static_cast<char*>(block) + (std::uint64_t{1} << 32), otherBytes, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0)")))
