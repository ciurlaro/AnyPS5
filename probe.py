import os
import subprocess
import sys
sys.path.insert(0, "tools")
import import_evidence as evidence

head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
link = f"https://github.com/{os.environ['GITHUB_REPOSITORY']}"


def latest(number):
    return max((check["id"], check["conclusion"], check["external_id"], check["output"]["title"], check["output"]["summary"])
               for _, check in evidence.reported(head, number))[1:]


def post(number, build, conclusion):
    evidence.publish_check(head, number, (build, 1), conclusion, link, f"{conclusion} {build}", f"text {build}")


cases = ((1, (20, "failure"), (10, "success"), (20, "failure")), (2, (20, "success"), (10, "failure"), (20, "success")),
         (3, (10, "failure"), (20, "action_required"), (10, "failure")), (4, (10, "failure"), (20, "success"), (20, "success")))
for number, first, second, expected in cases:
    post(number, *first)
    post(number, *second)
    build, conclusion = expected
    result = latest(number)
    print(number, result)
    assert result == (conclusion, f"{number}:{build}:1", f"{conclusion} {build}", f"text {build}")
