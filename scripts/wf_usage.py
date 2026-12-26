#!/usr/bin/env python3
"""Local, content-free Codex token accounting for an explicit WF run."""
import argparse
import collections
import datetime as dt
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
from typing import NamedTuple, Optional

FIELDS = ("input_tokens", "cached_input_tokens", "output_tokens",
          "reasoning_output_tokens", "total_tokens")
ID = re.compile(r"[0-9a-fA-F-]{36}")
STAGE = re.compile(r"[a-z][a-z0-9-]*")
VERIFIED_VERSIONS = {"0.144.1", "0.180.0-alpha.5.1"}  # per-thread totals verified by CLI pilots
TERMINALS = {"completed", "failed", "interrupted"}
MARKER_KEY = ("kind", "stage", "attempt", "thread", "time")


class Turn(NamedTuple):
    start: dt.datetime
    end: Optional[dt.datetime]
    status: str
    indices: range
    last_message: Optional[dt.datetime]

def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()

def instant(value):
    if not isinstance(value, str):
        raise ValueError("timestamp must be a string")
    v=dt.datetime.fromisoformat(value.replace("Z","+00:00"))
    if v.tzinfo is None:
        raise ValueError("timestamp must include timezone")
    return v

def read_jsonl(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

def artifact_path(value):
    path=Path(value).absolute()
    if not path.is_dir() or path.resolve()!=path:
        raise ValueError("artifact directory must exist and not contain symlinks")
    return path

def write_jsonl(path, rows):
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=path.parent,
                                     prefix=".usage-",delete=False) as f:
        name=f.name
        try:
            for row in rows:
                f.write(json.dumps(row,ensure_ascii=False,sort_keys=True)+"\n")
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            os.unlink(name)
            raise
    try:
        os.replace(name,path)
    finally:
        if os.path.exists(name):
            os.unlink(name)

def add_marker(artifact, kind, stage, thread, mode, call=None, status=None,
               requested_model=None, requested_effort=None, when=None, expected_attempt=None):
    if not STAGE.fullmatch(stage) or (thread is not None and
                                      (not isinstance(thread,str) or not ID.fullmatch(thread))):
        raise ValueError("invalid stage or thread ID")
    path=artifact/"usage-boundaries.jsonl"
    lock=artifact/".usage.lock"
    if path.is_symlink() or lock.is_symlink():
        raise ValueError("usage files may not be symlinks")
    with lock.open("a",encoding="utf-8") as guard:
        fcntl.flock(guard, fcntl.LOCK_EX)
        rows=read_jsonl(path)
        # CODEX_TOOL_CALL_ID may be stale/reused inside code-mode. Match the
        # exact emitted marker in the transcript, never dedupe by this env var.
        starts=[r for r in rows if r["kind"]=="begin" and r["stage"]==stage]
        finished={r["attempt"] for r in rows if r["kind"]=="end" and r["stage"]==stage}
        open_attempts=[r for r in starts if r["attempt"] not in finished and r["thread"]==thread]
        if kind=="begin":
            if open_attempts:
                if len(open_attempts)!=1 or not thread or mode!="native":
                    raise ValueError("stage already open for this thread; cannot prove interrupted attempt")
                previous=open_attempts[0]
                home=Path(os.environ.get("CODEX_HOME",Path.home()/".codex"))/"sessions"
                matches=list(home.glob(f"*/*/*/rollout-*-{thread}.jsonl"))
                meta=session_metadata(matches[0]) if len(matches)==1 else None
                prior_turn=enclosing_turn(timeline(meta),instant(previous["time"])) if meta else None
                if not prior_turn or not prior_turn.end or prior_turn.end>=instant(when or now()):
                    raise ValueError("stage already open; prior turn has no proved terminal event")
                recovered_status=prior_turn.status if prior_turn.status in ("failed","interrupted") else "unknown"
                rows.append(dict(kind="end",stage=stage,attempt=previous["attempt"],thread=thread,
                                 mode="recovered",call=None,time=prior_turn.end.isoformat(),status=recovered_status))
            attempt=max((r["attempt"] for r in starts),default=0)+1
        else:
            if len(open_attempts)!=1 or status not in TERMINALS:
                raise ValueError("end requires exactly one matching open attempt and terminal status")
            attempt=open_attempts[0]["attempt"]
            if expected_attempt is not None and attempt!=expected_attempt:
                raise ValueError("open attempt changed before process end")
        row=dict(kind=kind,stage=stage,attempt=attempt,thread=thread,mode=mode,call=call,
                 time=when or now(),status=status,requested_model=requested_model,
                 requested_effort=requested_effort)
        write_jsonl(path,rows+[row])
        return row

