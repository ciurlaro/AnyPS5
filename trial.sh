cd "$1"; engine=$2 commit=$3 out=$4
export XDG_RUNTIME_DIR=/run/user/$(id -u)
python3 tools/linux-job/run.py "$commit" --engine $engine --output "$out"
status=$?
echo "STATUS $engine $status"
cat "$out/summary.json"
grep -hE 'SDL_[A-Z0-9_]+ +\(Wanted|Found (egl|lib|wayland|xkb)' "$out/configure.log" | sed 's/^/CONF /'
python3 -c "import sys,xml.etree.ElementTree as E; [print('NAME', t.get('name'), 'skipped' if t.find('skipped') is not None else t.get('status'), t.get('time')) for t in E.parse(sys.argv[1]).iter('testcase')]" "$out/tests.xml"
for name in tests timeouts-alone; do
  [ -f "$out/$name.xml" ] && python3 -c "import sys,xml.etree.ElementTree as E; [print('--', t.get('name'), t.get('time'), chr(10), (t.findtext('system-out') or '')[-2500:]) for t in E.parse(sys.argv[1]).iter('testcase') if t.find('failure') is not None]" "$out/$name.xml"
done
cat "$out"/skips-*.log
exit $status
