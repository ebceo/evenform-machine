import json
import contextlib
import datetime as dt
import io
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

os.environ.update(TELEGRAM_BOT_TOKEN="123:SECRETBOT", TELEGRAM_CHAT_ID="42", IG_USER_ID="777888",
                  IG_ACCESS_TOKEN="IGsecrettoken")
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "engine"))
import caption  # noqa: E402
import common  # noqa: E402
import channels  # noqa: E402
import facebook  # noqa: E402
import instagram  # noqa: E402
import health  # noqa: E402
import learn  # noqa: E402
import research  # noqa: E402
import youtube  # noqa: E402
import handoff  # noqa: E402
import queue_next  # noqa: E402
import replies  # noqa: E402
import stats  # noqa: E402
import tick  # noqa: E402
import tiktok  # noqa: E402

GOOD = ("Your sleep needs change with age.\n\nSave this for tonight.\nHow many hours do you get?\n"
        "Comment RESET for the free 7-Day Reset Guide\n\n#a1 #b1 #c1 #d1 #e1")


def at(h, m, day=10):
    return dt.datetime(2027, 1, day, h, m, tzinfo=common.TZ)


class Base(unittest.TestCase):
    def setUp(self):
        self.calls, self.clock, self.updates = [], at(12, 0), []
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        posted = pathlib.Path(self.tmp.name) / "posted.md"
        posted.write_text("")
        self.posted = posted
        self.inbox = {"02": self.sub("02")}

        def tg(method, files=None, **p):
            self.calls.append((method, p))
            return self.updates if method == "getUpdates" else {"message_id": 100 + len(self.calls)}
        self.cfg = dict(common.CFG, publish_enabled=True, post_times=["18:30"])
        for target, name, value in [
                (tick, "tg", tg), (tick, "now", lambda: self.clock), (tick, "CFG", self.cfg),
                (tick, "load_inbox", lambda: self.inbox), (tick, "save_state", lambda s: None),
                (tick, "git_push", lambda *a: self.calls.append(("push", {}))), (tick, "POSTED", posted),
                (tick, "download_asset", lambda *a: None), (tick, "asset_exists", lambda n: False),
                (instagram, "prepare", lambda *a: self.calls.append(("prepare", {})) or ("box1", "resumable")),
                (instagram, "publish", lambda box: self.calls.append(("IG_PUBLISH", {"box": box})) or "m1"),
                (instagram, "ai_label", lambda m: "on"),
                (instagram, "permalink", lambda m: "https://instagram.com/reel/x")]:
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.state = {"tg_offset": 0, "posts": {}}

    def sub(self, pid, rev=1, test=False):
        return {"id": pid, "rev": rev, "title": "T" + pid, "caption": GOOD, "asset": f"{pid}_{rev}.mp4",
                "test": test, "submitted_at": "2027-01-10T10:30:00+01:00"}

    def press(self, data, chat=42):
        self.updates = [{"update_id": 5, "callback_query": {"id": "q", "data": data,
                                                            "message": {"message_id": 1, "chat": {"id": chat}}}}]
        tick.poll(self.state)

    def write(self, text, reply_to=None, chat=42):
        msg = {"text": text, "chat": {"id": chat, "type": "private"}}
        if reply_to:
            msg["reply_to_message"] = {"message_id": reply_to}
        self.updates = [{"update_id": 6, "message": msg}]
        tick.poll(self.state)

    def count(self, name):
        return sum(c[0] == name for c in self.calls)

    def texts(self):
        return "\n".join(c[1].get("text", "") for c in self.calls if c[0] == "sendMessage")


