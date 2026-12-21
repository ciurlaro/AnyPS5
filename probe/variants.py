import subprocess as sp, sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
root=Path(sys.argv[1]); out=Path(sys.argv[2]); cxx=sys.argv[3]; extra=sys.argv[4:]
src=root/'core/libs/prx/libScePad/src/PadState.cpp'; test=root/'core/libs/prx/libScePad/tests/PadPressExpiry.cpp'
code=src.read_text()
V={'correct':None,
'strict':('now - slot.pressedAt[index] > expiry','now - slot.pressedAt[index] >= expiry'),
'ceil':('slot.readInterval + slot.readInterval / 2','slot.readInterval + (slot.readInterval + 1) / 2'),
'lower':('kLatchExpiry, kLatchExpiryLimit','kLatchExpiry - 1, kLatchExpiryLimit'),
'upper':('kLatchExpiry, kLatchExpiryLimit','kLatchExpiry, kLatchExpiryLimit + 1'),
'reuse':('slot.pressedSinceRead = 0;\n    if (slot.lastReadAt','if (slot.lastReadAt'),
'fixed-below-100ms':('slot.readInterval + slot.readInterval / 2','slot.readInterval < 100000 ? kLatchExpiry : slot.readInterval + slot.readInterval / 2'),
'keep-trigger':('if (slot.pressedSinceRead & 0x200u) data','if (true) data'),
'read-keeps-latch':('auto& slot = slots[port];\n    slot.pressedSinceRead = 0;','auto& slot = slots[port];')}
def go(kv):
    n,e=kv; f=src
    if e:
        assert code.count(e[0])==1,(n,code.count(e[0]))
        f=out/f'{n}.cpp'; f.write_text(code.replace(*e))
    b=out/f'{n}.exe'
    c=sp.run([cxx,'-std=c++20','-O2','-w','-pthread','-I'+str(root/'3rdparty/SDL2/include'),f'-I{root}/core/libs',str(f),str(test),'-o',str(b),*extra],capture_output=True,text=True)
    if c.returncode: return n,'BUILD',c.stderr[-1500:]
    r=sp.run([str(b)],capture_output=True,text=True,timeout=20)
    return n,r.returncode,f"{len(r.stderr.splitlines())} lines; "+(r.stderr.splitlines() or [''])[0]
with ThreadPoolExecutor(3) as p:
    results=list(p.map(go,V.items()))
for r in results: print(*r,flush=True)
bad=[n for n,c,_ in results if (c!=0 if n=='correct' else c!=1)]
print('unexpected:',bad)
sys.exit(bool(bad))