def add_agent_link(artifact,begin,parent,child):
    if not ID.fullmatch(parent or "") or not ID.fullmatch(child or "") or parent==child:
        return
    lock=artifact/".usage.lock"
    path=artifact/"usage-boundaries.jsonl"
    if lock.is_symlink() or path.is_symlink():
        raise ValueError("usage files may not be symlinks")
    with lock.open("a",encoding="utf-8") as guard:
        fcntl.flock(guard,fcntl.LOCK_EX)
        rows=read_jsonl(path)
        if any(r["kind"]=="agent" and r["thread"]==child and r["stage"]==begin["stage"] and r["attempt"]==begin["attempt"] for r in rows):
            return
        write_jsonl(path,rows+[dict(kind="agent",stage=begin["stage"],attempt=begin["attempt"],
                                    thread=child,parent=parent,time=now())])

def session_metadata(path):
    try:
        with path.open(encoding="utf-8") as f:
            first=json.loads(f.readline())
        if first.get("type")!="session_meta":
            return None
        p=first["payload"]
        if not ID.fullmatch(p.get("id","")):
            return None
        src=p.get("source")
        parent=src.get("subagent",{}).get("thread_spawn",{}).get("parent_thread_id") if isinstance(src,dict) else None
        if parent is not None and not ID.fullmatch(parent):
            return None
        instant(first["timestamp"])
        version=p.get("cli_version")
        return dict(thread=p["id"],parent=parent,version=version if isinstance(version,str) else None,
                    time=first["timestamp"],path=path)
    except (OSError,ValueError,KeyError,TypeError,AttributeError):
        return None

def locate_sessions(root, roots, markers):
    """Match exact filenames; inspect only metadata of possible children."""
    sessions={}
    for thread in roots:
        if not thread or not ID.fullmatch(thread):
            continue
        matches=list(root.glob(f"*/*/*/rollout-*-{thread}.jsonl"))
        if len(matches)==1:
            info=session_metadata(matches[0])
            if info and info["thread"]==thread:
                sessions[thread]=info
    # Child starts can be found from parent metadata without reading any other
    # thread's prompts. Bound candidate days by the run's recorded time window.
    if not markers:
        return sessions
    dates=[instant(m["time"]).date() for m in markers]
    earliest=min(dates)-dt.timedelta(days=1)
    latest=max(dates)+dt.timedelta(days=1)
    if (latest-earliest).days>366:
        raise ValueError("usage run exceeds one year; split the run")
    children={}
    day=earliest
    while day<=latest:
        for p in (root/day.strftime("%Y/%m/%d")).glob("rollout-*.jsonl"):
            info=session_metadata(p)
            if info and info["parent"]:
                tid=info["thread"]
                if tid in children:
                    children[tid]=None  # ambiguous: never choose arbitrarily
                else:
                    children[tid]=info
        day+=dt.timedelta(days=1)
    while True:
        additions={k:v for k,v in children.items() if v and k not in sessions and v["parent"] in sessions}
        if not additions:
            break
        sessions.update(additions)
    return sessions

def marker_keys(text, stamp, unwrap=True):
    for line in text.splitlines():
        try:
            marker = json.loads(line)
            if not isinstance(marker, dict):
                continue
            if {"chunk_id", "wall_time_seconds", "exit_code", "original_token_count", "output"} <= marker.keys():
                if unwrap and type(marker["exit_code"]) is int and marker["exit_code"] == 0 and isinstance(marker["output"], str):
                    yield from marker_keys(marker["output"], stamp, unwrap=False)
            elif marker.get("kind") in ("begin", "end"):
                if dt.timedelta(0) <= stamp - instant(marker["time"]) <= dt.timedelta(seconds=30):
                    key = tuple(marker[name] for name in MARKER_KEY)
                    if all(type(value) in (str, int, type(None)) for value in key):
                        yield key
        except (ValueError, KeyError, TypeError, AttributeError):
            continue