class Flow(Base):
    def test_sent_once_then_published_at_1830(self):
        tick.send_new(self.state)
        tick.send_new(self.state)
        self.assertEqual(self.count("sendVideo"), 1)
        self.press("publish:02:1")
        self.clock = at(18, 29)
        tick.publish_due(self.state)
        self.assertEqual(self.count("IG_PUBLISH"), 0)
        self.clock = at(18, 30)
        tick.publish_due(self.state)
        tick.publish_due(self.state)
        self.assertEqual(self.count("IG_PUBLISH"), 1)
        self.assertIn("instagram.com/reel/x", self.posted.read_text())
        self.assertIn("instagram.com/reel/x", self.texts())
        names = [c[0] for c in self.calls]
        self.assertLess(names.index("push"), names.index("IG_PUBLISH"))

    def test_trial_reaches_instagram_and_is_said_on_telegram(self):
        seen = []
        for trial in (True, False):
            tick.send_one(self.state, f"9{int(trial)}", {"rev": 1, "title": "t", "caption": "c", "asset": "a.mp4", "trial": trial})
            post = self.state["posts"][f"9{int(trial)}"]
            self.assertEqual("TRIAL" in tick.video_caption(post), trial)
            post.update(status="approved", approved_at=at(18, 0).isoformat())
            with mock.patch.object(tick, "next_due", return_value=f"9{int(trial)}"), \
                    mock.patch.object(instagram, "prepare", side_effect=lambda *a: seen.append(a[4]) or ("b", "r")):
                tick.publish_due(self.state)
        self.assertEqual(seen, [True, False])

    def test_not_approved_is_never_published(self):
        tick.send_new(self.state)
        self.clock = at(19, 0)
        tick.publish_due(self.state)
        self.assertEqual(self.count("prepare"), 0)

    def test_dry_run_then_fresh_approval(self):
        self.cfg["publish_enabled"] = False
        tick.send_new(self.state)
        self.press("publish:02:1")
        self.clock = at(18, 31)
        tick.publish_due(self.state)
        self.assertEqual(self.count("prepare") + self.count("IG_PUBLISH"), 0)
        self.cfg["publish_enabled"] = True
        tick.publish_due(self.state)
        self.assertEqual(self.count("IG_PUBLISH"), 0)
        tick.send_new(self.state)
        self.assertEqual(self.state["posts"]["02"]["status"], "pending")

    def test_test_clip_never_published_even_when_live(self):
        self.inbox = {"00": self.sub("00", test=True)}
        tick.send_new(self.state)
        self.press("publish:00:1")
        self.clock = at(18, 31)
        tick.publish_due(self.state)
        self.assertEqual(self.count("prepare") + self.count("IG_PUBLISH"), 0)

    def test_late_approval_waits_for_tomorrow_and_one_a_day(self):
        self.inbox["03"] = self.sub("03")
        tick.send_new(self.state)
        self.press("publish:02:1")
        self.clock = at(20, 0)
        self.press("publish:03:1")
        tick.publish_due(self.state)
        tick.publish_due(self.state)
        self.assertEqual(self.count("IG_PUBLISH"), 1)
        self.clock = at(18, 31, day=11)
        tick.publish_due(self.state)
        self.assertEqual(self.state["posts"]["03"]["status"], "published")

    def test_strangers_and_old_buttons_ignored(self):
        tick.send_new(self.state)
        self.press("publish:02:1", chat=666)
        self.assertEqual(self.state["posts"]["02"]["status"], "pending")
        self.press("publish:02:0")
        self.press("ok:c001")
        self.assertEqual(self.state["posts"]["02"]["status"], "pending")

    def test_edit_caption_by_button_and_by_reply(self):
        tick.send_new(self.state)
        self.press("edit:02:1")
        self.write("The best caption")
        self.assertEqual(self.state["posts"]["02"]["caption"], "The best caption")
        self.assertIn('uses "best"', self.texts())
        self.write("Second #tag", reply_to=self.state["posts"]["02"]["message_id"])
        self.assertEqual(self.state["posts"]["02"]["caption"], "Second #tag")
        self.write("Is this reel approved?", reply_to=self.state["posts"]["02"]["message_id"])
        self.assertEqual(self.state["posts"]["02"]["caption"], "Second #tag")
        self.assertIn("did not change its caption", self.texts())
        self.press("edit:02:1")
        self.write("Third", reply_to=self.state["posts"]["02"]["message_id"])
        self.assertEqual(self.state["posts"]["02"]["caption"], "Third")

    def test_redo_then_new_version(self):
        tick.send_new(self.state)
        self.press("publish:02:1")
        self.press("redo:02:1")
        self.write("darker room")
        self.clock = at(18, 31)
        tick.publish_due(self.state)
        self.assertEqual(self.count("IG_PUBLISH"), 0)
        idea = {"id": "02", "slug": "s", "title": "T", "script": "x"}
        with mock.patch.object(queue_next, "load_state", lambda: self.state), \
                mock.patch.object(queue_next, "load_inbox", lambda: self.inbox), \
                mock.patch.object(queue_next, "ideas", lambda: [idea]), \
                mock.patch.object(queue_next, "CERT", pathlib.Path(__file__)):
            job = queue_next.pick()
        self.assertEqual((job["do"], job["rev"], job["note"]), ("redo", 2, "darker room"))
        self.inbox["02"] = self.sub("02", rev=2)
        tick.send_new(self.state)
        self.assertEqual((self.state["posts"]["02"]["status"], self.count("sendVideo")), ("pending", 2))

    def test_crash_after_posting_does_not_post_twice(self):
        tick.send_new(self.state)
        self.press("publish:02:1")
        self.clock = at(18, 31)

        def boom(box):
            raise RuntimeError("timeout")
        with mock.patch.object(instagram, "publish", boom):
            tick.publish_due(self.state)
        with mock.patch.object(instagram, "status", lambda b: "PUBLISHED"), \
                mock.patch.object(instagram, "find_published", lambda c: "https://instagram.com/reel/y"):
            tick.publish_due(self.state)
        self.assertEqual(self.count("IG_PUBLISH"), 0)
        self.assertEqual(self.state["posts"]["02"]["status"], "published")

    def test_gives_up_after_three_failures(self):
        tick.send_new(self.state)
        self.press("publish:02:1")
        self.clock = at(18, 31)
        with mock.patch.object(instagram, "prepare", side_effect=RuntimeError("no")):
            for _ in range(5):
                tick.publish_due(self.state)
        self.assertEqual(self.state["posts"]["02"]["status"], "failed")

    def test_chat_id_setup_stays_private(self):
        out = io.StringIO()
        with mock.patch.dict(os.environ, TELEGRAM_CHAT_ID=""), contextlib.redirect_stdout(out):
            self.write("hi", chat=987654)
        self.assertIn("987654", self.texts())
        self.assertNotIn("987654", out.getvalue() + str(self.state))


class PostingTimes(Base):
    def setUp(self):
        super().setUp()
        self.cfg["post_times"] = ["13:00", "18:30", "21:30"]

    def reel(self, pid, approved=at(9, 0), **kw):
        return {"rev": 1, "title": "T" + pid, "caption": GOOD, "asset": "a.mp4", "status": "approved",
                "approved_at": approved.isoformat(), "fails": 0, **kw}

    def run_at(self, h, m, day=10):
        self.clock = at(h, m, day)
        tick.publish_due(self.state)
        return [i for i, p in self.state["posts"].items() if p["status"] == "published"]

    def test_each_time_takes_one(self):
        ids = ["06", "07", "08", "09"]
        self.state["posts"] = {i: self.reel(i) for i in ids}
        for h, m, day, out in [(12, 59, 10, 0), (13, 0, 10, 1), (13, 15, 10, 1), (18, 29, 10, 1), (18, 30, 10, 2), (21, 31, 10, 3),
                               (23, 50, 10, 3), (0, 7, 11, 3), (12, 0, 11, 3), (13, 1, 11, 4)]:
            self.assertEqual(self.run_at(h, m, day), ids[:out], (h, m, day))

    def test_late_start_still_posts_but_never_two_together(self):
        self.state["posts"] = {i: self.reel(i) for i in ("06", "07")}
        self.assertEqual(self.run_at(18, 20), ["06"])
        self.assertEqual(self.run_at(18, 31), ["06"])
        self.assertEqual(self.run_at(19, 21), ["06", "07"])

    def test_plan_is_what_happens(self):
        self.state["posts"] = {i: self.reel(i) for i in ("06", "07", "08", "09")}
        want = tick.plan(self.state, at(10, 0))
        self.assertEqual(want, {"06": at(13, 0), "07": at(18, 30), "08": at(21, 30), "09": at(13, 0, 11)})
        for pid, t in want.items():
            self.clock = t
            self.assertEqual(tick.next_due(self.state, t), pid)
            tick.publish_due(self.state)

    def test_approval_message(self):
        tick.send_new(self.state)
        self.press("publish:02:1")
        self.assertIn("for Sun 10 Jan, 13:00", self.texts())
        self.write("/status")
        self.assertIn("approved for Sun 10 Jan, 13:00", self.texts())

    def test_reminder_once(self):
        tick.send_new(self.state)  # at 12:00
        for h, m in [(12, 30), (17, 0), (17, 40), (18, 0), (21, 0)]:
            self.clock = at(h, m)
            tick.remind(self.state)
        self.assertEqual(self.texts().count("not approved yet"), 1)
        self.assertIn("18:30", self.texts())

    def test_reserve_job_waits_for_the_next_time(self):
        import wait_until
        left = lambda h, m: wait_until.seconds_left(at(h, m), self.cfg["post_times"]) / 60
        self.assertAlmostEqual(left(10, 41), 139, delta=1)
        self.assertEqual(left(13, 20), 0)
        self.assertAlmostEqual(left(19, 41), 109, delta=1)
        self.assertEqual(left(22, 40), 0)


