#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <dlfcn.h>
#include <random>
static std::uint64_t Bits(double value) { std::uint64_t bits; std::memcpy(&bits, &value, 8); return bits; }
static bool Same(double a, double b) { return (std::isnan(a) && std::isnan(b)) || Bits(a) == Bits(b); }
int main(int, char** argv) {
    void* library = dlopen(argv[1], RTLD_NOW | RTLD_GLOBAL);
    if (!library) { std::puts(dlerror()); return 2; }
    auto remainder = reinterpret_cast<double (*)(double, double)>(dlsym(library, "remainder_nid_postfix"));
    auto remquo = reinterpret_cast<double (*)(double, double, int*)>(dlsym(library, "remquo_nid_postfix"));
    if (!remainder || !remquo) return 3;
    std::mt19937_64 random(1);
    long cases = 0, wrong = 0;
    auto check = [&](double x, double y) {
        int actual = 0, expected = 0;
        const double r = std::remainder(x, y), q = std::remquo(x, y, &expected);
        const double a = remainder(x, y), b = remquo(x, y, &actual);
        ++cases;
        if (Same(a, r) && Same(b, q) && (std::isnan(q) || ((actual & 7) == (expected & 7)))) return;
        if (wrong++ < 10) std::printf("%a %a: %a %a %d, expected %a %a %d\n", x, y, a, b, actual, r, q, expected);
    };
    const std::uint64_t known[][2] = {{0x55e9c00000000000, 0x39cb180000000000}, {0x43243df0caa9e300, 0x1511400acf935bcb}, {0xc3a4dcdfc9bac846, 0x3fb19dedd5ab31f7}, {0x3fe8532ba0ccb831, 0x00286357056e9911}};
    for (const auto& pair : known) { double x, y; std::memcpy(&x, &pair[0], 8); std::memcpy(&y, &pair[1], 8); check(x, y); }
    for (int i = 0; i < 1000000; ++i) {
        std::uint64_t u = random(), v = random();
        double x, y;
        std::memcpy(&x, &u, 8);
        if (i % 2) v = (v & 0x800fffffffffffffull) | (u & 0x7ff0000000000000ull);
        std::memcpy(&y, &v, 8);
        check(x, y);
    }
    std::printf("%ld cases, %ld wrong\n", cases, wrong);
    return wrong != 0;
}
