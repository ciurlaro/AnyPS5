import re,sys
p='core/libs/tests/GuestSelectUrgentData.cpp'
s=open(p,encoding='utf-8').read()
old='static void Require(bool value) { if (!value) std::abort(); }'
assert s.count(old)==1
s=s.replace(old,'#define Require(...) do { if (!(__VA_ARGS__)) { std::fprintf(stderr, "FAILED line %d: %s errno %d\\n", __LINE__, #__VA_ARGS__, errno); std::fflush(stderr); std::_Exit(1); } } while (0)').replace('#include <array>','#include <array>\n#include <cerrno>',1)
if sys.argv[1]=='quick':
    for a,b in(('std::chrono::milliseconds(100)','std::chrono::milliseconds(1)'),('brief{0, 50000}','brief{0, 500}')):
        assert s.count(a)==1; s=s.replace(a,b)
open(p,'w',encoding='utf-8').write(s)