class NewScripts(Base):
    def setUp(self):
        super().setUp()
        self.file = pathlib.Path(self.tmp.name) / "ideas.md"
        self.file.write_text("# Ideas\nReplace `PASTE SCRIPT HERE`.\n\n## 02 | a | Sleep needs\n\nPASTE SCRIPT HERE\n\n"
                             "## 03 | b | Time rules\n\nPASTE SCRIPT HERE\n")
        p = mock.patch.object(queue_next, "IDEAS", self.file)
        p.start()
        self.addCleanup(p.stop)
        self.inbox = {}

    def ideas(self):
        return {i["id"]: i for i in queue_next.ideas()}

    def test_new_script_is_added_and_picked(self):
        self.state["posts"]["07"] = {"rev": 1, "title": "x", "status": "published"}
        self.write("/new Win | the day\n## Line one\n<!-- Line two\n\nLine three")
        idea = self.ideas()["08"]
        self.assertEqual((idea["title"], idea["slug"]), ("Win | the day", "win-the-day"))
        self.assertEqual(idea["script"], "Line one\n Line two\n\nLine three")
        self.assertEqual(len(self.ideas()), 3)
        with mock.patch.object(queue_next, "load_state", lambda: self.state), \
                mock.patch.object(queue_next, "load_inbox", lambda: {}), \
                mock.patch.object(queue_next, "CERT", pathlib.Path(__file__)):
            self.assertEqual(queue_next.pick()["id"], "08")
        self.write("/status")
        self.assertIn("#08 Win | the day: script ready", self.texts())

    def test_stops_after_the_reels_of_the_day(self):
        self.write("/new Focus\nOne")
        today = common.now().isoformat()
        for n, do in ((0, "new"), (2, "new"), (3, "nothing")):
            inbox = {f"9{i}": {"submitted_at": today, "rev": 1} for i in range(n)}
            with mock.patch.object(queue_next, "load_state", lambda: self.state), \
                    mock.patch.object(queue_next, "load_inbox", lambda: inbox), \
                    mock.patch.dict(queue_next.CFG, {"reels_per_day": 3}), \
                    mock.patch.object(queue_next, "CERT", pathlib.Path(__file__)):
                self.assertEqual(queue_next.pick()["do"], do)

    def test_same_title_fills_the_empty_idea_only_once(self):
        self.write("/New sleep needs\nFirst")
        self.assertEqual(self.ideas()["02"]["script"], "First")
        self.assertEqual(self.ideas()["03"]["script"], "PASTE SCRIPT HERE")
        self.write("/new Sleep needs\nSecond")
        self.assertEqual(self.ideas()["02"]["script"], "First")
        self.assertIn("already has this title", self.texts())

    def test_new_alone_asks_then_takes_the_next_message(self):
        self.write("/new")
        self.write("Focus\nOne\nTwo")
        self.assertEqual(self.ideas()["04"]["script"], "One\nTwo")
        self.assertNotIn("awaiting", self.state)

    def test_no_script_or_stranger_adds_nothing(self):
        before = self.file.read_text()
        self.write("/new Only a title")
        self.write("/new Bad\nscript", chat=666)
        self.assertEqual(self.file.read_text(), before)


class Handoff(Base):
    def test_encrypted_round_trip_through_git(self):
        d = pathlib.Path(self.tmp.name)

        def sh(*a, cwd=d):
            subprocess.run(a, cwd=cwd, check=True, capture_output=True)
        sh("git", "init", "-q", "--bare", "origin.git")
        sh("git", "clone", "-q", "origin.git", "repo")
        for k, v in (("user.name", "t"), ("user.email", "t@example.com")):
            sh("git", "config", k, v, cwd=d / "repo")
        sh("openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=t",
           "-keyout", "key.pem", "-out", "t.crt")
        video, stored = os.urandom(3_000_000), []
        (d / "v.mp4").write_bytes(video)
        with mock.patch.object(handoff, "ROOT", d / "repo"), mock.patch.object(handoff, "CERT", d / "t.crt"), \
                mock.patch.dict(os.environ, HANDOFF_KEY=(d / "key.pem").read_text().strip()), \
                mock.patch.object(handoff, "upload_asset", lambda p, n: stored.append(pathlib.Path(p).read_bytes())):
            sub = dict(self.sub("02"), sha256=handoff.sha256(d / "v.mp4"), handoff=handoff.send(d / "v.mp4", "02_1.mp4"))
            sh("git", "clone", "-q", "-b", sub["handoff"], "origin.git", "look")
            self.assertNotIn(video[:64], (d / "look" / "reel.enc").read_bytes())
            self.inbox = {"02": sub}
            tick.send_new(self.state)
            tick.send_new(self.state)
        self.assertEqual(stored, [video])
        self.assertEqual(self.count("sendVideo"), 1)
        left = subprocess.run(["git", "branch"], cwd=d / "origin.git", capture_output=True, text=True).stdout
        self.assertEqual(left.strip(), "")

    def test_broken_video_is_reported_once_and_does_not_block(self):
        self.inbox = {"02": dict(self.sub("02"), handoff="handoff/x", sha256="0"), "03": self.sub("03")}
        with mock.patch.object(handoff, "store", side_effect=RuntimeError("no")):
            tick.send_new(self.state)
            tick.send_new(self.state)
        self.assertEqual(self.texts().count("couldn't send"), 1)
        self.assertEqual(self.state["posts"]["03"]["status"], "pending")


