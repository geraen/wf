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

def meta(thread, parent=None):
    return event(0, "session_meta", {"id": thread, "cli_version": "0.144.1", "source":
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
        self.log(ROOT,[meta(ROOT),event(1,"response_item",{"type":"function_call_output","call_id":"start"}),
                       count(2,100),count(3,130),count(4,150),count(5,150),
                       count(6,0),count(7,20),
                       event(8,"response_item",{"type":"function_call_output","call_id":"end"}),count(9,20)])
        self.markers([self.boundary("begin",1,mode="native",call="start"),
                      self.boundary("end",8,mode="native",call="end",status="completed")])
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
        self.log(ROOT,[meta(ROOT),event(1,"response_item",{"type":"function_call_output","call_id":"b1"}),count(2,100),
                       event(3,"response_item",{"type":"function_call_output","call_id":"b2"}),count(4,130),
                       event(5,"response_item",{"type":"function_call_output","call_id":"e1"}),count(6,150),
                       event(7,"response_item",{"type":"function_call_output","call_id":"e2"}),count(8,180)])
        self.markers([self.boundary("begin",1,mode="native",call="b1"),self.boundary("begin",3,attempt=2,mode="native",call="b2"),
                      self.boundary("end",5,mode="native",call="e1",status="completed"),
                      self.boundary("end",7,attempt=2,mode="native",call="e2",status="completed")])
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
        self.log(ROOT,[meta(ROOT), event(1,"event_msg",{"type":"task_started"}),
                       event(2,"response_item",{"type":"function_call_output","call_id":"start"}),count(3,100),
                       count(4,130),event(5,"event_msg",{"type":"turn_aborted"})])
        self.markers([self.boundary("begin",2,mode="native",call="start")])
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

if __name__=="__main__":
    unittest.main()