def timeline(meta):
    """Parse only approved metadata fields. Never persist contents or tool output."""
    ticks=[]
    context=(None,None)
    previous={k:0 for k in FIELDS}
    broken=False
    terminal=None
    turns=[]
    active_start=None
    active_id=None
    first_index=0
    last_message=None
    marker_outputs=collections.defaultdict(list)
    try:
        with meta["path"].open(encoding="utf-8") as f:
            for line in f:
                try:
                    row=json.loads(line)
                    if (not isinstance(row,dict) or not isinstance(row.get("payload"),dict) or
                            not isinstance(row.get("type"),str)):
                        broken=True
                        continue
                    p=row["payload"]
                    stamp=instant(row["timestamp"])
                except (ValueError,KeyError,TypeError):
                    broken=True
                    continue
                kind=p.get("type")
                if row.get("type")=="turn_context":
                    model,effort=p.get("model"),p.get("effort")
                    context=tuple(v if isinstance(v,str) else None for v in (model,effort))
                    broken |= any(v is not None and not isinstance(v,str) for v in (model,effort))
                elif row.get("type")=="response_item" and kind in ("function_call_output","custom_tool_call_output"):
                    output=p.get("output")
                    texts=[output] if isinstance(output,str) else [
                        x.get("text","") for x in output if isinstance(x,dict)] if isinstance(output,list) else []
                    for text in texts:
                        if isinstance(text, str):
                            for key in marker_keys(text, stamp):
                                marker_outputs[key].append(len(ticks))
                elif row.get("type")=="event_msg" and kind=="task_started":
                    if active_start is not None:
                        turns.append(Turn(active_start,None,"unknown",range(first_index,len(ticks)),last_message))
                    terminal=None
                    last_message=None
                    active_start=stamp
                    active_id=p.get("turn_id")
                    first_index=len(ticks)
                elif row.get("type")=="event_msg" and kind=="agent_message":
                    last_message=stamp
                elif row.get("type")=="event_msg" and kind in ("task_complete","turn_aborted","error"):
                    if active_id and p.get("turn_id") and active_id!=p["turn_id"]:
                        continue
                    terminal=("completed" if kind=="task_complete" else "interrupted" if kind=="turn_aborted" else "failed",stamp)
                    if active_start is not None and kind!="error":
                        turns.append(Turn(active_start,stamp,terminal[0],range(first_index,len(ticks)),last_message))
                        active_start=None
                        active_id=None
                elif kind=="token_count" and row.get("type")=="event_msg":
                    info=p.get("info")
                    if info is not None and not isinstance(info,dict):
                        broken=True
                        continue
                    if not info:
                        continue  # rate-limit-only event, no usage evidence
                    raw=info.get("total_token_usage")
                    if raw is not None and not isinstance(raw,dict):
                        broken=True
                        continue
                    raw=raw or {}
                    values={k:raw.get(k) if type(raw.get(k)) is int and raw[k]>=0 else None for k in FIELDS}
                    uncertain=False
                    reset=all(values.get(k)==0 for k in ("input_tokens","cached_input_tokens","output_tokens","total_tokens"))
                    delta={}
                    for k,total in values.items():
                        old=previous[k]
                        if total is None or old is None:
                            delta[k]=None
                            uncertain |= k!="reasoning_output_tokens"
                        elif total>=old:
                            delta[k]=total-old
                        elif reset and total==0:
                            delta[k]=0  # whole counter observed reset to zero
                        else:
                            delta[k]=None  # decrease without a proved reset
                            uncertain=True
                    if values["input_tokens"] is not None and values["cached_input_tokens"] is not None and values["cached_input_tokens"]>values["input_tokens"]:
                        delta["cached_input_tokens"]=None
                        uncertain=True
                    previous=values
                    ticks.append((stamp,delta,context,uncertain))
    except OSError:
        broken=True
    if active_start is not None:
        turns.append(Turn(active_start,None,"unknown",range(first_index,len(ticks)),last_message))
    return dict(ticks=ticks,marker_outputs=marker_outputs,turns=turns,started=turns[0].start if turns else instant(meta["time"]),
                terminal=terminal,broken=broken,last_message=last_message)

def enclosing_turn(data,stamp):
    turn = next((turn for turn in reversed(data["turns"]) if turn.start <= stamp), None)
    return turn if turn and (turn.end is None or stamp <= turn.end) else None

def attempt_turn(data, begin):
    start = instant(begin["time"])
    turn = enclosing_turn(data, start)
    # Process markers can precede the CLI's turn start.
    if turn is None and begin["mode"] == "process":
        turn = next((t for t in data["turns"] if t.start >= start), None)
    return turn

def observed_turn_end(data, turn):
    if turn.end is not None:
        return turn.end
    return data["ticks"][turn.indices[-1]][0] if turn.indices else turn.start