class Guides(unittest.TestCase):
    def setUp(self):
        self.now, self.posted, self.said, self.fail = at(12, 0), [], [], None
        self.comments = [self.c("1", "RESET", "ann"), self.c("2", "reset please!", "bob"), self.c("3", "reset", "ann"),
                         self.c("4", "presets are nice", "cat"), self.c("5", "Comment RESET", "even.form"),
                         self.c("6", "RESET", "old", days=8)]
        env = mock.patch.dict(os.environ, HANDOFF_KEY="k")
        api = mock.patch.object(instagram, "api", self.api)
        cfg = mock.patch.dict(common.CFG, guide_keyword="RESET", guide_url="https://example.com/guide")
        for p in (env, api, cfg):
            p.start()
            self.addCleanup(p.stop)
        self.state = {}

    def c(self, cid, text, who, days=0):
        t = self.now - dt.timedelta(days=days, hours=1)
        return {"id": cid, "text": text, "username": who, "timestamp": t.strftime("%Y-%m-%dT%H:%M:%S%z")}

    def api(self, method, path, **p):
        if method == "POST":
            if self.fail:
                raise RuntimeError(self.fail)
            self.posted.append((path, p.get("recipient") or p["comment_id"], p.get("message")))
            return {}
        if path.endswith("/media"):
            return {"data": [{"id": "m1", "comments_count": 6}, {"id": "m2", "comments_count": 0}]}
        if path.endswith("/comments"):
            return {"data": self.comments}
        return {"username": "even.form"}

    def test_empty_link_turns_it_off(self):
        common.CFG["guide_url"] = ""
        self.run_once()
        self.assertEqual((self.posted, self.said, self.state), ([], [], {}))

    def run_once(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            replies.send_guides(self.state, self.now, self.said.append)
        return out.getvalue()

    def test_one_message_per_person_and_no_names_saved(self):
        out = self.run_once() + self.run_once()
        self.assertEqual([p[1] for p in self.posted], ['{"comment_id": "1"}', '{"comment_id": "2"}'])
        self.assertIn(common.CFG["guide_url"], self.posted[0][2])
        self.assertEqual(len(self.said), 1)
        for name in ("ann", "bob"):
            self.assertNotIn(name, out + str(self.state) + str(self.said))

    def test_setup_problem_is_told_once_and_retried(self):
        self.fail = "Instagram error 10/None: no permission"
        self.run_once()
        self.run_once()
        self.assertEqual(len(self.said), 1)
        self.fail = None
        self.run_once()
        self.assertEqual(len(self.posted), 2)

    def test_limits_wait_and_refusals_stop_after_three_tries(self):
        self.fail = "Instagram error 613/None: limit"
        self.run_once()
        self.assertEqual((self.said, self.state["guides"]["sent"]), ([], []))
        self.fail = "Instagram error 100/None: refused"
        for _ in range(3):
            self.run_once()
        self.assertEqual(len(self.state["guides"]["sent"]), 2)

    def test_thank_is_once_and_skips_who_had_the_guide(self):
        self.state = {"thank": True, "guides": {"sent": [], "tries": {}}}
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            for _ in range(2):
                replies.thank_commenters(self.state, self.now, self.said.append)
        likes = [p for p in self.posted if p[0].endswith("/likes")]
        sent = [p[1] for p in self.posted if p[0].endswith("/messages")]
        self.assertNotIn("5", [p[1] for p in likes])  # our own comment
        self.assertIn('{"comment_id": "4"}', sent)
        self.assertNotIn('{"comment_id": "1"}', sent)  # asked with the keyword: answered elsewhere
        self.assertEqual((len(self.said), "thank" in self.state), (1, False))
        self.assertNotIn("cat", out.getvalue() + str(self.state) + str(self.said))


class Stats(unittest.TestCase):
    def setUp(self):
        self.said, self.saved, self.refuse, self.views = [], {}, (), 100
        for target, name, val in [
                (instagram, "api", self.api), (instagram, "user_id", lambda: "me"),
                (instagram, "token_kind", lambda: "facebook"), (instagram, "token_info", lambda: {"expires_at": 0}),
                (stats, "load_history", lambda: dict(self.saved)), (stats, "save_history", self.saved.update)]:
            p = mock.patch.object(target, name, val)
            p.start()
            self.addCleanup(p.stop)
        self.state = {"posts": {"01": {"title": "Cheat codes", "permalink": "https://ig/1"}}}

    def api(self, method, path, **p):
        if path == "me":
            return {"followers_count": self.views // 10}
        if path == "me/media":
            return {"data": [{"id": "1", "permalink": "https://ig/1", "timestamp": "2027-01-10T17:30:00+0000", "like_count": 5,
                              "media_product_type": "REELS", "comments_count": 2},
                             {"id": "2", "timestamp": "2027-01-10T17:30:00+0000", "media_product_type": "FEED"}]}
        if path == "me/insights":
            return {"data": [{"name": "reach", "total_value": {"value": 80, "breakdowns": [{"results": [
                {"dimension_values": ["FOLLOWER"], "value": 20}, {"dimension_values": ["NON_FOLLOWER"], "value": 60}]}]}}]}
        names = p["metric"].split(",")
        if set(names) & set(self.refuse):
            raise RuntimeError("Instagram error 100/None: bad metric")
        n = {"views": self.views, "reach": 80, "saved": 3, "shares": 1, "ig_reels_avg_watch_time": 9500}
        return {"data": [{"name": k, "values": [{"value": n[k]}]} for k in names]}

    def go(self, when):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            stats.run(self.state, when, self.said.append)
        return out.getvalue()

    def test_once_a_day_with_change_and_a_week_on_monday(self):
        self.go(at(9, 59, 11))
        self.assertEqual(self.said, [])
        log = self.go(at(10, 5, 11)) + self.go(at(11, 5, 11))  # a Monday
        self.assertEqual(len(self.said), 2)
        self.assertIn("#01 Cheat codes", self.said[0])
        self.assertIn("75% of them not followers", self.said[0])
        self.assertIn("9.5 s", self.said[0])
        self.assertIn("1 reel · 100 views · 3 saves", self.said[1])
        self.views = 150
        log += self.go(at(10, 5, 12))
        self.assertEqual(len(self.said), 3)
        self.assertIn("150 views (+50)", self.said[2])
        self.assertIn("Followers: 15 (+5)", self.said[2])
        self.assertNotRegex(log + str(self.state), r"100|150")  # public log and state

    def test_refused_metric_is_left_out_not_zero(self):
        self.refuse = ("saved",)
        self.go(at(10, 5, 12))
        self.assertIn("100 views", self.said[0])
        self.assertNotIn("🔖", self.said[0])
        self.assertIn("saved: Instagram error 100", self.said[0])

    def test_problem_is_told_once_and_tried_again(self):
        with mock.patch.object(instagram, "api", side_effect=RuntimeError("Instagram error 10/None: no permission")):
            self.go(at(10, 5, 12))
            self.go(at(11, 5, 12))
        self.assertEqual(len(self.said), 1)
        self.go(at(12, 5, 12))
        self.assertIn("Your numbers", self.said[1])

    def test_token_warning(self):
        end = int(at(10, 5, 17).timestamp())
        with mock.patch.object(instagram, "token_info", lambda: {"expires_at": 0, "data_access_expires_at": end}):
            self.go(at(10, 5, 12))
        self.assertIn("ends in 5 days", self.said[0])

    def channels_on(self, no_insights=False, no_youtube=False):
        self.state["posts"]["01"].update(youtube="https://youtube.com/shorts/yt1", facebook="https://www.facebook.com/reel/77",
                                         published_at=at(8, 0, 12).isoformat())

        def yt(method, url, access, params=None):
            if no_youtube:
                raise RuntimeError("YouTube error 403: quota")
            s = {"subscriberCount": "1", "viewCount": "4321"} if "channels" in url else {"viewCount": "1234", "likeCount": "7"}
            return mock.Mock(json=lambda: {"items": [{"id": "yt1", "statistics": s}]})

        def fb(path, **p):
            if path == "55":
                return {"followers_count": 9}
            if path.endswith("video_insights"):
                if no_insights:
                    raise RuntimeError("Facebook error 400: needs read_insights")
                return {"data": [{"values": [{"value": 612 if "plays" in p["metric"] else 580}]}]}
            return {"summary": {"total_count": 4}}
        for p in (mock.patch.object(channels.youtube, "token", lambda: "acc"), mock.patch.object(channels.youtube, "api", yt),
                  mock.patch.object(channels, "graph", fb),
                  mock.patch.dict(os.environ, YT_CLIENT_ID="yt-client", YT_CLIENT_SECRET="yt-secret",
                                  YT_REFRESH_TOKEN="yt-refresh", FB_PAGE_ID="55", FB_PAGE_TOKEN="pagetoken")):
            p.start()
            self.addCleanup(p.stop)

    def test_other_channels_follow_instagram(self):
        self.channels_on()
        self.state["stats"] = {"asked": ["facebook", "instagram", "youtube"]}
        log = self.go(at(9, 0, 12))
        self.assertEqual(len(self.said), 3)
        self.assertIn("1 subscriber · 4,321 views in all", self.said[1])
        self.assertIn("👁 1,234 views · ❤️ 7", self.said[1])
        self.assertIn("9 followers", self.said[2])
        self.assertIn("👁 612 views · ❤️ 4 · 💬 4", self.said[2])
        self.assertNotRegex(log + str(self.state), r"4321|1234|612|580")  # public log and state
        self.go(at(10, 5, 12))
        self.go(at(11, 5, 12))
        self.assertEqual(len(self.said), 6)  # the morning report, once

    def test_total_and_most_viewed_are_not_hidden_by_new_reels(self):
        posts = [(str(n), {"title": f"T{n}", "published_at": at(8, 0, 12).isoformat()}) for n in range(5)]
        text = "\n".join(channels.report(posts, {str(n): {"views": v} for n, v in enumerate((1, 0, 1, 435, 1000))}, at(9, 0, 12)))
        self.assertIn("Last 5 reels: 1,437 views", text)
        top, new = text.split("🆕 Newest")
        self.assertLess(top.index("T4"), top.index("T3"))
        self.assertNotIn("T4", new)

    def test_no_ranking_when_nobody_has_watched_yet(self):
        posts = [(str(n), {"title": f"T{n}", "published_at": at(8, 0, 12).isoformat()}) for n in range(5)]
        text = "\n".join(channels.report(posts, {str(n): {"views": 0} for n in range(5)}, at(9, 0, 12)))
        self.assertIn("Last 5 reels: 0 views", text)
        self.assertNotIn("Most viewed", text)
        self.assertEqual(text.count("🎬"), 3)

    def test_one_channel_at_a_time(self):
        self.channels_on()
        for name, start in (("instagram", "📊"), ("youtube", "▶️"), ("facebook", "📘")):
            self.said.clear()
            self.state["stats"] = {"asked": [name]}
            self.go(at(9, 0, 12))
            self.assertEqual([t[:len(start)] for t in self.said], [start])
        with mock.patch.dict(os.environ, YT_REFRESH_TOKEN=""):
            self.said.clear()
            self.state["stats"] = {"asked": ["youtube"]}
            self.go(at(9, 0, 12))
        self.assertIn("not connected", self.said[0])

    def test_stats_commands(self):
        for text, want in (("/stats", ["facebook", "instagram", "youtube"]), ("/stats YouTube", ["youtube"]), ("/stats fb", ["facebook"]),
                           ("/stats_instagram@my_bot", ["instagram"]), ("/stats@my_bot ig", ["instagram"]), ("/stats tiktok", None)):
            state, said = {"posts": {}}, []
            with mock.patch.object(tick, "say", lambda t, **k: said.append(t)):
                tick.on_text(state, {"text": text})
            self.assertEqual((state.get("stats", {}).get("asked"), len(said)), (want, 0 if want else 1), text)

    def test_one_channel_failing_does_not_hide_the_others(self):
        self.channels_on(no_insights=True, no_youtube=True)
        self.state["stats"] = {"asked": ["facebook", "instagram", "youtube"]}
        with mock.patch.object(instagram, "api", side_effect=RuntimeError("Instagram error 10/None: down")):
            self.go(at(9, 0, 12))
        self.assertEqual(len(self.said), 3)
        self.assertIn("couldn't read the YouTube numbers", self.said[1])
        self.assertIn("❤️ 4", self.said[2])
        self.assertNotIn("👁", self.said[2])
        self.assertIn("needs read_insights", self.said[2])

    def test_history_is_encrypted_and_readable_again(self):
        with tempfile.TemporaryDirectory() as d:
            key, cert, enc = f"{d}/k", f"{d}/c", pathlib.Path(d) / "s.enc"
            subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=t", "-keyout", key,
                            "-out", cert], check=True, capture_output=True)
            mock.patch.stopall()
            with mock.patch.object(handoff, "CERT", cert), mock.patch.object(stats, "FILE", enc), \
                    mock.patch.dict(os.environ, HANDOFF_KEY=pathlib.Path(key).read_text().strip()):
                stats_mod = stats
                stats_mod.save_history({"2027-01-10": {"followers": 7654321}})
                self.assertNotIn(b"7654321", enc.read_bytes())
                self.assertEqual(stats_mod.load_history()["2027-01-10"]["followers"], 7654321)


