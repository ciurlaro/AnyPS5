set -e
cd "$1"; engine=$2 commit=$3 out=$4
export XDG_RUNTIME_DIR=/run/user/$(id -u)
id
printf 'FROM ubuntu:24.04\nRUN apt-get update -qq && apt-get install -y -qq python3 >/dev/null 2>&1 && useradd -m tester\nUSER tester\n' > /tmp/D-$engine
$engine build -q -t t - < /tmp/D-$engine > /dev/null
flags=$(python3 -c "import sys; sys.path.insert(0,'tools/linux-job'); import run; print(*run.device('$engine'))")
echo "flags: $flags"
$engine run --rm --cap-drop ALL --security-opt no-new-privileges --security-opt seccomp=unconfined $flags -v "$PWD/probe-device.py:/p.py:ro" t python3 /p.py
set +e
python3 tools/linux-job/run.py "$commit" --engine $engine --output "$out"
status=$?
echo "STATUS $engine $status"
cat "$out/summary.json"
for name in tests timeouts-alone; do
  [ -f "$out/$name.xml" ] && python3 -c "import sys,xml.etree.ElementTree as E; [print('--', t.get('name'), t.get('time'), chr(10), (t.findtext('system-out') or '')[-2500:]) for t in E.parse(sys.argv[1]).iter('testcase') if t.find('failure') is not None]" "$out/$name.xml"
done
cat "$out"/skips-*.log
exit $status
