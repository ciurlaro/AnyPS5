#include "prx/libc/include/general/VabiMacros.hpp"
#include <cinttypes>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <exception>
#include <filesystem>
#include <functional>
#include <string>
#include <vector>
class FileStream; struct GuestTm;
struct Iov { void* base; std::size_t length; };
struct Entry { std::uint32_t n; std::uint16_t len; std::uint8_t type, nameLength; char name[256]; };
#define F(r, n, ...) r APS5_VABI n##_nid_postfix(__VA_ARGS__)
extern "C" {
F(FileStream*, fopen, const char*, const char*); F(int, fclose, FileStream*); F(FileStream*, freopen, const char*, const char*, FileStream*);
F(std::size_t, fread, void*, std::size_t, std::size_t, FileStream*); F(std::size_t, fwrite, const void*, std::size_t, std::size_t, FileStream*);
F(int, fgetc, FileStream*); F(int, fputc, int, FileStream*); F(char*, fgets, char*, int, FileStream*); F(int, fputs, const char*, FileStream*); F(int, ungetc, int, FileStream*);
F(int, fseek, FileStream*, std::int64_t, int); F(std::int64_t, ftell, FileStream*); F(void, rewind, FileStream*); F(int, fflush, FileStream*); F(int, feof, FileStream*); F(int, ferror, FileStream*); F(void, clearerr, FileStream*);
F(int, fpurge, FileStream*); F(int, setvbuf, FileStream*, char*, int, std::size_t); F(int, fgetpos, FileStream*, std::int64_t*); F(int, fsetpos, FileStream*, const std::int64_t*); F(std::int64_t, getline, char**, std::size_t*, FileStream*); F(void, free, void*);
F(int, fprintf, FileStream*, const char*, ...); F(int, fscanf, FileStream*, const char*, ...); F(int, snprintf, char*, std::size_t, const char*, ...); F(int, sscanf, const char*, const char*, ...); F(int, swprintf, char16_t*, std::size_t, const char16_t*, ...);
F(std::int32_t, fgetwc, FileStream*); F(int, fputwc, char16_t, FileStream*); F(std::int32_t, ungetwc, std::int32_t, FileStream*);
F(double, strtod, const char*, char**); F(float, strtof, const char*, char**); F(long double, strtold, const char*, char**); F(std::int64_t, strtol, const char*, char**, int); F(std::uint64_t, strtoul, const char*, char**, int);
F(std::size_t, strftime, char*, std::size_t, const char*, const GuestTm*); F(GuestTm*, gmtime_r, const std::int64_t*, GuestTm*); F(std::int64_t, timegm, GuestTm*); F(std::int64_t, mktime, GuestTm*); F(GuestTm*, localtime_r, const std::int64_t*, GuestTm*); F(char*, asctime, const GuestTm*);
F(int*, __error, void);
F(int, open, const char*, int, int); F(int, close, int); F(std::int64_t, read, int, void*, std::uint64_t); F(std::int64_t, write, int, const char*, std::int64_t); F(std::int64_t, lseek, int, std::int64_t, int);
F(std::int64_t, pread, int, void*, std::size_t, std::int64_t); F(std::int64_t, pwrite_nid_disambig1, int, const void*, std::size_t, std::int64_t); F(std::int64_t, readv, int, const Iov*, int); F(std::int64_t, writev, int, const Iov*, int);
F(int, ftruncate, int, std::int64_t); F(int, truncate, const char*, std::int64_t); F(int, dup, int); F(int, dup2, int, int); F(int, fcntl, int, int, ...); F(std::int64_t, fstat_nid_disambig1, int, void*); F(int, stat, const char*, void*); F(int, lstat, const char*, void*);
F(int, unlink, const char*); F(int, rename, const char*, const char*); F(int, remove, const char*); F(int, mkdir, const char*, std::uint16_t); F(int, rmdir, const char*); F(int, access, const char*, int); F(int, chmod, const char*, int); F(int, fsync, int);
F(void*, opendir, const char*); F(Entry*, readdir, void*); F(int, closedir, void*);
}
static std::uint64_t state; static std::uint64_t R() { state ^= state << 13; state ^= state >> 7; state ^= state << 17; return state * 2685821657736338717ull; }
static unsigned N(unsigned n) { return static_cast<unsigned>((R() >> 33) % n); }
static void Seed(std::uint64_t n) { state = n * 0x9E3779B97F4A7C15ull + 0x1234567; for (int i = 0; i < 4; ++i) R(); }
static std::string line; static int& E() { return *__error_nid_postfix(); }
static void Out(const char* f, ...) { char b[1200]; va_list a; va_start(a, f); std::vsnprintf(b, sizeof b, f, a); va_end(a); for (char* p = b; *p; ++p) { if (*p == '\n') line += "\\n"; else if (*p == '\r') line += "\\r"; else if (static_cast<unsigned char>(*p) < 32 || static_cast<unsigned char>(*p) > 126) { char h[8]; std::snprintf(h, 8, "\\x%02x", static_cast<unsigned char>(*p)); line += h; } else line += *p; } }
static std::string Hex(const void* p, std::size_t n) { std::string s; char h[4]; for (std::size_t i = 0; i < n; ++i) { std::snprintf(h, 4, "%02x", static_cast<const unsigned char*>(p)[i]); s += h; } return s; }
static void End(const char* tag, int n) { std::printf("@%s %d %s\n", tag, n, line.c_str()); line.clear(); }
static void Guard(const std::function<void()>& f) { try { f(); } catch (const std::exception& e) { Out("THROW(%.80s)", e.what()); } catch (...) { Out("THROW"); } }
static std::string Slurp(const char* p) { std::FILE* f = std::fopen(p, "rb"); if (!f) return "-"; std::string s; int c; while ((c = std::fgetc(f)) != EOF) s += static_cast<char>(c); std::fclose(f); return s; }
static std::string Text(unsigned n) { static const char set[] = "abcXYZ 0123456789\n\n\r\t-+.\x1a\xc3\xa9"; std::string s; for (unsigned i = 0; i < n; ++i) s += set[N(sizeof set - 1)]; return s; }
static void Stdio(int id, bool strict) {
    Seed(id * 2 + strict); const char* path = "xf.tmp"; { std::FILE* f = std::fopen(path, "wb"); const unsigned sizes[] = {0, 3, 20, 200, 4095, 4097, 9000}; std::string s = Text(sizes[N(7)]); std::fwrite(s.data(), 1, s.size(), f); std::fclose(f); }
    static const char* modes[] = {"r", "rb", "w", "wb", "a", "ab", "r+", "r+b", "w+", "w+b", "a+", "a+b", "rb+"}; const char* mode = modes[N(13)];
    E() = 0; FileStream* f = fopen_nid_postfix(path, mode); Out("%s;", mode); if (!f) { Out("null e%d", E()); End("stdio", id); return; }
    static char buffer[3000]; if (N(3) == 0) { int m = N(3); std::size_t z = m == 2 ? 0 : 2 + N(2990); Out("setvbuf %d %zu=%d;", m, z, setvbuf_nid_postfix(f, m == 2 ? nullptr : buffer, m, z)); }
    const bool canRead = mode[0] == 'r' || std::strchr(mode, '+'), canWrite = mode[0] != 'r' || std::strchr(mode, '+'); int last = 0; bool pushed = false; std::int64_t mark = -1; static char b[9000];
    const int count = 4 + N(12);
    for (int i = 0; i < count; ++i) {
        E() = 0; unsigned op = N(20); bool rd = op < 7 || op == 19, wr = op >= 7 && op < 11; if (strict) { if (rd && !canRead) continue; if (wr && !canWrite) continue; if (rd && last == 2) { Out("fflush=%d;", fflush_nid_postfix(f)); } if (wr && last == 1) { std::int64_t p = N(100); Out("fseek=%d;", fseek_nid_postfix(f, p, 0)); pushed = false; } }
        const unsigned sizes[] = {1, 2, 7, 63, 512, 4096, 5000}; unsigned z = sizes[N(7)];
        Guard([&] { switch (op) {
        case 0: case 1: { std::memset(b, 0x5a, sizeof b); unsigned e = 1 + N(4); std::size_t r = fread_nid_postfix(b, e, z / e, f); std::uint32_t h = 0; for (std::size_t k = 0; k < r * e; ++k) h = h * 31 + static_cast<unsigned char>(b[k]); Out("fread %u,%u=%zu#%x", e, z / e, r, h); pushed = false; break; }
        case 2: Out("fgetc=%d", fgetc_nid_postfix(f)); pushed = false; break;
        case 3: case 4: { unsigned m = 2 + N(60); std::memset(b, 0, 80); char* r = fgets_nid_postfix(b, m, f); Out("fgets %u=%d[%s]", m, r != nullptr, r ? b : ""); pushed = false; break; }
        case 5: { if (strict && pushed) break; int c = 'A' + N(26); Out("ungetc %c=%d", c, ungetc_nid_postfix(c, f)); pushed = true; break; }
        case 6: if (strict) Out("fgetc=%d", fgetc_nid_postfix(f)); else if (N(4) == 0) Out("fpurge=%d", fpurge_nid_postfix(f)); else { int m = N(3); std::size_t z = m == 2 ? 0 : 2 + N(2990); Out("setvbuf %d %zu=%d", m, z, setvbuf_nid_postfix(f, N(2) ? nullptr : buffer, m, z)); } pushed = false; break;
        case 7: case 8: { std::string s = Text(z); Out("fwrite %u=%zu", z, fwrite_nid_postfix(s.data(), 1, s.size(), f)); break; }
        case 9: { int c = N(256); Out("fputc %d=%d", c, fputc_nid_postfix(c, f)); break; }
        case 10: if (N(2)) { std::string s = Text(1 + N(30)); Out("fputs=%d", fputs_nid_postfix(s.c_str(), f) >= 0); } else Out("fprintf=%d", fprintf_nid_postfix(f, "%d|%s\n", static_cast<int>(N(9999)), "xy")); break;
        case 11: case 12: { int w = N(3); std::int64_t o = w == 0 ? static_cast<std::int64_t>(N(6000)) - 20 : static_cast<std::int64_t>(N(200)) - 120; Out("fseek %d,%d=%d", static_cast<int>(o), w, fseek_nid_postfix(f, o, w)); pushed = false; break; }
        case 13: case 14: Out("ftell=%d", static_cast<int>(ftell_nid_postfix(f))); break;
        case 15: if (strict && last == 1 && N(2)) break; Out("fflush=%d", fflush_nid_postfix(f)); break;
        case 16: rewind_nid_postfix(f); Out("rewind"); pushed = false; break;
        case 17: if (mark < 0 || N(2)) { int r = fgetpos_nid_postfix(f, &mark); Out("fgetpos=%d,%d", r, static_cast<int>(mark)); } else { Out("fsetpos=%d", fsetpos_nid_postfix(f, &mark)); pushed = false; } break;
        case 18: clearerr_nid_postfix(f); Out("clearerr"); break;
        case 19: { int v = -7; char w[16] = "?"; int r = N(2) ? fscanf_nid_postfix(f, "%d", &v) : fscanf_nid_postfix(f, "%9s", w); Out("fscanf=%d,%d,%s", r, v, w); pushed = false; break; }
        } });
        if (rd) last = 1; else if (wr) last = 2; else if (op == 11 || op == 12 || op == 16 || op == 17) last = 0; else if (op == 15 && last == 2) last = 0;
        Out(" e%d %d%d;", E(), feof_nid_postfix(f) != 0, ferror_nid_postfix(f) != 0);
    }
    E() = 0; Out("ftell=%d;", static_cast<int>(ftell_nid_postfix(f))); Out("fclose=%d;", fclose_nid_postfix(f)); std::string s = Slurp(path); std::uint32_t h = 0; for (unsigned char c : s) h = h * 31 + c; Out("file=%zu#%x", s.size(), h); End(strict ? "stdio" : "loose", id);
}
static std::string Stat(int r, const unsigned char* s) { if (r) return "-"; std::uint16_t mode; std::int64_t size; std::memcpy(&mode, s + 8, 2); std::memcpy(&size, s + 72, 8); char b[80]; if ((mode & 0170000) == 0040000) std::snprintf(b, 80, "dir"); else std::snprintf(b, 80, "m%o,%" PRId64, mode, size); return b; }
static void Files(int id) {
    Seed(id + 77777); std::error_code ec; for (const char* p : {"a", "b", "d", "e", "A"}) { std::filesystem::permissions(p, std::filesystem::perms::owner_all, ec); std::filesystem::remove_all(p, ec); }
    { std::FILE* f = std::fopen("a", "wb"); std::string s = Text(N(3) * 50); std::fwrite(s.data(), 1, s.size(), f); std::fclose(f); std::filesystem::create_directory("d"); }
    static const char* names[] = {"a", "a", "b", "b", "d", "d/x", "e", "no/x", "a/x", "d/.", "d/..", "./a", "d//x", "d/", "a/", "", "e/", "b/"}; int fd[4] = {-1, -1, -1, -1};
    static const int flags[] = {0, 1, 2, 0x202, 0x201, 0x602, 0xa02, 0x20a, 0x209, 0x402, 0x20000, 0x401, 0x8, 0xa, 0x200};
    const int count = 6 + N(14);
    for (int i = 0; i < count; ++i) { const char* p = names[N(18)]; const char* q = names[N(18)]; int k = N(4); unsigned op = N(26); static char b[600]; unsigned z = N(120); std::int64_t o = static_cast<std::int64_t>(N(260)) - 10; static unsigned char st[512]; E() = 0;
        if (op >= 5 && op < 17 && fd[k] < 0) for (int j = 0; j < 4; ++j) if (fd[j] >= 0) k = j;
        Guard([&] { switch (op) {
        case 0: case 1: case 2: case 3: { int fl = flags[N(15)]; if (fd[k] >= 0) { close_nid_postfix(fd[k]); E() = 0; } fd[k] = open_nid_postfix(p, fl, 0666); Out("%d:open %s %x=%d", k, p, fl, fd[k] >= 0); break; }
        case 4: { int r = close_nid_postfix(fd[k]); fd[k] = -1; Out("%d:close=%d", k, r); break; }
        case 5: case 6: { std::memset(b, 0, 200); auto r = read_nid_postfix(fd[k], b, z); if (fd[k] >= 0) { std::memset(st, 0, 512); if (!fstat_nid_disambig1_nid_postfix(fd[k], st) && Stat(0, st) == "dir") { Out("%d:readdir", k); break; } } Out("%d:read %u=%d[%.*s]", k, z, static_cast<int>(r), r > 0 ? static_cast<int>(r) : 0, b); break; }
        case 7: case 8: { std::string s = Text(z); Out("%d:write %u=%d", k, z, static_cast<int>(write_nid_postfix(fd[k], s.data(), z))); break; }
        case 9: case 10: { int w = N(4); Out("%d:lseek %d,%d=%d", k, static_cast<int>(o), w, static_cast<int>(lseek_nid_postfix(fd[k], o, w))); break; }
        case 11: { std::memset(b, 0, 200); auto r = pread_nid_postfix(fd[k], b, z, o); Out("%d:pread %u,%d=%d[%.*s]", k, z, static_cast<int>(o), static_cast<int>(r), r > 0 ? static_cast<int>(r) : 0, b); break; }
        case 12: { std::string s = Text(z); Out("%d:pwrite %u,%d=%d", k, z, static_cast<int>(o), static_cast<int>(pwrite_nid_disambig1_nid_postfix(fd[k], s.data(), z, o))); break; }
        case 13: Out("%d:ftruncate %d=%d", k, static_cast<int>(o), ftruncate_nid_postfix(fd[k], o)); break;
        case 14: { std::memset(st, 0, 512); int r = (int)fstat_nid_disambig1_nid_postfix(fd[k], st); Out("%d:fstat=%d %s", k, r, Stat(r, st).c_str()); break; }
        case 15: { Iov v[3] = {{b, z / 3}, {b + 200, 0}, {b + 300, z}}; if (N(2)) { std::string s = Text(500); std::memcpy(b, s.data(), 500); Out("%d:writev=%d", k, static_cast<int>(writev_nid_postfix(fd[k], v, 3))); } else { std::memset(b, 0, 600); auto r = readv_nid_postfix(fd[k], v, 3); Out("%d:readv=%d#%s", k, static_cast<int>(r), Hex(b + 300, 6).c_str()); } break; }
        case 16: { int j = N(4); if (j == k || fd[k] < 0) { Out("skip"); break; } if (fd[j] >= 0) { int r = dup2_nid_postfix(fd[k], fd[j]); Out("dup2 %d->%d=%d", k, j, r == fd[j]); } else { fd[j] = dup_nid_postfix(fd[k]); Out("dup %d->%d=%d", k, j, fd[j] >= 0); } if (fd[j] >= 0) Out(" fl%x", fcntl_nid_postfix(fd[j], 3, 0)); break; }
        case 17: Out("unlink %s=%d", p, unlink_nid_postfix(p)); break;
        case 18: case 19: Out("rename %s>%s=%d", p, q, rename_nid_postfix(p, q)); break;
        case 20: Out("mkdir %s=%d", p, mkdir_nid_postfix(p, 0777)); break;
        case 21: Out("rmdir %s=%d", p, rmdir_nid_postfix(p)); break;
        case 22: { std::memset(st, 0, 512); int r = N(2) ? stat_nid_postfix(p, st) : lstat_nid_postfix(p, st); Out("stat %s=%d %s", p, r, Stat(r, st).c_str()); break; }
        case 23: Out("truncate %s,%d=%d", p, static_cast<int>(o), truncate_nid_postfix(p, o)); break;
        case 24: Out("access %s=%d", p, access_nid_postfix(p, N(2) ? 0 : 4)); break;
        case 25: Out("remove %s=%d", p, remove_nid_postfix(p)); break;
        } }); Out(" e%d;", E()); }
    for (int k = 0; k < 4; ++k) if (fd[k] >= 0) close_nid_postfix(fd[k]);
    for (const char* p : {"a", "b", "d", "d/x", "e"}) { auto s = std::filesystem::symlink_status(p, ec); if (std::filesystem::is_directory(s)) Out("%s:dir ", p); else if (std::filesystem::exists(s)) { std::string t = Slurp(p); std::uint32_t h = 0; for (unsigned char c : t) h = h * 31 + c; Out("%s:%zu#%x ", p, t.size(), h); } }
    End("files", id);
}
static double Real() { switch (N(6)) { case 0: { std::uint64_t v = R(); double d; std::memcpy(&d, &v, 8); return d; } case 1: return static_cast<double>(N(2000)) / 8 - 100; case 2: return std::ldexp(static_cast<double>(R() >> 12), -static_cast<int>(N(90))); case 3: return static_cast<double>(N(1000)) / 1000; case 4: { const double s[] = {0.0, -0.0, INFINITY, -INFINITY, NAN, 9.5, 0.5, 1.5, 2.5, 1e21, 999999.5, 0.0001, 1e-5, 5e-324, 1.7976931348623157e308}; return s[N(15)]; } default: return static_cast<double>(static_cast<std::int64_t>(R() >> N(63))) * (N(2) ? 1 : -1); } }
static void Format(int id) {
    Seed(id + 555555);
    for (int i = 0; i < 12; ++i) { std::string f = "%"; const char* fl = "-+ #0"; for (int k = 0; k < 5; ++k) if (N(4) == 0) f += fl[k]; if (N(2)) f += std::to_string(N(30)); if (N(2)) f += "." + (N(5) ? std::to_string(N(25)) : std::string()); char b[1500] = {}, h[1500] = {}; int r = 0, q = 0; bool ref = true;
        Guard([&] { switch (N(8)) {
        case 0: case 1: case 2: { double v = Real(); f += "eEfFgGaA"[N(8)]; r = snprintf_nid_postfix(b, sizeof b, f.c_str(), v); q = std::snprintf(h, sizeof h, f.c_str(), v); Out("%s(%a)", f.c_str(), v); if (std::isnan(v) || f.back() == 'a' || f.back() == 'A') ref = false; break; }
        case 3: { long double v = static_cast<long double>(Real()) / 3; f += 'L'; f += "eEfFgG"[N(6)]; r = snprintf_nid_postfix(b, sizeof b, f.c_str(), v); q = std::snprintf(h, sizeof h, f.c_str(), v); if (std::isnan(v)) ref = false; Out("%s", f.c_str()); break; }
        case 4: { long long v = static_cast<long long>(R() >> N(64)); if (N(2)) v = -v; const char* m[] = {"hh", "h", "", "ll", "j", "z"}; int s = N(6); f += m[s]; f += "diuxXo"[N(6)]; r = snprintf_nid_postfix(b, sizeof b, f.c_str(), v); q = std::snprintf(h, sizeof h, f.c_str(), v); Out("%s(%lld)", f.c_str(), v); break; }
        case 5: { std::string s = Text(N(12)); f += 's'; r = snprintf_nid_postfix(b, sizeof b, f.c_str(), s.c_str()); Out("%s", f.c_str()); q = std::snprintf(h, sizeof h, f.c_str(), s.c_str()); break; }
        case 6: { double v = Real(); std::u16string w(f.begin(), f.end()); char c = "efgEG"[N(5)]; w += static_cast<char16_t>(c); f += c; char16_t o[1500] = {}; r = swprintf_nid_postfix(o, 1500, w.c_str(), v); for (int k = 0; k < 1499 && o[k]; ++k) b[k] = static_cast<char>(o[k]); q = std::snprintf(h, sizeof h, f.c_str(), v); if (std::isnan(v)) ref = false; Out("w%s(%a)", f.c_str(), v); break; }
        default: { int w = static_cast<int>(N(60)) - 30, p = static_cast<int>(N(12)) - 3; double v = Real(); unsigned cut = 1 + N(20); r = snprintf_nid_postfix(b, cut, "%*.*f", w, p, v); q = std::snprintf(h, cut, "%*.*f", w, p, v); Out("%%*.*f %d %d (%a) cut%u", w, p, v, cut); if (std::isnan(v)) ref = false; break; } } });
        Out("=%d[%.300s]", r, b);
#ifdef __linux__
        if (ref && (r != q || std::strcmp(b, h))) Out(" !REF %d[%.300s]", q, h);
#endif
        Out(";"); }
    End("format", id);
}
static std::string Number() { std::string s; const char* lead[] = {"", "", "", " ", "\t\n", "+", "-", "- ", "+-"}; s += lead[N(9)]; switch (N(9)) { case 0: s += "0x"; for (unsigned k = N(20); k; --k) s += "0123456789abcdefABCDEF."[N(23)]; if (N(2)) { s += 'p'; s += "+- "[N(3)]; s += std::to_string(N(1200)); } break; case 1: { const char* w[] = {"inf", "INFINITY", "nan", "NaN(12ab)", "infin", "nan(", "na", "0x", "0x.p1", ".", "e5", ".e1", "0b11", "1e", "1e+", "0e999999999", "1e99999999999999999999"}; s += w[N(17)]; break; } case 2: for (unsigned k = 1 + N(45); k; --k) s += static_cast<char>('0' + N(10)); break; default: for (unsigned k = N(25); k; --k) s += static_cast<char>('0' + N(10)); if (N(3)) { s += '.'; for (unsigned k = N(25); k; --k) s += static_cast<char>('0' + N(10)); } if (N(2)) { s += "eE"[N(2)]; s += std::to_string(static_cast<int>(N(660)) - 330); } } if (N(4) == 0) s += "xyz e1,"[N(7)]; return s; }
static void Parse(int id) {
    Seed(id + 888888);
    for (int i = 0; i < 10; ++i) { std::string s = Number(); Out("'%s'", s.c_str()); Guard([&] { char *e = nullptr, *g = nullptr; E() = 0; double d = strtod_nid_postfix(s.c_str(), &e); Out(" d%a,%d,e%d", d, static_cast<int>(e - s.c_str()), E());
#ifdef __linux__
        double hd = std::strtod(s.c_str(), &g); if ((std::memcmp(&hd, &d, 8) && !(std::isnan(d) && std::isnan(hd))) || g != e) Out(" !REF d%a,%d", hd, static_cast<int>(g - s.c_str()));
#endif
        E() = 0; float f = strtof_nid_postfix(s.c_str(), &e); Out(" f%a,%d,e%d", static_cast<double>(f), static_cast<int>(e - s.c_str()), E());
#ifdef __linux__
        float hf = std::strtof(s.c_str(), &g); if ((std::memcmp(&hf, &f, 4) && !(std::isnan(f) && std::isnan(hf))) || g != e) Out(" !REF f%a,%d", static_cast<double>(hf), static_cast<int>(g - s.c_str()));
#endif
        E() = 0; long double l = strtold_nid_postfix(s.c_str(), &e); Out(" l%s,%d,e%d", std::isnan(l) ? "nan" : Hex(&l, 10).c_str(), static_cast<int>(e - s.c_str()), E());
#ifdef __linux__
        long double hl = std::strtold(s.c_str(), &g); if ((std::memcmp(&hl, &l, 10) && !(std::isnan(l) && std::isnan(hl))) || g != e) Out(" !REF l%s,%d", Hex(&hl, 10).c_str(), static_cast<int>(g - s.c_str()));
#endif
        const int bases[] = {0, 10, 16, 8, 2, 36, 7}; int base = bases[N(7)]; E() = 0; auto v = strtol_nid_postfix(s.c_str(), &e, base); Out(" i%d:%" PRId64 ",%d,e%d", base, v, static_cast<int>(e - s.c_str()), E());
        double sd = -7; int si = -7, sn = -7; char sw[20] = "?"; int r = 0; const int which = N(4); if (which == 0) { r = sscanf_nid_postfix(s.c_str(), "%lf%n", &sd, &sn); Out(" lf=%d,%a,%d", r, sd, sn); } else if (which == 1) { r = sscanf_nid_postfix(s.c_str(), "%i%n", &si, &sn); Out(" i=%d,%d,%d", r, si, sn); } else if (which == 2) { r = sscanf_nid_postfix(s.c_str(), "%3d%n%10s", &si, &sn, sw); Out(" 3d=%d,%d,%d,%s", r, si, sn, sw); } else { r = sscanf_nid_postfix(s.c_str(), "%*[ +-]%12[0-9.]%n", sw, &sn); Out(" set=%d,%s,%d", r, sw, sn); } }); Out(";"); }
    End("parse", id);
}
static void Times(int id) {
    Seed(id + 999); for (int i = 0; i < 6; ++i) { std::int64_t t; switch (N(4)) { case 0: t = N(2000000000); break; case 1: t = static_cast<std::int64_t>(R() % 8000000000ull) - 2000000000; break; case 2: t = static_cast<std::int64_t>(R() % 250000000000ull); break; default: t = 951782400 + static_cast<std::int64_t>(N(3)) * 86400 - 1; }
        alignas(8) int tm[32] = {}; char b[400] = {}; Guard([&] { E() = 0; auto* r = gmtime_r_nid_postfix(&t, reinterpret_cast<GuestTm*>(tm)); Out("%" PRId64 "=%d:", t, r != nullptr); if (!r) return; for (int k = 0; k < 9; ++k) Out("%d,", tm[k]); auto* g = reinterpret_cast<GuestTm*>(tm); const char* f[] = {"%a %A %b %B %c %C %d %D", "%e %F %g %G %h %H %I %j %k %l", "%m %M %n %p %r %R %s", "%S %T %u %U %V %w %W %x %X %y %Y", "%+ %v %Ec %Od %EY %%", "%10Y %-d %_d %E %q %"}; int w = N(5); auto n = strftime_nid_postfix(b, sizeof b, f[w], g); Out(" %zu[%s]", n, b); std::memset(b, 0, 40); n = strftime_nid_postfix(b, 1 + N(20), "%F %T", g); Out(" %zu[%.30s]", n, b); if (tm[5] < 8099) Out(" [%s]", asctime_nid_postfix(g)); for (int k = 0; k < 6; ++k) if (N(3) == 0) tm[k] += static_cast<int>(N(200)) - 100; Out(" timegm=%" PRId64, timegm_nid_postfix(g)); for (int k = 0; k < 9; ++k) Out(",%d", tm[k]); tm[8] = 0; Out(" mktime=%" PRId64, mktime_nid_postfix(g)); }); Out(" e%d;", E()); }
    End("times", id);
}
int main(int argc, char** argv) {
    const std::string what = argv[1]; const int from = std::atoi(argv[2]), to = std::atoi(argv[3]); const auto dir = std::filesystem::temp_directory_path() / ("xf-" + what + argv[2]); std::filesystem::create_directories(dir); std::filesystem::current_path(dir);
    for (int i = from; i < to; ++i) { if (what == "stdio") Stdio(i, true); else if (what == "loose") Stdio(i, false); else if (what == "files") Files(i); else if (what == "format") Format(i); else if (what == "parse") Parse(i); else if (what == "times") Times(i); }
    return argc == 0;
}