class Learning(unittest.TestCase):
    def setUp(self):
        self.said, self.history = [], {}
        p = mock.patch.object(stats, "load_history", lambda: self.history)
        p.start()
        self.addCleanup(p.stop)
        self.state = {"stats": {"day": "2027-01-10"}, "posts": {f"0{i}": {"title": f"T{i}", "status": "published"} for i in range(1, 7)}}
        self.reels = {str(i): self.reel(i, 100) for i in range(1, 6)}

    def reel(self, i, views, day=7, **kw):
        return {"title": f"#0{i} T{i} [evenform]", "posted": at(13, 0, day).isoformat(), "views": views, "reach": 100,
                "saved": 2, "shares": 1, "comments": 0, "ig_reels_avg_watch_time": 9000, **kw}

    def go(self, when=None):
        self.history = {"2027-01-10": {"reels": self.reels}}
        with contextlib.redirect_stdout(io.StringIO()) as out:
            learn.run(self.state, when or at(10, 5), self.said.append)
        return out.getvalue()

    def test_hit_is_told_once_and_only_words_are_public(self):
        self.reels["1"] = self.reel(1, 987, saved=9)
        log = self.go() + self.go()
        self.assertEqual(len(self.said), 1)
        self.assertIn("🔥 #01 T1\n987 views in 3 days, 9.9x", self.said[0])
        self.assertEqual(self.state["learned"]["01"], {"verdict": "hit", "next": "remake"})
        self.assertNotIn("987", log + str(self.state))
        self.assertIn("3 new hooks", learn.lessons(self.state)[-1]["do"])

    def test_flop_says_what_to_change(self):
        others = [self.reel(i, 100) for i in range(2, 6)]
        self.assertEqual(learn.judge(self.reel(1, 20, saved=9), others)[:2], ("flop", "hook"))
        self.assertEqual(learn.judge(self.reel(1, 20, saved=0, ig_reels_avg_watch_time=3000), others)[:2], ("flop", "start"))
        self.assertEqual(learn.judge(self.reel(1, 20, saved=0), others)[:2], ("flop", "topic"))

    def test_too_young_or_too_few_to_judge(self):
        self.reels["1"] = self.reel(1, 987, day=9)
        self.go()
        self.assertEqual((self.said, self.state["learned"]), ([], {}))  # 1 is young, the others have only 3 to compare with
        self.state["learn_day"] = ""
        self.state["stats"] = {"day": "2027-01-09"}
        self.go()
        self.assertEqual(self.state["learn_day"], "")  # waits for the morning numbers