def root_interval(begin,end,timeline_):
    ticks=timeline_["ticks"]
    if begin["mode"]=="process":
        start=instant(begin["time"])
        if not end:
            turn=attempt_turn(timeline_,begin)
            return ([i for i in turn.indices if start<=ticks[i][0]] if turn else []),bool(turn)
        finish=instant(end["time"])
        return [i for i,t in enumerate(ticks) if start<=t[0]<=finish],True
    # A marker is a tool call. The next counter includes the request that
    # produced that call, so it belongs to the preceding phase, not the next one.
    def checkpoint(marker):
        if not marker: return None
        key=tuple(marker[k] for k in MARKER_KEY)
        matches=timeline_["marker_outputs"].get(key,[])
        return matches[0] if len(matches)==1 else None
    begin_ix=checkpoint(begin)
    if begin_ix is None or begin_ix>=len(ticks):
        return [],False
    end_ix=checkpoint(end)
    exact=end_ix is not None and begin_ix<end_ix<len(ticks)
    if end_ix is not None and end_ix<=begin_ix:
        return [],False
    if exact:
        return list(range(begin_ix+1,end_ix+1)),True
    # Never consume unrelated later turns after an unresolved/aborted boundary.
    turn=enclosing_turn(timeline_,instant(begin["time"]))
    upper=instant(end["time"]) if end else turn.end if turn else None
    if upper is None:
        return [],False
    return [i for i in range(begin_ix+1,len(ticks)) if ticks[i][0]<=upper],False


def child_intervals(data, windows, snapshots):
    """Claim whole turns and preserve ambiguous increments once as overhead."""
    ticks = data["ticks"]
    turns = data["turns"]
    attributed = collections.defaultdict(list)
    uncertain = set()
    observed = set()
    covered = set()
    recovered = {}
    bridged = {}
    missing_tails = []
    for index, turn in enumerate(turns):
        covered.update(turn.indices)
        next_start = turns[index+1].start if index+1 < len(turns) else None
        last_tick = ticks[turn.indices[-1]][0] if turn.indices else turn.start
        upper = max(turn.end or next_start or last_tick, last_tick)
        if turn.indices:
            if missing_tails and turns[index-1].indices.stop == turn.indices.start:
                bridged[turn.indices[0]] = missing_tails
            missing_tails = []
        if turn.status != "completed" or (turn.last_message and
                                          (not turn.indices or last_tick < turn.last_message)):
            missing_tails.append(turn)
        matches = [i for i, (_, _, low, high) in enumerate(windows)
                   if turn.start <= high and low <= upper]
        if not matches:
            continue
        first = matches[0]
        begin, end, low, high = windows[first]
        if len(matches) == 1 and end and turn.end and low <= turn.start and upper <= high:
            attributed[first].append(turn)
        else:
            snapshot = snapshots.get((begin["stage"], begin["attempt"]))
            if len(matches) == 1 and end and turn.end is None and next_start is None and snapshot:
                prior_start = instant(snapshot["started_at"])
                prior_end = instant(snapshot["ended_at"])
                prior_turns = attributed.get(first)
                stage_start = prior_turns[0].start if prior_turns else turn.start
                if low <= prior_start == stage_start <= turn.start <= upper <= prior_end <= high:
                    # The surviving prefix fits the same exclusive historical turn window.
                    attributed[first].append(turn)
                    recovered[first] = snapshot["ended_at"]
                    uncertain.add(first)
                    continue
            low = min(windows[i][2] for i in matches)
            observed.update(i for i in turn.indices if ticks[i][0] >= low)
            uncertain.update(matches)
    for i, (_, _, low, high) in enumerate(windows):
        orphaned = {j for j, tick in enumerate(ticks) if j not in covered and low <= tick[0] <= high}
        if orphaned or (not turns and low <= data["started"] <= high):
            observed.update(orphaned)
            uncertain.add(i)
    # A transcript may end before an entire previously measured turn. Reuse
    # that snapshot only when the surviving data is a prefix and the saved
    # bounds still identify a single attempt.
    observed_end = max(data["started"], data["last_message"] or data["started"],
                       max((tick[0] for tick in ticks), default=data["started"]),
                       max((observed_turn_end(data, turn) for turn in turns), default=data["started"]))
    for i, (begin, end, low, high) in enumerate(windows):
        snapshot = snapshots.get((begin["stage"], begin["attempt"]))
        if not end or not snapshot or i in recovered:
            continue
        prior_start = instant(snapshot["started_at"])
        prior_end = instant(snapshot["ended_at"])
        if not low <= prior_start <= prior_end <= high or any(
                i != j and other_low <= prior_end and prior_start <= other_high
                for j, (_, _, other_low, other_high) in enumerate(windows)):
            continue
        stage_turns = attributed.get(i)
        metadata_only = not turns and not ticks and observed_end <= prior_start
        prefix = i not in uncertain and (
            observed_end < prior_start or
            (stage_turns and stage_turns[0].start == prior_start and observed_end < prior_end))
        if metadata_only or prefix:
            recovered[i] = snapshot["ended_at"]
            uncertain.add(i)
    plans = []
    for i in sorted(attributed.keys() | uncertain):
        begin, end, _, _ = windows[i]
        stage_turns = attributed[i]
        indices = []
        for turn in stage_turns:
            for j in turn.indices:
                # A cumulative step across an unsampled tail has no proved
                # stage split. Keep the entire increment exactly once.
                if any(t not in stage_turns for t in bridged.get(j, ())):
                    observed.add(j)
                    uncertain.add(i)
                else:
                    indices.append(j)
        summary = data | {"terminal": None}
        if stage_turns:
            final = stage_turns[-1]
            summary.update(started=stage_turns[0].start, terminal=(final.status, final.end) if final.end else None,
                           last_message=final.last_message,
                           interrupted_turn=any(t.indices and t.status != "completed" for t in stage_turns))
        if i in recovered and not any(j in observed for turn in stage_turns for j in turn.indices):
            summary["snapshot_end"] = recovered[i]
        plans.append((begin, end, summary, indices, i not in uncertain))
    return plans, observed


