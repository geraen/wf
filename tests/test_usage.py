import json
import os
import tempfile
import unittest
from pathlib import Path
from sys import executable
import subprocess

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/wf_usage.py"
ROOT = "00000000-0000-0000-0000-000000000001"
CHILD = "00000000-0000-0000-0000-000000000002"

def event(second, kind, payload):
    return {"timestamp": f"2026-12-23T05:00:{second:02d}Z", "type": kind, "payload": payload}

def count(second, n):
    return event(second, "event_msg", {"type": "token_count", "info": {"total_token_usage": {
        "input_tokens": n, "cached_input_tokens": n//2, "output_tokens": n, "total_tokens": n*2
    }}})

def marker_output(second, marker, call=None, output=None):
    return event(second, "response_item", {"type": "function_call_output", "call_id": call,
                                           "output": json.dumps(marker if output is None else output)})

def meta(thread, parent=None, version="0.144.1"):
    return event(0, "session_meta", {"id": thread, "cli_version": version, "source":
                 {"subagent": {"thread_spawn": {"parent_thread_id": parent}}} if parent else "exec"})

class UsageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name).resolve()
        self.art = self.base / "T17_test"
        self.art.mkdir()
        self.sessions = self.base / "sessions"
        self.day = self.sessions / "2026/12/23"
        self.day.mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def log(self, tid, events):
        p = self.day / f"rollout-2026-12-23T05-00-00-{tid}.jsonl"
        p.write_text("".join(json.dumps(x)+"\n" for x in events))

    def markers(self, entries):
        (self.art/"usage-boundaries.jsonl").write_text("".join(json.dumps(e)+"\n" for e in entries))

    def boundary(self, kind, second, attempt=1, thread=ROOT, mode="process", call=None, status=None):
        return dict(kind=kind, time=f"2026-12-23T05:00:{second:02d}Z", stage="implement", attempt=attempt,
                    thread=thread, mode=mode, call=call, status=status)

    def cli(self, cmd, path=None):
        p=subprocess.run([executable,str(SCRIPT),cmd,"--artifact",str(path or self.art),
                          * (["--sessions-root",str(self.sessions)] if cmd=="collect" else [])],
                         check=False,capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stderr)
        return json.loads(p.stdout)

    def rows(self):
        return [json.loads(l) for l in (self.art/"token-usage.jsonl").read_text().splitlines()]

    def test_reset_replay_and_native_boundary(self):
        begin = self.boundary("begin", 1, mode="native", call="start")
        end = self.boundary("end", 8, mode="native", call="end", status="completed")
        self.log(ROOT,[meta(ROOT),marker_output(1,begin),
                       count(2,100),count(3,130),count(4,150),count(5,150),
                       count(6,0),count(7,20),
                       marker_output(8,end),count(9,20)])
        self.markers([begin,end])
        self.cli("collect")
        row=self.rows()[0]
        self.assertEqual(row["input_tokens"],70)
        self.assertEqual(row["measurement_status"],"confirmed")
        before=(self.art/"token-usage.jsonl").read_bytes()
        self.cli("collect")
        self.assertEqual(before,(self.art/"token-usage.jsonl").read_bytes())
        archived=self.base/"archive"/self.art.name
        archived.parent.mkdir()
        report=self.cli("report")
        self.art.rename(archived)
        self.assertEqual(report,self.cli("report",archived))

    def test_linked_child_and_interrupted_attempt(self):
        self.log(ROOT,[meta(ROOT),event(1,"event_msg",{"type":"task_started"}),count(2,100),count(4,130)])
        self.log(CHILD,[meta(CHILD,ROOT),event(3,"event_msg",{"type":"task_started"}),
                        count(4,10),event(5,"event_msg",{"type":"task_complete"})])
        self.markers([self.boundary("begin",0),self.boundary("end",6,status="interrupted")])
        self.cli("collect")
        rows={r["agent_id"]:r for r in self.rows()}
        self.assertEqual(rows[ROOT]["input_tokens"],130)
        self.assertEqual(rows[ROOT]["measurement_status"],"partial")
        self.assertEqual(rows[CHILD]["parent_agent_id"],ROOT)
        self.assertEqual(rows[CHILD]["input_tokens"],10)
        self.assertIsNone(rows[CHILD]["start_context_tokens"])
        self.assertEqual(rows[CHILD]["measurement_status"],"confirmed")

    def test_missing_linked_child_is_unavailable(self):
        self.log(ROOT,[meta(ROOT),count(1,100),event(2,"event_msg",{"type":"task_complete"})])
        b=self.boundary("begin",0)
        e=self.boundary("end",3,status="completed")
        self.markers([b,dict(kind="agent",stage="implement",attempt=1,thread=CHILD,parent=ROOT,
                             time="2026-12-23T05:00:01Z"),e])
        report=self.cli("collect")
        child=next(r for r in self.rows() if r["agent_id"]==CHILD)
        self.assertIsNone(child["input_tokens"])
        self.assertEqual(child["measurement_status"],"unavailable")
        self.assertEqual(child["parent_agent_id"],ROOT)
        self.assertIsNone(report["total"])

    def test_overlapping_native_attempts_are_not_counted_twice(self):
        b1 = self.boundary("begin", 1, mode="native", call="b1")
        b2 = self.boundary("begin", 3, attempt=2, mode="native", call="b2")
        e1 = self.boundary("end", 5, mode="native", call="e1", status="completed")
        e2 = self.boundary("end", 7, attempt=2, mode="native", call="e2", status="completed")
        self.log(ROOT,[meta(ROOT),marker_output(1,b1),count(2,100),
                       marker_output(3,b2),count(4,130),marker_output(5,e1),count(6,150),
                       marker_output(7,e2),count(8,180)])
        self.markers([b1,b2,e1,e2])
        self.cli("collect")
        stages=[r for r in self.rows() if r["stage"]=="implement"]
        self.assertEqual([r["input_tokens"] for r in stages],[30,30])
        self.assertTrue(all(r["measurement_status"]=="partial" for r in stages))

    def test_partial_previous_count_without_total_is_retained(self):
        c=count(1,100)
        del c["payload"]["info"]["total_token_usage"]["total_tokens"]
        self.log(ROOT,[meta(ROOT),c,event(2,"event_msg",{"type":"task_complete"})])
        self.markers([self.boundary("begin",0),self.boundary("end",3,status="completed")])
        self.cli("collect")
        self.assertIsNone(self.rows()[0]["total_tokens"])
        next(self.day.glob("*"+ROOT+"*")).unlink()
        self.cli("collect")
        row=self.rows()[0]
        self.assertEqual(row["input_tokens"],100)
        self.assertEqual(row["cached_input_tokens"],50)
        self.assertEqual(row["output_tokens"],100)
        self.assertIsNone(row["total_tokens"])
        self.assertIn("source_unavailable_after_collection",row["limitations"])

    def test_truncated_transcript_retains_confirmed_snapshot(self):
        self.log(ROOT,[meta(ROOT),count(1,100),event(2,"event_msg",{"type":"task_complete"})])
        self.markers([self.boundary("begin",0),self.boundary("end",3,status="completed")])
        self.cli("collect")
        path=next(self.day.glob("*"+ROOT+"*"))
        path.write_text(json.dumps(meta(ROOT))+"\n"+"{incomplete")
        self.cli("collect")
        row=self.rows()[0]
        self.assertEqual(row["input_tokens"],100)
        self.assertEqual(row["measurement_status"],"partial")
        self.assertIn("source_incomplete_after_collection",row["limitations"])

    def test_truncated_child_retains_snapshot_without_counting_surviving_prefix_twice(self):
        self.log(ROOT, [meta(ROOT)])
        begin = self.boundary("begin", 4)
        end = self.boundary("end", 16, status="completed")
        self.markers([begin, end])
        initial = count(7, 20)
        initial["payload"]["info"]["total_token_usage"]["reasoning_output_tokens"] = 2
        prefix = [meta(CHILD, ROOT), event(6, "event_msg", {"type": "task_started"}), initial]
        final = count(8, 50)
        final["payload"]["info"]["total_token_usage"]["reasoning_output_tokens"] = 6
        self.log(CHILD, [*prefix, final, event(9, "event_msg", {"type": "task_complete"})])
        self.assertEqual(self.cli("collect")["total"]["total_tokens"], 100)
        child = next(r for r in self.rows() if r["agent_id"] == CHILD)
        self.assertEqual(child["measurement_status"], "confirmed")

        self.log(CHILD, prefix)
        with next(self.day.glob("*"+CHILD+"*")).open("a") as f:
            f.write("{incomplete")
        for _ in range(2):
            report = self.cli("collect")
            self.assertEqual(report["total"]["total_tokens"], 100)
            child, = [r for r in self.rows() if r["agent_id"] == CHILD]
            self.assertEqual((child["stage"], child["measurement_status"]), ("implement", "partial"))
            self.assertEqual([child[k] for k in ("input_tokens", "cached_input_tokens", "output_tokens",
                                                "uncached_input_tokens", "reasoning_output_tokens")],
                             [50, 25, 50, 25, 6])
            self.assertIn("source_incomplete_after_collection", child["limitations"])

        # A competing attempt invalidates the old ownership.
        self.markers([begin, self.boundary("begin", 5, attempt=2),
                      self.boundary("end", 12, attempt=2, status="completed"), end])
        self.assertEqual(self.cli("collect")["total"]["total_tokens"], 40)
        self.assertEqual([r["stage"] for r in self.rows()
                          if r["agent_id"] == CHILD and r["total_tokens"] is not None], ["unattributed"])

    def test_rotated_transcript_retains_confirmed_snapshot(self):
        self.log(ROOT,[meta(ROOT),count(1,100),event(2,"event_msg",{"type":"task_complete"})])
        self.markers([self.boundary("begin",0),self.boundary("end",3,status="completed")])
        self.cli("collect")
        next(self.day.glob("*"+ROOT+"*")).unlink()
        self.cli("collect")
        row=self.rows()[0]
        self.assertEqual(row["input_tokens"],100)
        self.assertIn("source_unavailable_after_collection",row["limitations"])

    def test_resume_after_observed_abort_creates_next_attempt(self):
        begin = self.boundary("begin", 2, mode="native", call="start")
        self.log(ROOT,[meta(ROOT), event(1,"event_msg",{"type":"task_started"}),
                       marker_output(2,begin),count(3,100),
                       count(4,130),event(5,"event_msg",{"type":"turn_aborted"})])
        self.markers([begin])
        env=os.environ|{"CODEX_HOME":str(self.base),"CODEX_THREAD_ID":ROOT,"CODEX_TOOL_CALL_ID":"next"}
        p=subprocess.run([executable,str(SCRIPT),"begin","--artifact",str(self.art),"--stage","implement"],
                         env=env,capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertEqual(json.loads(p.stdout)["attempt"],2)
        self.cli("collect")
        first=next(r for r in self.rows() if r["attempt"]==1)
        self.assertEqual(first["status"],"interrupted")
        self.assertEqual(first["input_tokens"],30)
        self.assertEqual(first["measurement_status"],"partial")

    def test_unresolved_marker_never_claims_stage(self):
        self.log(ROOT,[meta(ROOT),count(1,100),count(2,125)])
        self.markers([self.boundary("begin",0,mode="native",call="absent"),
                      self.boundary("end",3,mode="native",call="absent2",status="completed")])
        self.cli("collect")
        rows=self.rows()
        self.assertIsNone(next(r for r in rows if r["stage"]=="implement")["input_tokens"])
        self.assertEqual(next(r for r in rows if r["stage"]=="unattributed")["input_tokens"],125)

    def test_nested_tool_id_reused_marker_output_disambiguates(self):
        b=self.boundary("begin",1,mode="native",call="same")
        e=self.boundary("end",5,mode="native",call="same",status="completed")
        def output(second,marker):
            return event(second,"response_item",{"type":"custom_tool_call_output","call_id":f"real-{second}","output":[{"type":"input_text","text":json.dumps(marker)+"\n"}]})
        self.log(ROOT,[meta(ROOT),output(1,b),count(2,100),count(3,130),output(5,e),count(6,150)])
        self.markers([b,e])
        self.cli("collect")
        self.assertEqual(self.rows()[0]["input_tokens"],50)
        self.assertEqual(self.rows()[0]["measurement_status"],"confirmed")

    def test_native_marker_from_successful_wrapped_stdout(self):
        begin = self.boundary("begin", 1, mode="native", call="exec-stale")
        end = self.boundary("end", 5, mode="native", status="completed")
        wrapped = dict(chunk_id="chunk", wall_time_seconds=0.1, exit_code=0,
                       original_token_count=50, output=json.dumps(begin)+"\n")
        def output(second, value):
            return event(second, "response_item", {"type":"custom_tool_call_output",
                         "call_id":f"actual-{second}", "output":[{"type":"input_text", "text":json.dumps(value)}]})
        self.log(ROOT, [meta(ROOT), output(1, wrapped), count(2, 100),
                        count(3, 130), output(5, end), count(6, 150)])
        self.markers([begin, end])
        self.cli("collect")
        stage = next(r for r in self.rows() if r["stage"] == "implement")
        self.assertEqual((stage["measurement_status"], stage["total_tokens"]), ("confirmed", 100))
        # An unsuccessful envelope is insufficient, as is a second exact echo.
        for outputs in ([output(1, wrapped | {"exit_code": 1})],
                        [output(1, wrapped), output(2, begin)]):
            self.log(ROOT, [meta(ROOT), *outputs, count(2, 100), count(3, 130),
                            output(5, end), count(6, 150)])
            self.cli("collect")
            stage = next(r for r in self.rows() if r["stage"] == "implement")
            self.assertEqual(stage["measurement_status"], "unavailable")

    def test_reused_child_turns_keep_their_own_stage_and_terminal(self):
        def turn(start, amount):
            return [event(start, "event_msg", {"type":"task_started"}), count(start+1, amount),
                    event(start+2, "event_msg", {"type":"task_complete"})]
        version = "0.180.0-alpha.5.1"
        self.log(ROOT, [meta(ROOT, version=version)])
        self.log(CHILD, [meta(CHILD, ROOT, version), *turn(1, 10), *turn(6, 30), *turn(12, 60)])
        self.markers([self.boundary("begin", 5), self.boundary("end", 9, status="completed"),
                      self.boundary("begin", 11) | {"stage":"verify"},
                      self.boundary("end", 15, status="completed") | {"stage":"verify"}])
        report = self.cli("collect")
        self.assertEqual(report["total"]["total_tokens"], 100)
        child = {r["stage"]: (r["total_tokens"], r["measurement_status"], r["started_at"], r["ended_at"])
                 for r in self.rows() if r["agent_id"] == CHILD}
        self.assertEqual(child, {"implement": (40, "confirmed", "2026-12-23T05:00:06+00:00",
                                               "2026-12-23T05:00:08+00:00"),
                                 "verify": (60, "confirmed", "2026-12-23T05:00:12+00:00",
                                            "2026-12-23T05:00:14+00:00")})

    def test_reused_child_gap_after_missing_final_counter_is_unattributed(self):
        self.log(ROOT, [meta(ROOT)])
        first_verify = count(13, 50)
        info = first_verify["payload"]["info"]
        info["last_token_usage"] = count(13, 10)["payload"]["info"]["total_token_usage"]
        self.log(CHILD, [meta(CHILD, ROOT), event(6, "event_msg", {"type": "task_started"}),
                         count(7, 20), event(8, "event_msg", {"type": "agent_message"}),
                         event(9, "event_msg", {"type": "task_complete"}),
                         event(12, "event_msg", {"type": "task_started"}), first_verify,
                         event(14, "event_msg", {"type": "task_complete"})])
        self.markers([self.boundary("begin", 4), self.boundary("end", 10, status="completed"),
                      self.boundary("begin", 11) | {"stage": "verify"},
                      self.boundary("end", 19, status="completed") | {"stage": "verify"}])
        report = self.cli("collect")
        self.assertEqual(report["total"]["total_tokens"], 100)
        child = {r["stage"]: r for r in self.rows() if r["agent_id"] == CHILD}
        self.assertEqual(child["implement"]["total_tokens"], 40)
        self.assertIn("final_counter_not_observed", child["implement"]["limitations"])
        self.assertIsNone(child["verify"]["total_tokens"])
        self.assertEqual((child["unattributed"]["total_tokens"], child["unattributed"]["measurement_status"]),
                         (60, "partial"))

    def test_child_turn_crossing_or_overlapping_stages_is_unattributed(self):
        self.log(ROOT, [meta(ROOT)])
        self.log(CHILD, [meta(CHILD, ROOT), event(5, "event_msg", {"type":"task_started"}),
                         count(6, 10), count(10, 30), count(14, 60),
                         event(15, "event_msg", {"type":"task_complete"})])
        for end in (7, 11, 16):
            self.markers([self.boundary("begin", 4), self.boundary("end", end, status="completed"),
                          self.boundary("begin", 9) | {"stage":"verify"},
                          self.boundary("end", 16, status="completed") | {"stage":"verify"}])
            report = self.cli("collect")
            child = {r["stage"]: r for r in self.rows() if r["agent_id"] == CHILD}
            self.assertEqual({stage: r["total_tokens"] for stage, r in child.items()},
                             {"implement": None, "verify": None, "unattributed": 120})
            self.assertEqual(child["unattributed"]["measurement_status"], "partial")
            self.assertEqual(report["total"]["total_tokens"], 120)

    def test_old_or_incomplete_child_turn_metadata_leaves_stage_unavailable(self):
        self.log(ROOT, [meta(ROOT)])
        self.markers([self.boundary("begin", 5), self.boundary("end", 10, status="completed")])
        for start in ([], [event(6, "event_msg", {"type":"task_started", "turn_id":"active"})]):
            terminal = [] if not start else [event(8, "event_msg", {"type":"task_complete", "turn_id":"other"})]
            self.log(CHILD, [meta(CHILD, ROOT), count(2, 10), *start, count(7, 30), *terminal])
            self.cli("collect")
            child = {r["stage"]: r for r in self.rows() if r["agent_id"] == CHILD}
            self.assertEqual(child["implement"]["measurement_status"], "unavailable")
            self.assertIsNone(child["implement"]["total_tokens"])
            self.assertEqual(child["unattributed"]["total_tokens"], 40)

    def test_child_usage_of_open_process_attempt_is_preserved_until_its_root_turn_ends(self):
        self.log(ROOT, [meta(ROOT), event(5, "event_msg", {"type":"task_started"}),
                        count(7, 10), event(8, "event_msg", {"type":"turn_aborted"}),
                        event(12, "event_msg", {"type":"task_started"}), count(13, 30),
                        event(14, "event_msg", {"type":"task_complete"})])
        self.log(CHILD, [meta(CHILD, ROOT), event(6, "event_msg", {"type":"task_started"}),
                         count(7, 10), event(8, "event_msg", {"type":"task_complete"}),
                         event(12, "event_msg", {"type":"task_started"}),
                         count(13, 30), event(14, "event_msg", {"type":"task_complete"})])
        self.markers([self.boundary("begin", 4)])
        self.cli("collect")
        root = {r["stage"]: r["total_tokens"] for r in self.rows() if r["agent_id"] == ROOT}
        self.assertEqual(root, {"implement": 20})
        child = {r["stage"]: r["total_tokens"] for r in self.rows() if r["agent_id"] == CHILD}
        self.assertEqual(child, {"implement": None, "unattributed": 20})

    def test_unconfirmed_decrease_partial_and_model_change(self):
        self.log(ROOT,[meta(ROOT),event(1,"turn_context",{"model":"first","effort":"low"}),count(2,100),
                       event(3,"turn_context",{"model":"second","effort":"high"}),count(4,20),count(5,40),
                       event(6,"event_msg",{"type":"task_complete"})])
        self.markers([self.boundary("begin",0),self.boundary("end",7,status="completed")])
        self.cli("collect")
        row=self.rows()[0]
        self.assertEqual(row["input_tokens"],120)
        self.assertEqual(row["measurement_status"],"partial")
        self.assertEqual(row["observed_models"],["first","second"])
        self.assertIsNone(row["requested_model"])

    def test_native_call_id_alone_does_not_prove_checkpoint(self):
        begin = self.boundary("begin", 1, mode="native", call="stale")
        end = self.boundary("end", 5, mode="native", status="completed")
        failed = dict(chunk_id="chunk", wall_time_seconds=0.1, exit_code=1,
                      original_token_count=50, output=json.dumps(begin))
        self.markers([begin, end])
        unrelated = marker_output(1, begin, "stale", {"unrelated": True})
        for label, outputs in (
            ("single unrelated", [unrelated]),
            ("repeated", [unrelated, marker_output(3, begin, "stale", {"other": True})]),
            ("matching failed envelope", [marker_output(1, begin, "stale", failed)]),
        ):
            with self.subTest(label=label):
                self.log(ROOT, [meta(ROOT), *outputs[:1], count(2, 100), *outputs[1:],
                                count(4, 130), marker_output(5, end), count(5, 150)])
                self.assertEqual(self.cli("collect")["total"]["total_tokens"], 300)
                rows = {r["stage"]: r for r in self.rows()}
                self.assertEqual(rows["implement"]["measurement_status"], "unavailable")
                self.assertIsNone(rows["implement"]["total_tokens"])
                self.assertEqual(rows["unattributed"]["total_tokens"], 300)
        self.log(ROOT, [meta(ROOT), marker_output(1, begin, "stale"), count(2, 100),
                        unrelated, count(4, 130), marker_output(5, end, "stale"), count(5, 150)])
        self.cli("collect")
        stage = next(r for r in self.rows() if r["stage"] == "implement")
        self.assertEqual((stage["total_tokens"], stage["measurement_status"]), (100, "confirmed"))

    def test_malformed_rollout_records_preserve_measured_prefix(self):
        self.markers([self.boundary("begin", 0), self.boundary("end", 7, status="completed")])
        for bad in (None, [], event(3, "event_msg", None),
                    event(3, "event_msg", {"type": "token_count", "info": [1]}),
                    event(3, "event_msg", {"type": "token_count", "info": []}),
                    event(3, "event_msg", {"type": "token_count", "info": {"total_token_usage": "invalid"}}),
                    event(3, "event_msg", {"type": "token_count", "info": {"total_token_usage": []}}),
                    event(3, "turn_context", {"model": [], "effort": {}})):
            with self.subTest(bad=bad):
                self.log(ROOT, [meta(ROOT), event(1, "turn_context", {"model": "pilot", "effort": "low"}),
                                count(2, 100), bad, event(6, "event_msg", {"type": "task_complete"})])
                for _ in range(2):
                    self.cli("collect")
                    row, = self.rows()
                    self.assertEqual((row["total_tokens"], row["measurement_status"]), (200, "partial"))
                    self.assertIn("incomplete_transcript", row["limitations"])
                    self.assertEqual((row["observed_models"], row["observed_reasoning_efforts"]),
                                     (["pilot"], ["low"]))

    def test_unsampled_aborted_child_turn_does_not_credit_next_stage(self):
        self.log(ROOT, [meta(ROOT)])
        self.markers([self.boundary("begin", 4), self.boundary("end", 10, status="completed"),
                      self.boundary("begin", 11) | {"stage": "verify"},
                      self.boundary("end", 19, status="completed") | {"stage": "verify"}])
        abort = [event(6, "event_msg", {"type": "task_started"}),
                 event(7, "event_msg", {"type": "turn_aborted"})]
        empty_complete = [event(8, "event_msg", {"type": "task_started"}),
                          event(9, "event_msg", {"type": "task_complete"})]
        for between in ([], empty_complete):
            with self.subTest(intervening_turn=bool(between)):
                self.log(CHILD, [meta(CHILD, ROOT), *abort, *between,
                                 event(12, "event_msg", {"type": "task_started"}),
                                 count(13, 50), count(14, 60),
                                 event(15, "event_msg", {"type": "task_complete"})])
                self.assertEqual(self.cli("collect")["total"]["total_tokens"], 120)
                child = {r["stage"]: r for r in self.rows() if r["agent_id"] == CHILD}
                self.assertEqual((child["verify"]["total_tokens"], child["verify"]["measurement_status"]),
                                 (20, "partial"))
                self.assertEqual(child["unattributed"]["total_tokens"], 100)

    def test_child_replay_retains_whole_missing_turns(self):
        self.log(ROOT, [meta(ROOT)])
        begin = self.boundary("begin", 4)
        end = self.boundary("end", 16, status="completed")
        def turn(start, amount, model):
            return [event(start, "event_msg", {"type": "task_started"}),
                    event(start, "turn_context", {"model": model, "effort": "low"}),
                    count(start + 1, amount),
                    event(start + 2, "event_msg", {"type": "task_complete"})]
        child_meta = meta(CHILD, ROOT)
        first = turn(6, 20, "first")
        second = turn(11, 50, "second")
        link = dict(kind="agent", stage="implement", attempt=1, thread=CHILD, parent=ROOT,
                    time="2026-12-23T05:00:05Z")
        for markers, surviving in (([begin, end], []), ([begin, link, end], []),
                                   ([begin, end], first)):
            with self.subTest(explicit_link=link in markers, surviving_turn=bool(surviving)):
                self.markers(markers)
                self.log(CHILD, [child_meta, *first, *second])
                self.assertEqual(self.cli("collect")["total"]["total_tokens"], 100)
                self.log(CHILD, [child_meta, *surviving])
                for _ in range(2):
                    self.assertEqual(self.cli("collect")["total"]["total_tokens"], 100)
                    child, = [r for r in self.rows() if r["agent_id"] == CHILD]
                    self.assertEqual((child["stage"], child["measurement_status"]), ("implement", "partial"))
                    self.assertEqual((child["input_tokens"], child["cached_input_tokens"],
                                      child["uncached_input_tokens"], child["output_tokens"]), (50, 25, 25, 50))
                    self.assertIn("source_incomplete_after_collection", child["limitations"])
                    self.assertEqual(child["observed_models"], ["first", "second"])
                    self.assertEqual(child["observed_reasoning_efforts"], ["low"])
        self.markers([begin, self.boundary("begin", 5, attempt=2),
                      self.boundary("end", 15, attempt=2, status="completed"), end])
        self.assertEqual(self.cli("collect")["total"]["total_tokens"], 40)

        self.markers([begin, self.boundary("end", 9, status="completed"),
                      self.boundary("begin", 10) | {"stage": "verify"}, end | {"stage": "verify"}])
        self.log(CHILD, [child_meta, *first, *second])
        self.assertEqual(self.cli("collect")["total"]["total_tokens"], 100)
        self.log(CHILD, [child_meta, *first])
        for _ in range(2):
            self.assertEqual(self.cli("collect")["total"]["total_tokens"], 100)
            child = {r["stage"]: r for r in self.rows() if r["agent_id"] == CHILD}
            self.assertEqual((child["implement"]["total_tokens"], child["implement"]["measurement_status"]),
                             (40, "confirmed"))
            self.assertEqual((child["verify"]["total_tokens"], child["verify"]["measurement_status"]),
                             (60, "partial"))
        self.log(CHILD, [child_meta, *first, *second])
        self.assertEqual(self.cli("collect")["total"]["total_tokens"], 100)
        self.assertTrue(all(r["measurement_status"] == "confirmed"
                            for r in self.rows() if r["agent_id"] == CHILD))

    def test_malformed_process_events_preserve_stdout_and_attempt(self):
        spawn = dict(type="collab_tool_call", tool="spawn_agent", sender_thread_id=ROOT)
        malformed = [
            None, [], [1], 42, True, "text",
            dict(type="thread.started", thread_id=["invalid"]),
            dict(type="thread.started", thread_id="invalid"),
            dict(type="item.completed", item=["invalid"]),
            dict(type="item.completed", item="invalid"),
            dict(type="item.completed", item=dict(spawn, receiver_thread_ids=None)),
            dict(type="item.completed", item=dict(spawn, receiver_thread_ids=42)),
            dict(type="item.completed", item=dict(spawn, receiver_thread_ids={CHILD: True})),
            dict(type="item.completed", item=dict(spawn, receiver_thread_ids=[{}, [], 1, None, "invalid"])),
            dict(type="item.completed", item=dict(spawn, sender_thread_id=[ROOT], receiver_thread_ids=[CHILD])),
        ]
        codex = self.base / "codex"
        for thread in (None, ROOT):
            with self.subTest(thread=thread):
                artifact = self.base / ("T17_started" if thread else "T17_fallback")
                artifact.mkdir()
                events = malformed.copy()
                if thread:
                    events += [dict(type="thread.started", thread_id=thread), *malformed]
                stdout = "plain output\n" + "".join(json.dumps(event) + "\n" for event in events)
                codex.write_text("#!/bin/sh\n" f"cat <<'EVENTS'\n{stdout}EVENTS\nexit 7\n")
                codex.chmod(0o700)
                result = subprocess.run(
                    [executable, str(SCRIPT), "run", "--artifact", str(artifact), "--stage", "implement",
                     "--", str(codex), "exec", "--json"],
                    env=os.environ | {"CODEX_HOME": str(self.base)}, capture_output=True, text=True,
                )
                self.assertEqual(result.returncode, 7, result.stderr)
                self.assertEqual(result.stdout, stdout)
                markers = [json.loads(line) for line in (artifact / "usage-boundaries.jsonl").read_text().splitlines()]
                self.assertEqual([(row["kind"], row["attempt"], row["thread"]) for row in markers],
                                 [("begin", 1, thread), ("end", 1, thread)])
                self.assertEqual(markers[-1]["status"], "failed")
                rows = [json.loads(line) for line in (artifact / "token-usage.jsonl").read_text().splitlines()]
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["measurement_status"], "unavailable")

    def test_process_event_decode_failures_preserve_stdout_and_attempt(self):
        start = dict(type="thread.started", thread_id=ROOT)
        link = dict(type="item.completed", item=dict(type="collab_tool_call", tool="spawn_agent",
                                                    sender_thread_id=ROOT, receiver_thread_ids=[CHILD]))
        valid_events = "".join(json.dumps(event) + "\r\n" for event in (start, link)).encode()
        malformed = {
            "large_int": b"9" * 5000,
            "deep_json": b"[" * 200_000 + b"0" + b"]" * 200_000,
            "invalid_utf8": b'{"text":"\xff"}',
        }
        codex = self.base / "codex"
        for name, event in malformed.items():
            for thread in (None, ROOT):
                with self.subTest(event=name, thread=thread):
                    artifact = self.base / f"{name}_{thread}"
                    artifact.mkdir()
                    stdout = event + b"\r\n" + (valid_events if thread else b"")
                    codex.write_text(f"#!{executable}\nimport sys\nsys.stdout.buffer.write({stdout!r})\n"
                                     "raise SystemExit(7)\n")
                    codex.chmod(0o700)
                    result = subprocess.run(
                        [executable, str(SCRIPT), "run", "--artifact", str(artifact), "--stage", "implement",
                         "--", str(codex), "exec", "--json"],
                        env=os.environ | {"CODEX_HOME": str(self.base), "PYTHONINTMAXSTRDIGITS": "4300"},
                        capture_output=True,
                    )
                    self.assertEqual(result.returncode, 7, result.stderr)
                    self.assertEqual(result.stdout, stdout)
                    markers = [json.loads(line) for line in
                               (artifact / "usage-boundaries.jsonl").read_text().splitlines()]
                    expected = [("begin", 1, thread), ("end", 1, thread)]
                    if thread:
                        expected.insert(1, ("agent", 1, CHILD))
                        self.assertEqual(markers[1]["parent"], ROOT)
                    self.assertEqual([(row["kind"], row["attempt"], row["thread"]) for row in markers], expected)
                    self.assertEqual(markers[-1]["status"], "failed")
                    rows = [json.loads(line) for line in (artifact / "token-usage.jsonl").read_text().splitlines()]
                    row, = [row for row in rows if row["agent_id"] == thread]
                    self.assertEqual(row["measurement_status"], "unavailable")

    def test_rejected_process_begin_does_not_end_open_attempt(self):
        self.markers([self.boundary("begin", 4)])
        markers = self.art / "usage-boundaries.jsonl"
        before = markers.read_bytes()
        codex = self.base / "codex"
        codex.write_text("#!/bin/sh\n"
                         f"printf '%s\\n' '{json.dumps(dict(type='thread.started', thread_id=ROOT))}'\n")
        codex.chmod(0o700)
        command = [executable, str(SCRIPT), "run", "--artifact", str(self.art), "--stage", "implement",
                   "--", str(codex), "exec", "--json"]
        result = subprocess.run(command, env=os.environ | {"CODEX_HOME": str(self.base)},
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("stage already open for this thread", result.stderr)
        self.assertEqual(markers.read_bytes(), before)
        self.assertFalse((self.art / "token-usage.jsonl").exists())

    def test_process_end_cannot_close_replacement_attempt(self):
        codex = self.base / "codex"
        codex.write_text("#!/bin/sh\n"
                         f"printf '%s\\n' '{json.dumps(dict(type='thread.started', thread_id=ROOT))}'\n"
                         'for i in 1 2 3 4 5; do\n'
                         '  [ -f "$WF_TEST_READY" ] && exit 0\n'
                         '  sleep 1\n'
                         'done\nexit 1\n')
        codex.chmod(0o700)
        ready = self.base / "ready"
        env = os.environ | {"CODEX_HOME": str(self.base), "CODEX_THREAD_ID": ROOT, "WF_TEST_READY": str(ready)}
        entry = [executable, str(SCRIPT)]
        args = ["--artifact", str(self.art), "--stage", "implement"]
        with subprocess.Popen([*entry, "run", *args, "--", str(codex), "exec", "--json"],
                              env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as wrapper:
            try:
                self.assertEqual(json.loads(wrapper.stdout.readline())["thread_id"], ROOT)
                subprocess.run([*entry, "end", *args, "--status", "interrupted"],
                               env=env, check=True, capture_output=True)
                replacement = subprocess.run([*entry, "begin", *args], env=env, check=True, capture_output=True)
                self.assertEqual(json.loads(replacement.stdout)["attempt"], 2)
                markers = self.art / "usage-boundaries.jsonl"
                before = markers.read_bytes()
            finally:
                ready.touch()
            _, stderr = wrapper.communicate(timeout=8)
            self.assertEqual(wrapper.returncode, 2, stderr)
            self.assertIn("open attempt changed before process end", stderr)
            self.assertEqual(markers.read_bytes(), before)

if __name__=="__main__":
    unittest.main()