class Research(unittest.TestCase):
    def setUp(self):
        self.said, self.tmp = [], tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        d = pathlib.Path(self.tmp.name)
        (d / "a.json").write_text('["one", "gone"]')
        for target, name, val in [(research, "ACCOUNTS", d / "a.json"), (research, "FOUND", d / "o.json"),
                                  (instagram, "user_id", lambda: "me"), (instagram, "api", self.api)]:
            p = mock.patch.object(target, name, val)
            p.start()
            self.addCleanup(p.stop)

    def api(self, method, path, fields):
        if "(gone)" in fields:
            raise RuntimeError("Instagram error 110/None: not found")
        media = [{"permalink": f"https://ig/{i}", "timestamp": "2027-01-05T10:00:00+0000", "media_product_type": "REELS",
                  "view_count": 1000 if i == 3 else 100, "like_count": 1} for i in range(12)]
        return {"business_discovery": {"media": {"data": media}}}

    def test_finds_the_outlier_once_a_day_and_on_request(self):
        state = {}
        say = lambda text, **kw: self.said.append(text)  # noqa: E731
        with contextlib.redirect_stdout(io.StringIO()):
            research.run(state, at(5, 0, 11), say)  # too early
            self.assertEqual(self.said, [])
            research.run(state, at(9, 0, 11), say)
            research.run(state, at(9, 15, 11), say)
            self.assertEqual(len(self.said), 1)
            self.assertIn("10.0x · @one · https://ig/3", self.said[0])
            state["research"]["asked"] = True
            research.run(state, at(9, 30, 11), say)
        self.assertIn("0 new", self.said[1])
        self.assertEqual(research.FOUND.read_text().count("https://ig/"), 1)


class Health(unittest.TestCase):
    def test_warns_without_a_reel_and_reports_in_the_evening(self):
        said, state, inbox = [], {"posts": {}}, {}
        cfg = dict(common.CFG, post_times=["13:00", "21:30"], reels_per_day=2)
        with mock.patch.object(health, "load_inbox", lambda: inbox), mock.patch.object(health, "CFG", cfg):
            for when in (at(13, 0), at(13, 40), at(14, 0), at(21, 50)):
                health.run(state, when, said.append)
            self.assertEqual(len(said), 1)
            self.assertIn("has not made a reel", said[0])
            inbox["02"] = {"id": "02", "submitted_at": at(15, 0).isoformat()}
            state["posts"] = {"02": {"status": "published", "published_at": at(21, 31).isoformat()}, "03": {"status": "pending"}}
            state["research"] = {"day": "2027-01-10"}
            health.run(state, at(22, 6), said.append)
            health.run(state, at(22, 20), said.append)
            self.assertEqual(len(said), 2)
            self.assertIn("⚠️ Reels published: 1 of 2", said[1])
            self.assertIn("✅ Research", said[1])
            self.assertIn("#03", said[1])
            health.run(state, at(14, 0, 11), said.append)
            self.assertIn("1 from before", said[2])