def usage_row(artifact,begin,end,meta,data,indices,exact,child=False):
    ticks=[data["ticks"][i] for i in indices] if data else []
    reasons=[]
    if not exact: reasons.append("boundary_unconfirmed")
    if not ticks: reasons.append("no_confirmed_counter")
    if data and data["broken"]: reasons.append("incomplete_transcript")
    if any(t[3] for t in ticks): reasons.append("missing_field_or_unproved_reset")
    status=end["status"] if end else "unknown"
    end_time=end["time"] if end else None
    if child:
        terminal=data["terminal"] if data else None
        if terminal and (not end or terminal[1]<=instant(end["time"])):
            status,end_time=terminal[0],terminal[1].isoformat()
        else:
            status="unknown"
    if status!="completed" or (child and data and data.get("interrupted_turn")):
        reasons.append("attempt_not_confirmed_complete")
    elif not child and begin["mode"]=="process" and (not data or not data["terminal"] or data["terminal"][0]!="completed"):
        reasons.append("final_turn_not_confirmed")
    if status=="completed" and data and (child or begin["mode"]=="process") and ticks and data["last_message"] and ticks[-1][0]<data["last_message"]:
        reasons.append("final_counter_not_observed")
    totals={}
    for k in FIELDS:
        known=[t[1][k] for t in ticks if t[1][k] is not None]
        totals[k]=sum(known) if known else None
    if totals["input_tokens"] is not None and totals["cached_input_tokens"] is not None and all(t[1]["input_tokens"] is not None and t[1]["cached_input_tokens"] is not None and t[1]["cached_input_tokens"]<=t[1]["input_tokens"] for t in ticks):
        totals["uncached_input_tokens"]=totals["input_tokens"]-totals["cached_input_tokens"]
    else:
        totals["uncached_input_tokens"]=None
    # reasoning_output_tokens is optional and included in output_tokens.
    required=("input_tokens","cached_input_tokens","output_tokens","total_tokens")
    if ticks and any(t[1][k] is None for t in ticks for k in required) and "missing_field_or_unproved_reset" not in reasons:
        reasons.append("missing_field_or_unproved_reset")
    row=dict(schema=1,task_id=artifact.name,run_id=artifact.name,stage=begin["stage"],attempt=begin["attempt"],
             agent_id=meta["thread"] if meta else begin.get("thread"),parent_agent_id=meta.get("parent") if meta else None,
             started_at=data["started"].isoformat() if child and data and indices else begin["time"],ended_at=end_time,
             status=status,measurement_status="unavailable" if not ticks else "partial" if reasons else "confirmed",
             limitations=reasons,cli_version=meta.get("version") if meta else None,
             requested_model=begin.get("requested_model") if not child else None,
             requested_reasoning_effort=begin.get("requested_effort") if not child else None,
             observed_models=sorted({t[2][0] for t in ticks if t[2][0]}),
             observed_reasoning_efforts=sorted({t[2][1] for t in ticks if t[2][1]}),
             provider_response_model=None,start_context_tokens=None)
    return row|totals

