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


def raw(number, build, conclusion):
    evidence.api("check-runs", data={"name": evidence.CHECK, "head_sha": head, "external_id": f"{number}:{build}:1",
                                     "details_url": link, "status": "completed", "conclusion": conclusion,
                                     "output": {"title": f"{conclusion} {build}", "summary": f"text {build}"}})


def expect(number, build, conclusion):
    result = latest(number)
    print(number, result)
    assert result == (conclusion, f"{number}:{build}:1", f"{conclusion} {build}", f"text {build}")


real, posts = evidence.api, []


def interleaved(path, *, data=None, pages=False):
    if path == "check-runs":
        posts.append(data["external_id"])
        if len(posts) == 2:
            real(path, data=data | {"external_id": "5:30:1", "conclusion": "failure",
                                    "output": {"title": "failure 30", "summary": "text 30"}})
    return real(path, data=data, pages=pages)


raw(5, 20, "success")
evidence.api = interleaved
post(5, 10, "success")
evidence.api = real
print(posts)
assert posts == ["5:10:1", "5:20:1", "5:30:1"]
expect(5, 30, "failure")

raw(6, 20, "failure")
raw(6, 10, "success")
expect(6, 10, "success")
assert evidence.superseded(head, 6, (10, 1), "success")
evidence.keep_newest_last(head, 6, (10, 1), "success")
expect(6, 20, "failure")