class YouTube(Base):
    def setUp(self):
        super().setUp()
        self.web, self.refuse, self.said = [], None, []
        self.threads = []
        self.state["posts"]["02"] = {"title": "T2", "status": "published", "caption": GOOD + "\nIt's also at the link in our bio.",
                                     "asset": "a.mp4", "published_at": at(11, 0).isoformat()}
        for name, val in [("download_asset", lambda a, p: pathlib.Path(p).write_bytes(b"video")), ("save_state", lambda s: None),
                          ("git_push", lambda *a: self.web.append(("push", dict(self.state["posts"]["02"])))),
                          ("token", lambda: "acc"), ("api", self.api)]:
            p = mock.patch.object(youtube, name, val)
            p.start()
            self.addCleanup(p.stop)
        self.secrets = mock.patch.dict(os.environ, YT_CLIENT_ID="i", YT_CLIENT_SECRET="s", YT_REFRESH_TOKEN="r")

    def api(self, method, url, access, **kw):
        self.web.append((method, url, kw))
        if self.refuse and method == "POST" and "/upload/" in url:
            raise self.refuse
        body = {"id": "vid", "status": {"privacyStatus": "public"}, "items": [{"id": "me"}]}
        if "commentThreads" in url:
            body = {"items": self.threads}
        return mock.Mock(headers={"Location": "https://up"}, json=lambda: body)

    def go(self, when=None):
        with self.secrets, contextlib.redirect_stdout(io.StringIO()):
            youtube.run(self.state, when or at(12, 0), self.said.append)

    def uploads(self):
        return sum(c[0] == "PUT" for c in self.web)

    def test_off_without_secrets(self):
        youtube.run(self.state, at(12, 0), self.said.append)
        self.assertEqual((self.web, self.said), ([], []))

    def test_posted_once_with_its_own_text(self):
        self.go()
        self.go()
        self.assertEqual(self.uploads(), 1)
        self.assertEqual(self.web[0][1]["youtube"], "uploading")  # saved before the upload
        text = next(c[2]["json"]["snippet"]["description"] for c in self.web if "/upload/" in c[1])
        self.assertIn("beacons.ai/evenform", text)
        self.assertNotIn("Comment RESET", text)
        self.assertNotIn("our bio", text)
        self.assertIn("youtube.com/shorts/vid", self.said[0])

    def test_old_test_and_unpublished_reels_stay_out(self):
        post = self.state["posts"]["02"]
        self.assertIsNone(youtube.due(self.state, at(12, 0, 13)))
        self.assertIsNone(youtube.due({"posts": {"02": {**post, "test": True}}}, at(12, 0)))
        self.assertIsNone(youtube.due({"posts": {"02": {**post, "status": "approved"}}}, at(12, 0)))

    def test_refused_three_times_then_stops(self):
        self.refuse = RuntimeError("YouTube error 403: quota")
        for _ in range(5):
            self.go()
        self.assertEqual((len(self.said), self.state["posts"]["02"]["youtube"]), (3, "failed"))

    def test_broken_connection_never_makes_a_second_copy(self):
        self.refuse = youtube.requests.ConnectionError("lost")
        self.go()
        self.refuse = None
        self.go()
        self.assertEqual((self.uploads(), self.state["posts"]["02"]["youtube"]), (0, "unclear"))

    def test_keyword_gets_one_answer(self):
        def thread(i, text, who="x"):
            return {"id": i, "snippet": {"topLevelComment": {"snippet": {"textDisplay": text, "authorChannelId": {"value": who}}}}}
        self.threads = [thread("a", "Reset!"), thread("b", "nice"), thread("c", "RESET", "me")]
        self.go()
        self.go()
        replies_sent = [c for c in self.web if c[0] == "POST" and "/comments" in c[1]]
        self.assertEqual([r[2]["json"]["snippet"]["parentId"] for r in replies_sent], ["a"])


class Facebook(Base):
    def setUp(self):
        super().setUp()
        self.web, self.said, self.break_at, self.error = [], [], None, None
        self.state["posts"]["02"] = {"title": "T2", "status": "published", "caption": GOOD + "\nIt's also at the link in our bio.",
                                     "asset": "a.mp4", "published_at": at(11, 0).isoformat(), "message_id": 7}
        for target, name, val in [
                (facebook, "download_asset", lambda a, p: pathlib.Path(p).write_bytes(b"video")), (facebook, "save_state", lambda s: None),
                (facebook, "git_push", lambda *a: self.web.append(("push", dict(self.state["posts"]["02"])))),
                (facebook.requests, "post", self.post)]:
            p = mock.patch.object(target, name, val)
            p.start()
            self.addCleanup(p.stop)
        self.secrets = mock.patch.dict(os.environ, FB_PAGE_ID="55", FB_PAGE_TOKEN="pagetoken")

    def post(self, url, data=None, headers=None, timeout=None):
        phase = data["upload_phase"] if isinstance(data, dict) else "upload"
        self.web.append((phase, url, data, headers))
        if phase == self.break_at:
            if isinstance(self.error, Exception):
                raise self.error
            return mock.Mock(status_code=400, json=lambda: self.error)
        body = {"start": {"video_id": "v9", "upload_url": "https://rupload/x"}}.get(phase, {"success": True})
        return mock.Mock(status_code=200, json=lambda: body)

    def go(self, when=None):
        with self.secrets, contextlib.redirect_stdout(io.StringIO()):
            facebook.run(self.state, when or at(12, 0), self.said.append)

    def phases(self):
        return [c[0] for c in self.web]

    def test_off_without_secrets(self):
        facebook.run(self.state, at(12, 0), self.said.append)
        self.assertEqual((self.web, self.said), ([], []))

    def test_posted_once_with_link_and_ai_label(self):
        self.go()
        self.go()
        self.assertEqual(self.phases(), ["push", "start", "upload", "finish"])
        self.assertEqual(self.web[0][1]["facebook"], "uploading")  # saved before the upload
        sent = self.web[3][2]
        self.assertEqual((sent["video_state"], sent["video_id"], sent["is_ai_generated"]), ("PUBLISHED", "v9", "true"))
        self.assertIn("beacons.ai/evenform", sent["description"])
        self.assertNotIn("Comment RESET", sent["description"])
        self.assertIn("facebook.com/reel/v9", self.said[0])

    def test_unpublished_test_and_old_reels_stay_out(self):
        post = self.state["posts"]["02"]
        self.assertIsNone(facebook.due(self.state, at(12, 0, 13)))
        for change in ({"test": True}, {"status": "approved"}):
            self.assertIsNone(facebook.due({"posts": {"02": {**post, **change}}}, at(12, 0)))

    def test_refused_three_times_then_stops_and_hides_the_token(self):
        self.break_at, self.error = "finish", {"error": {"message": "bad pagetoken"}}
        for _ in range(5):
            self.go()
        self.assertEqual((len(self.said), self.state["posts"]["02"]["facebook"]), (3, "failed"))
        self.assertNotIn("pagetoken", "".join(self.said))

    def test_lost_connection_never_makes_a_second_copy(self):
        self.break_at, self.error = "finish", facebook.requests.ConnectionError("lost")
        self.go()
        self.break_at = None
        self.go()
        self.assertEqual((self.phases().count("finish"), self.state["posts"]["02"]["facebook"]), (1, "unclear"))

    def test_tiktok_text_goes_out_once_and_only_when_on(self):
        said = []

        def say(text, **kw):
            said.append((text, kw))
        with mock.patch.dict(tiktok.CFG, tiktok_by_hand=False):
            tiktok.run(self.state, at(12, 0), say)
        self.assertEqual(said, [])
        with mock.patch.dict(tiktok.CFG, tiktok_by_hand=True):
            tiktok.run(self.state, at(12, 0), say)
            tiktok.run(self.state, at(12, 0), say)
        self.assertEqual((len(said), said[0][1]["reply_to_message_id"]), (2, 7))
        self.assertIn("@even.form", said[1][0])
        self.assertNotIn("Comment RESET", said[1][0])


