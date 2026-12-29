import re
D='core/libs/prx/libSceAgcDriver/'
def edit(p,a,b):
    s=open(p).read(); assert s.count(a)==1,(p,a,s.count(a)); open(p,'w').write(s.replace(a,b))
edit(D+'Graphics/src/ShaderResources.cpp','    if (cacheValid && SameDrawSnapshots(result->snapshots, **target)) {','''    if (std::getenv("DIAG_SETS") != nullptr) {
        std::fprintf(stderr, "DIAG sets target=%d cached=%d valid=%d slot=%d base=%d same=%d snapshots=%zu held=%zu", target != nullptr, target != nullptr && *target != nullptr, cacheValid, slotUse, baseUse, cacheValid && SameDrawSnapshots(result->snapshots, **target), result->snapshots.size(), cacheValid ? (*target)->held.size() : 0u);
        for (std::size_t i = 0; i < result->snapshots.size(); ++i) {
            const auto& now = result->snapshots[i];
            std::fprintf(stderr, " [%zu %llx+%zu handle=%d buffer=%p offset=%llu watched=%d", now.allocation, static_cast<unsigned long long>(now.address), now.bytes, now.handle != VK_NULL_HANDLE, static_cast<const void*>(now.buffer.get()), static_cast<unsigned long long>(now.offset), now.address != 0 && GuestMemory::Watched(now.address, now.bytes));
            if (cacheValid && i < (*target)->held.size()) std::fprintf(stderr, " was buffer=%p offset=%llu", static_cast<const void*>((*target)->held[i].buffer.lock().get()), static_cast<unsigned long long>((*target)->held[i].offset));
            std::fprintf(stderr, "]");
        }
        std::fprintf(stderr, "\\n");
    }
    if (cacheValid && SameDrawSnapshots(result->snapshots, **target)) {''')
edit(D+'tests/execution/DepthPlaneSampling.cpp','        Require(observer.reads == reads, name + ": " + what + " made "','''        std::fprintf(stderr, "DIAG plane %s, %s: watched=%d reads=", name.c_str(), what.c_str(), AgcDriver::GuestMemory::Watched(Address(), TrackedPlaneBytes));
        for (const auto& [at, count] : observer.reads) std::fprintf(stderr, " %llu+%zu", static_cast<unsigned long long>(at / SliceBytes), count / SliceBytes);
        std::fprintf(stderr, "\\n");
        Require(observer.reads == reads, name + ": " + what + " made "''')