def collect(artifact,sessions_root):
    lock=artifact/".usage.lock"
    if lock.is_symlink() or (artifact/"usage-boundaries.jsonl").is_symlink():
        raise ValueError("usage inputs may not be symlinks")
    with lock.open("a",encoding="utf-8") as guard:
        fcntl.flock(guard,fcntl.LOCK_EX)
        return collect_locked(artifact,sessions_root)

def collect_locked(artifact,sessions_root):
    markers=read_jsonl(artifact/"usage-boundaries.jsonl")
    marker_hash=hashlib.sha256(json.dumps(markers,sort_keys=True).encode()).hexdigest()
    output=artifact/"token-usage.jsonl"
    if output.is_symlink(): raise ValueError("usage output may not be symlink")
    previous=read_jsonl(output)
    snapshots=collections.defaultdict(dict)
    for prior in previous:
        if (prior.get("marker_hash")==marker_hash and prior.get("parent_agent_id") and
                prior.get("ended_at") and (prior["measurement_status"]=="confirmed" or
                "source_incomplete_after_collection" in prior["limitations"])):
            snapshots[prior["agent_id"]][(prior["stage"],prior["attempt"])]=prior
    starts=[m for m in markers if m["kind"]=="begin"]
    ends={(m["stage"],m["attempt"]):m for m in markers if m["kind"]=="end"}
    roots={m["thread"] for m in starts if m.get("thread")}
    sessions=locate_sessions(sessions_root,roots,markers)
    data={k:timeline(v) for k,v in sessions.items()}
    rows=[]
    assigned=collections.defaultdict(set)
    plans=[]
    child_windows=collections.defaultdict(list)
    child_overhead={}
    for begin in starts:
        end=ends.get((begin["stage"],begin["attempt"]))
        thread=begin.get("thread")
        meta=sessions.get(thread)
        d=data.get(thread)
        ids,exact=root_interval(begin,end,d) if d else ([],False)
        plans.append((begin,end,meta,d,ids,exact,False))
        # Discover descendants through recorded parent IDs before matching turns.
        family={thread}
        while True:
            children={k for k,m in sessions.items() if m["parent"] in family and k not in family}
            if not children: break
            family.update(children)
        start=instant(begin["time"])
        turn=attempt_turn(d,begin) if d and not end else None
        finish=instant(end["time"]) if end else start
        if turn:
            finish=observed_turn_end(d,turn)
        for child_id in sorted(family-{thread}):
            child_windows[child_id].append((begin,end,start,finish))
    for thread,windows in child_windows.items():
        linked_snapshots={key: row for key,row in snapshots[thread].items()
                          if row["parent_agent_id"]==sessions[thread]["parent"]}
        intervals,child_overhead[thread]=child_intervals(data[thread],windows,linked_snapshots)
        plans.extend((b,e,sessions[thread],d,ids,exact,True) for b,e,d,ids,exact in intervals)
    claims=collections.Counter((m["thread"],i) for _,_,m,_,ids,_,_ in plans if m for i in ids)
    recovered_rows={}
    for begin,end,meta,d,ids,exact,child in plans:
        tid=meta["thread"] if meta else begin.get("thread")
        unique=[i for i in ids if claims[(tid,i)]==1 and i not in child_overhead.get(tid,())]
        assigned[tid].update(unique)
        row=usage_row(artifact,begin,end,meta,d,unique,exact and len(unique)==len(ids),child=child)
        if child and d.get("snapshot_end") and len(unique)==len(ids):
            recovered_rows[(row["stage"],row["attempt"],tid)]=d["snapshot_end"]
        rows.append(row)
    seen={(row["stage"],row["attempt"],row["agent_id"]) for row in rows}
    for m in markers:
        if m["kind"]!="agent" or (m["stage"],m["attempt"],m["thread"]) in seen:
            continue
        begin=next((x for x in starts if (x["stage"],x["attempt"])==(m["stage"],m["attempt"])),None)
        if begin:
            missing=dict(thread=m["thread"],parent=m["parent"],version=None)
            row=usage_row(artifact,begin,ends.get((m["stage"],m["attempt"])),missing,None,[],False,child=True)
            row["limitations"].append("linked_child_transcript_unavailable_or_unconfirmed")
            rows.append(row)
            seen.add((m["stage"],m["attempt"],m["thread"]))
    # Preserve confirmed unallocated usage only inside the run's measured time
    # range, without silently including prior unrelated work in a reused thread.
    for thread,d in data.items():
        windows=[]
        for begin,end,meta,_,_,_,child in plans:
            if child or not meta or meta["thread"]!=thread:
                continue
            if not end and begin["mode"]=="process":
                continue  # The process interval already covers its observed turn.
            low=instant(begin["time"])
            high=instant(end["time"]) if end else None
            if begin["mode"]=="native":
                first=enclosing_turn(d,low)
                last=enclosing_turn(d,high) if high else first
                if first: low=first.start
                if last and last.end: high=last.end
            if high is None:
                # Incomplete attempts have observed counters only up to their
                # first enclosing turn; don't sweep later sessions.
                turn=enclosing_turn(d,low)
                high=observed_turn_end(d,turn) if turn else low
            windows.append((low,high))
        overhead=child_overhead.get(thread,())
        ids=[i for i,t in enumerate(d["ticks"]) if i not in assigned[thread] and
             (i in overhead or claims[(thread,i)]>1 or any(a<=t[0]<=b for a,b in windows))]
        if ids:
            b=dict(stage="unattributed",attempt=0,thread=thread,time=d["ticks"][ids[0]][0].isoformat())
            e=dict(status="unknown",time=d["ticks"][ids[-1]][0].isoformat())
            rows.append(usage_row(artifact,b,e,sessions[thread],d,ids,False))
    # A deleted/rotated transcript must not erase already recorded counts.
    # Retain the last observed snapshot only when its source is unavailable;
    # never use it to override a new attribution conflict.
    key=lambda r:(r["stage"],r["attempt"],r["agent_id"])
    current={key(r):r|{"marker_hash":marker_hash} for r in rows}
    for prior in previous:
        tid=prior.get("agent_id")
        retained_fields=FIELDS+("uncached_input_tokens",)
        if not tid or not any(prior.get(k) is not None for k in retained_fields):
            continue
        k=key(prior)
        fresh=current.get(k)
        unavailable=tid not in sessions
        same_markers=prior.get("marker_hash")==marker_hash
        source_incomplete=(same_markers and fresh and fresh["measurement_status"]!="confirmed"
                           and not child_overhead.get(tid)
                           and (not fresh["parent_agent_id"] or "boundary_unconfirmed" not in fresh["limitations"])
                           and (data[tid]["broken"] or not data[tid]["ticks"] or
                                "final_counter_not_observed" in fresh["limitations"] or
                                "final_turn_not_confirmed" in fresh["limitations"])) if tid in sessions else False
        lost_fields=[field for field in retained_fields if prior.get(field) is not None and
                     (fresh is None or fresh.get(field) is None or fresh[field]<prior[field])]
        if k in recovered_rows or ((unavailable or source_incomplete) and lost_fields):
            reason="source_unavailable_after_collection" if unavailable else "source_incomplete_after_collection"
            if fresh and not unavailable:
                # Incomplete re-read of unchanged markers: preserve confirmed
                # lower bounds separately; do not invent totals for missing fields.
                fresh["limitations"]=sorted(set(fresh["limitations"]+[reason]))
                fresh["measurement_status"]="partial"
                if k in recovered_rows:
                    fresh["started_at"],fresh["ended_at"]=prior["started_at"],recovered_rows[k]
                for field in lost_fields:
                    fresh[field]=prior[field]
                for field in ("observed_models","observed_reasoning_efforts"):
                    fresh[field]=sorted(set(fresh[field]) | set(prior[field]))
                current[k]=fresh
            else:
                prior["limitations"]=sorted(set(prior.get("limitations",[])+[reason]))
                current[k]=prior
    write_jsonl(output,list(current.values()))
    return report(artifact)