class Styles(unittest.TestCase):
    def test_style_line_is_not_spoken(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "ideas.md"
            f.write_text("# Ideas\n\n## 02 | a | Old one\n\nLine one.\nStyle: is a word here.\n")
            with mock.patch.object(queue_next, "IDEAS", f):
                idea, problem = queue_next.add("New one", "Style: Graph\nSleep more.\nMove more.")
                self.assertIsNone(problem)
                self.assertEqual((idea["style"], idea["script"]), ("graph", "Sleep more.\nMove more."))
                old, new = queue_next.ideas()
                self.assertEqual((new["style"], new["script"]), ("graph", "Sleep more.\nMove more."))
                self.assertEqual((old["style"], old["script"]), ("", "Line one.\nStyle: is a word here."))
                self.assertIsNone(queue_next.add("Only a style", "Style: graph")[0])

    def test_last_styles_newest_first_without_tests(self):
        inbox = {"00": {"submitted_at": "3", "test": True, "style": "test"}, "01": {"submitted_at": "1"},
                 "02": {"submitted_at": "2", "style": "vox, graph"}}
        self.assertEqual(queue_next.recent_styles(inbox), ["vox", "evenform"])


class Commands(Base):
    def test_stats_is_only_noted_while_reading_messages(self):
        self.write("/stats")
        self.assertTrue(self.state["stats"]["asked"])
        self.assertEqual(self.count("sendMessage"), 0)


class Account(unittest.TestCase):
    def test_id_is_looked_up_once_when_the_secret_is_empty(self):
        for answer in ({"user_id": "1784"}, {"data": [{"user_id": "1784"}]}):
            with mock.patch.dict(os.environ, IG_USER_ID=""), \
                    mock.patch.object(instagram, "api", return_value=answer) as api:
                self.assertEqual((instagram.user_id(), instagram.user_id()), ("1784", "1784"))
                self.assertEqual(api.call_count, 1)
                self.assertNotIn("1784", common.clean("error for 1784"))

    def lookup(self, names, me=None):
        def api(method, path, **p):
            if path == "debug_token":
                return {"data": {"granular_scopes": [{"scope": "instagram_basic", "target_ids": list(names)}]}}
            if path == "me" and me:
                return me
            if path in names:
                return {"username": names[path]}
            raise RuntimeError("no")
        with mock.patch.dict(os.environ, IG_USER_ID="", IG_ACCESS_TOKEN="EAAx"), mock.patch.object(instagram, "api", api):
            return instagram.user_id()

    def test_unified_login_token_finds_the_only_account_and_never_guesses(self):
        self.assertEqual(self.lookup({"1784": "even.form"}), "1784")
        with self.assertRaisesRegex(RuntimeError, "several accounts"):
            self.lookup({"1784": "even.form", "1785": "other"})
        with self.assertRaisesRegex(RuntimeError, "no Instagram account"):
            self.lookup({})
        self.assertEqual(self.lookup({}, {"user_id": "1784", "username": "even.form"}), "1784")
        with self.assertRaisesRegex(RuntimeError, "answered only with: name"):
            self.lookup({}, {"name": "x"})


class Rules(unittest.TestCase):
    def test_caption_rules(self):
        self.assertEqual(caption.problems(GOOD), [])
        self.assertTrue(caption.problems(GOOD.replace("Your sleep", "The best sleep")))
        self.assertTrue(caption.problems(GOOD + " #six"))
        self.assertTrue(caption.problems(GOOD.replace("?", ".")))

    def test_errors_hide_secrets(self):
        text = common.clean("https://api.telegram.org/bot123:SECRETBOT/x https://a.b/c?token=zzz IGsecrettoken 777888")
        for secret in ("SECRETBOT", "zzz", "IGsecrettoken", "777888"):
            self.assertNotIn(secret, text)

    def test_ideas_without_script_are_skipped(self):
        self.assertEqual([i["id"] for i in queue_next.ideas()][:4], ["02", "03", "04", "05"])


class Cover(unittest.TestCase):
    def test_cover_is_sent_in_milliseconds_or_left_out(self):
        self.assertEqual(instagram._cover(2.5), {"thumb_offset": "2500"})
        self.assertEqual(instagram._cover(0), {"thumb_offset": "0"})
        self.assertEqual(instagram._cover(None), {})


class AiLabelTest(unittest.TestCase):
    def test_both_upload_methods_ask_for_the_label(self):
        sent = []

        def api(method, path, **params):
            sent.append(params)
            return {"id": "box", "uri": "https://upload"}
        done = mock.Mock(status_code=200, json=lambda: {"success": True})
        with mock.patch.object(instagram, "api", api), mock.patch.object(instagram, "user_id", lambda: "me"), \
                mock.patch.object(instagram, "signed_asset_url", lambda a: "https://x"), \
                mock.patch.object(instagram.requests, "post", return_value=done), \
                mock.patch.dict(os.environ, IG_ACCESS_TOKEN="EAAx"):
            instagram._resumable(__file__, "c")
            instagram._from_link("a", "c")
        self.assertEqual([p.get("is_ai_generated") for p in sent], ["true", "true"])

    def test_trial_only_when_asked(self):
        self.assertEqual(instagram._trial(False), {})
        self.assertEqual(json.loads(instagram._trial(True)["trial_params"]), {"graduation_strategy": "MANUAL"})

    def test_reading_the_label_never_fails(self):
        for answer, want in (({"is_ai_generated": True}, "on"), ({"is_ai_generated": False}, "off"), ({}, "unknown")):
            with mock.patch.object(instagram, "api", return_value=answer):
                self.assertEqual(instagram.ai_label("m"), want)
        with mock.patch.object(instagram, "api", side_effect=OSError("down")):
            self.assertEqual(instagram.ai_label("m"), "unknown")


if __name__ == "__main__":
    unittest.main()