def report(artifact):
    path=artifact/"token-usage.jsonl"
    if path.is_symlink(): raise ValueError("usage file may not be symlink")
    rows=read_jsonl(path)
    sums=collections.defaultdict(list)
    for row in rows:
        for category in ("stage","agent_id","observed_models","observed_reasoning_efforts"):
            key=json.dumps([category,row[category]],ensure_ascii=False,sort_keys=True)
            sums[key].append(row)
        sums[json.dumps(["stage_attempt",row["stage"],row["attempt"]],ensure_ascii=False)].append(row)
    def aggregate(group):
        known_fields={}
        for k in FIELDS+("uncached_input_tokens",):
            vals=[r[k] for r in group if r.get(k) is not None]
            known_fields[k]=sum(vals) if vals else None
        independent=len({r["agent_id"] for r in group})<=1 or all(r.get("cli_version") in VERIFIED_VERSIONS for r in group)
        if not independent:
            known_fields={k:None for k in known_fields}
        return dict(records=len(group),partial=not independent or any(r["measurement_status"]!="confirmed" for r in group),**known_fields)
    independent=all(r.get("cli_version") in VERIFIED_VERSIONS for r in rows)
    return {"run_id":artifact.name,"records":len(rows),
            "total":aggregate(rows) if rows and independent else None,
            "aggregation":"verified_per_thread" if rows and independent else "unconfirmed_thread_independence",
            "groups":[{"group":json.loads(k),**aggregate(v)} for k,v in sorted(sums.items())]}

def run_process(args,artifact):
    command=args.command
    if command and command[0]=="--": command=command[1:]
    if len(command)<2 or Path(command[0]).name!="codex" or command[1]!="exec" or "--json" not in command:
        raise ValueError("run requires an explicit codex exec --json command")
    started=now()
    begin=None
    process=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE)
    interrupted=False
    def interrupt(_signum,_frame):
        nonlocal interrupted
        interrupted=True
        if process.poll() is None:
            process.send_signal(signal.SIGINT)
    old=signal.signal(signal.SIGINT,interrupt)
    oldterm=signal.signal(signal.SIGTERM,interrupt)
    try:
        assert process.stdout is not None
        for line in process.stdout:
            try:
                event=json.loads(line.decode("utf-8"))
            except (ValueError,RecursionError):
                event=None
            if isinstance(event,dict):
                thread=event.get("thread_id")
                if event.get("type")=="thread.started" and begin is None and isinstance(thread,str) and ID.fullmatch(thread):
                    begin=add_marker(artifact,"begin",args.stage,thread,"process",when=started,
                                     requested_model=args.requested_model,requested_effort=args.requested_effort)
                elif begin and event.get("type")=="item.completed":
                    item=event.get("item")
                    if isinstance(item,dict) and item.get("type")=="collab_tool_call" and item.get("tool")=="spawn_agent":
                        parent=item.get("sender_thread_id")
                        children=item.get("receiver_thread_ids")
                        if isinstance(parent,str) and isinstance(children,list):
                            for child in children:
                                if isinstance(child,str):
                                    add_agent_link(artifact,begin,parent,child)
            sys.stdout.buffer.write(line)
            sys.stdout.buffer.flush()
        rc=process.wait()
        if begin is None:
            begin=add_marker(artifact,"begin",args.stage,None,"process",when=started,
                             requested_model=args.requested_model,requested_effort=args.requested_effort)
    finally:
        if process.poll() is None:
            process.terminate()
            try: process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        signal.signal(signal.SIGINT,old)
        signal.signal(signal.SIGTERM,oldterm)
        if begin is not None:
            add_marker(artifact,"end",args.stage,begin["thread"],"process",expected_attempt=begin["attempt"],
                       status="interrupted" if interrupted else "completed" if process.returncode==0 else "failed")
            try:
                collect(artifact,Path(os.environ.get("CODEX_HOME",Path.home()/".codex"))/"sessions")
            except (OSError,ValueError,KeyError) as exc:
                print(f"WF usage collection incomplete: {exc}",file=sys.stderr)
    return rc

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="action",required=True)
    for name in ("begin","end","run","collect","report"):
        p=sub.add_parser(name)
        p.add_argument("--artifact",required=True)
        if name in ("begin","end","run"):
            p.add_argument("--stage",required=True)
        if name in ("begin","run"):
            p.add_argument("--requested-model")
            p.add_argument("--requested-effort")
        if name=="end":
            p.add_argument("--status",choices=sorted(TERMINALS),required=True)
        if name=="collect":
            p.add_argument("--sessions-root",type=Path,default=Path(os.environ.get("CODEX_HOME",Path.home()/".codex"))/"sessions")
        if name=="run":
            p.add_argument("command",nargs=argparse.REMAINDER)
    args=parser.parse_args()
    artifact=artifact_path(args.artifact)
    if args.action=="run":
        return run_process(args,artifact)
    if args.action in ("begin","end"):
        row=add_marker(artifact,args.action,args.stage,os.environ.get("CODEX_THREAD_ID"),"native",
                       call=os.environ.get("CODEX_TOOL_CALL_ID"),status=getattr(args,"status",None),
                       requested_model=getattr(args,"requested_model",None),requested_effort=getattr(args,"requested_effort",None))
        print(json.dumps(row,ensure_ascii=False))
    else:
        print(json.dumps(collect(artifact,args.sessions_root) if args.action=="collect" else report(artifact),ensure_ascii=False))
    return 0

if __name__=="__main__":
    try:
        raise SystemExit(main())
    except (OSError,ValueError,KeyError) as exc:
        print(f"WF usage unavailable: {exc}",file=sys.stderr)
        raise SystemExit(2)
