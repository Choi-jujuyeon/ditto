"""Transactional persistence for CMO proposals, receipts and leased evaluation jobs."""

import base64
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import sqlite3
from threading import Lock
import time
from uuid import uuid4


class StoreError(Exception):
    def __init__(self, status, code, message, retryable=False):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.retryable = retryable


def _missing():
    return StoreError(404, "NOT_FOUND", "요청한 항목을 찾을 수 없습니다.")


def _json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True, allow_nan=False)


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _url(proposal_id, evaluation_id):
    return f"/api/v1/admin/proposals/{proposal_id}/evaluations/{evaluation_id}"


_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS cmo_metadata (
        name TEXT PRIMARY KEY, value TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS cmo_proposals (
        brand_id TEXT NOT NULL, proposal_id TEXT NOT NULL, idea TEXT NOT NULL,
        version INTEGER NOT NULL, status TEXT NOT NULL, title TEXT NOT NULL,
        created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
        PRIMARY KEY (brand_id, proposal_id))""",
    """CREATE TABLE IF NOT EXISTS cmo_brief_versions (
        brand_id TEXT NOT NULL, proposal_id TEXT NOT NULL, version INTEGER NOT NULL,
        payload TEXT NOT NULL,
        PRIMARY KEY (brand_id, proposal_id, version),
        FOREIGN KEY (brand_id, proposal_id) REFERENCES cmo_proposals(brand_id, proposal_id))""",
    """CREATE INDEX IF NOT EXISTS cmo_proposal_list ON
        cmo_proposals(brand_id, updated_at DESC, proposal_id DESC)""",
    """CREATE TABLE IF NOT EXISTS cmo_evaluations (
        evaluation_id TEXT PRIMARY KEY, brand_id TEXT NOT NULL, proposal_id TEXT NOT NULL,
        version INTEGER NOT NULL, status TEXT NOT NULL, accepted_at TEXT NOT NULL,
        report TEXT NOT NULL, inputs TEXT NOT NULL, baseline_id TEXT, private_result TEXT,
        lease_until DOUBLE PRECISION, lease_token TEXT,
        FOREIGN KEY (brand_id, proposal_id, version)
        REFERENCES cmo_brief_versions(brand_id, proposal_id, version))""",
    """CREATE UNIQUE INDEX IF NOT EXISTS cmo_active_evaluation ON
        cmo_evaluations(brand_id, proposal_id, version) WHERE status IN ('queued','running')""",
    """CREATE INDEX IF NOT EXISTS cmo_evaluation_history ON
        cmo_evaluations(brand_id, proposal_id, accepted_at DESC, evaluation_id DESC)""",
    """CREATE INDEX IF NOT EXISTS cmo_pending_jobs ON
        cmo_evaluations(status, lease_until, accepted_at) WHERE status IN ('queued','running')""",
    """CREATE TABLE IF NOT EXISTS cmo_receipts (
        brand_id TEXT NOT NULL, path TEXT NOT NULL, request_key TEXT NOT NULL,
        body_hash TEXT NOT NULL, response TEXT NOT NULL, PRIMARY KEY(brand_id, path, request_key))""",
)


class Store:
    def __init__(self, path=None):
        configured_path = path if path is not None else os.getenv("CMO_DB_PATH")
        self._dsn = None if configured_path is not None else os.getenv("DATABASE_URL")
        self._path = str(configured_path or Path.home() / ".ditto" / "cmo.sqlite3")
        self._ready = False
        self._lock = Lock()
        self._db_errors = (sqlite3.Error,)

    def _connect(self):
        if self._dsn:
            import psycopg
            from psycopg.rows import dict_row

            self._db_errors = (psycopg.Error,)
            return psycopg.connect(self._dsn, connect_timeout=5, autocommit=True, row_factory=dict_row)
        con = sqlite3.connect(self._path, timeout=10, isolation_level=None)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys = ON")
        return con

    def _sql(self, con, sql, params=()):
        return con.execute(sql.replace("?", "%s") if self._dsn else sql, params)

    @contextmanager
    def _transaction(self, write=False, bootstrap=False):
        if not bootstrap:
            self.initialize()
        con = None
        try:
            con = self._connect()
            if self._dsn:
                con.execute("BEGIN" if write else "BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY")
            else:
                con.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield con
            con.execute("COMMIT")
        except self._db_errors as exc:
            raise StoreError(503, "DEPENDENCY_UNAVAILABLE", "저장소에 잠시 연결할 수 없습니다.", True) from exc
        finally:
            # Closing a connection also rolls back on callback exceptions or a lost race.
            if con is not None:
                con.close()

    def initialize(self):
        if self._ready:
            return
        with self._lock:
            if self._ready:
                return
            if not self._dsn:
                Path(self._path).parent.mkdir(parents=True, exist_ok=True)
            with self._transaction(write=True, bootstrap=True) as con:
                if self._dsn:
                    con.execute("SELECT pg_advisory_xact_lock(247001123)")
                for statement in _SCHEMA:
                    con.execute(statement)
                self._sql(con, """INSERT INTO cmo_metadata(name,value) VALUES ('cursor_key',?)
                    ON CONFLICT(name) DO NOTHING""", (secrets.token_hex(32),))
                self._cursor_key = bytes.fromhex(
                    con.execute("SELECT value FROM cmo_metadata WHERE name='cursor_key'").fetchone()["value"]
                )
            self._ready = True

    def _lock_receipt(self, con, brand_id, path, key):
        if self._dsn:
            identity = _json([brand_id, path, key]).encode()
            lock_id = int.from_bytes(hashlib.sha256(identity).digest()[:8], "big", signed=True)
            self._sql(con, "SELECT pg_advisory_xact_lock(?)", (lock_id,))

    def _receipt(self, con, brand_id, path, key, digest):
        row = self._sql(con, """SELECT body_hash,response FROM cmo_receipts
            WHERE brand_id=? AND path=? AND request_key=?""", (brand_id, path, key)).fetchone()
        if row is None:
            return None
        if not hmac.compare_digest(row["body_hash"], digest):
            raise StoreError(409, "IDEMPOTENCY_CONFLICT", "같은 요청 키로 서로 다른 내용을 보낼 수 없습니다.")
        return json.loads(row["response"])

    def _save_receipt(self, con, brand_id, path, key, digest, response):
        self._sql(con, """INSERT INTO cmo_receipts(brand_id,path,request_key,body_hash,response)
            VALUES (?,?,?,?,?)""", (brand_id, path, key, digest, _json(response)))

    def _proposal_row(self, con, brand_id, proposal_id, lock=False):
        sql = "SELECT * FROM cmo_proposals WHERE brand_id=? AND proposal_id=?"
        if self._dsn and lock:
            sql += " FOR UPDATE"
        row = self._sql(con, sql, (brand_id, proposal_id)).fetchone()
        if row is None:
            raise _missing()
        return row

    def _draft(self, con, row):
        record = self._sql(con, """SELECT payload FROM cmo_brief_versions
            WHERE brand_id=? AND proposal_id=? AND version=?""",
            (row["brand_id"], row["proposal_id"], row["version"])).fetchone()
        return json.loads(record["payload"])

    def _detail(self, con, row):
        proposal_id = row["proposal_id"]
        history = self._sql(con, """SELECT evaluation_id,version,status FROM cmo_evaluations
            WHERE brand_id=? AND proposal_id=? ORDER BY accepted_at DESC, evaluation_id DESC""",
            (row["brand_id"], proposal_id))
        evaluations = [
            {"evaluationId": r["evaluation_id"], "proposalVersion": r["version"], "status": r["status"],
             "pollUrl": _url(proposal_id, r["evaluation_id"])} for r in history
        ]
        return {
            "proposalId": proposal_id, "brandId": row["brand_id"], "version": row["version"],
            "status": row["status"], "ideaText": row["idea"], **self._draft(con, row),
            "createdAt": row["created_at"], "updatedAt": row["updated_at"],
            "latestEvaluation": evaluations[0] if evaluations else None, "evaluations": evaluations,
        }

    def _save_version(self, con, brand_id, proposal_id, version, payload):
        self._sql(con, """INSERT INTO cmo_brief_versions(brand_id,proposal_id,version,payload)
            VALUES (?,?,?,?)""", (brand_id, proposal_id, version, _json(payload)))

    def create_proposal(self, brand_id, key, body, make_draft):
        path = "/admin/proposals"
        digest = hashlib.sha256(_json(body).encode()).hexdigest()
        with self._transaction() as con:
            saved = self._receipt(con, brand_id, path, key, digest)
        if saved is not None:
            return saved
        # AI or other external work must not hold a database write lock.
        idea = body["ideaText"]
        draft = make_draft(idea)
        now = _now()
        proposal_id = f"prop-{uuid4().hex}"
        title = (draft["brief"].get("workingName") or idea)[:300]
        with self._transaction(write=True) as con:
            self._lock_receipt(con, brand_id, path, key)
            saved = self._receipt(con, brand_id, path, key, digest)
            if saved is not None:
                return saved
            self._sql(con, """INSERT INTO cmo_proposals
                (brand_id,proposal_id,idea,version,status,title,created_at,updated_at)
                VALUES (?,?,?,1,'draft',?,?,?)""", (brand_id, proposal_id, idea, title, now, now))
            self._save_version(con, brand_id, proposal_id, 1, draft)
            result = self._detail(con, self._proposal_row(con, brand_id, proposal_id))
            self._save_receipt(con, brand_id, path, key, digest, result)
            return result

    def get_proposal(self, brand_id, proposal_id):
        with self._transaction() as con:
            return self._detail(con, self._proposal_row(con, brand_id, proposal_id))

    def _cursor_signature(self, brand_id, status, value):
        scope = _json([brand_id, status]).encode()
        return hmac.new(self._cursor_key, scope + b":" + value, hashlib.sha256).digest()

    def _encode_cursor(self, brand_id, status, row):
        value = _json([row["updated_at"], row["proposal_id"]]).encode()
        return base64.urlsafe_b64encode(self._cursor_signature(brand_id, status, value) + value).decode()

    def _decode_cursor(self, brand_id, status, cursor):
        try:
            raw = base64.b64decode(cursor, altchars=b"-_", validate=True)
            value = raw[32:]
            if not hmac.compare_digest(raw[:32], self._cursor_signature(brand_id, status, value)):
                raise ValueError
            return json.loads(value)
        except (TypeError, ValueError, UnicodeError) as exc:
            raise StoreError(422, "INVALID_INPUT", "목록 필터에 맞는 커서를 사용해 주세요.") from exc

    def list_proposals(self, brand_id, status=None, limit=20, cursor=None):
        filters, args = ["brand_id=?"], [brand_id]
        if not 1 <= limit <= 100 or status not in (None, "draft", "confirmed"):
            raise StoreError(422, "INVALID_INPUT", "목록 필터와 조회 개수를 확인해 주세요.")
        with self._transaction() as con:
            if status:
                filters.append("status=?")
                args.append(status)
            if cursor is not None:
                since, last_id = self._decode_cursor(brand_id, status, cursor)
                filters.append("(updated_at<? OR (updated_at=? AND proposal_id<?))")
                args.extend((since, since, last_id))
            args.append(limit + 1)
            rows = self._sql(con, f"""SELECT proposal_id,version,status,title,updated_at FROM cmo_proposals
                WHERE {' AND '.join(filters)} ORDER BY updated_at DESC, proposal_id DESC LIMIT ?""", args).fetchall()
        items = [{"proposalId": r["proposal_id"], "version": r["version"], "displayTitle": r["title"],
                  "status": r["status"], "updatedAt": r["updated_at"]} for r in rows[:limit]]
        next_cursor = self._encode_cursor(brand_id, status, rows[limit - 1]) if len(rows) > limit else None
        return {"items": items, "nextCursor": next_cursor}

    def update_brief(self, brand_id, proposal_id, expected_version, confirm, brief, missing_fields, questions):
        with self._transaction(write=True) as con:
            row = self._proposal_row(con, brand_id, proposal_id, lock=True)
            self._check_version(row, expected_version)
            if confirm and missing_fields:
                raise StoreError(422, "INVALID_INPUT", "기획안의 필수값을 확인해 주세요.")
            version = expected_version + 1
            title = (brief.get("workingName") or row["idea"])[:300]
            self._sql(con, """UPDATE cmo_proposals SET version=?,status=?,updated_at=?,title=?
                WHERE brand_id=? AND proposal_id=?""",
                (version, "confirmed" if confirm else "draft", _now(), title, brand_id, proposal_id))
            self._save_version(con, brand_id, proposal_id, version, {
                "brief": brief, "missingFields": missing_fields, "clarifyingQuestions": questions})
            return self._detail(con, self._proposal_row(con, brand_id, proposal_id))

    @staticmethod
    def _check_version(row, expected):
        if row["version"] != expected:
            raise StoreError(409, "VERSION_CONFLICT", "현재 기획 버전과 다릅니다. 최신 내용을 다시 확인해 주세요.")

    def _check_runnable(self, con, proposal, version):
        self._check_version(proposal, version)
        if proposal["status"] != "confirmed":
            raise StoreError(409, "BRIEF_NOT_CONFIRMED", "기획안을 먼저 확정해 주세요.")
        active = self._sql(con, """SELECT evaluation_id FROM cmo_evaluations
            WHERE brand_id=? AND proposal_id=? AND version=? AND status IN ('queued','running')""",
            (proposal["brand_id"], proposal["proposal_id"], version)).fetchone()
        if active is not None:
            raise StoreError(409, "ACTIVE_EVALUATION", "이 기획 버전의 평가가 진행 중입니다.")

    def _baseline_inputs(self, con, brand_id, proposal_id, baseline_id, brief):
        if baseline_id is None:
            return None, None
        baseline = self._sql(con, """SELECT status,report,inputs FROM cmo_evaluations
            WHERE brand_id=? AND proposal_id=? AND evaluation_id=?""",
            (brand_id, proposal_id, baseline_id)).fetchone()
        if baseline is None:
            raise _missing()
        if baseline["status"] not in ("completed", "insufficient_data"):
            raise StoreError(409, "BASELINE_INCOMPATIBLE", "집계가 끝난 평가를 비교 대상으로 선택해 주세요.")
        snapshot = json.loads(baseline["report"])["snapshots"]
        before = snapshot["brief"]
        if any(before.get(k) != brief.get(k) for k in ("category", "market", "targetAudience", "price")):
            raise StoreError(409, "BASELINE_INCOMPATIBLE", "같은 시장·제품군·대상·가격 조건에서 비교해 주세요.")
        return json.loads(baseline["inputs"]), snapshot.get("policyVersion")

    def start_evaluation(self, brand_id, proposal_id, key, body, make_snapshot):
        path = f"/admin/proposals/{proposal_id}/evaluations"
        digest = hashlib.sha256(_json(body).encode()).hexdigest()
        version = body["proposalVersion"]
        baseline_id = body.get("baselineEvaluationId")
        with self._transaction() as con:
            proposal = self._proposal_row(con, brand_id, proposal_id)
            saved = self._receipt(con, brand_id, path, key, digest)
            if saved is not None:
                return saved
            self._check_runnable(con, proposal, version)
            brief = self._draft(con, proposal)["brief"]
            old_inputs, old_policy = self._baseline_inputs(con, brand_id, proposal_id, baseline_id, brief)
        accepted_at = _now()
        snapshots, inputs = make_snapshot(brief, accepted_at, old_inputs)
        if baseline_id is not None and (not old_policy or old_policy != snapshots.get("policyVersion")):
            raise StoreError(409, "BASELINE_INCOMPATIBLE", "점수 산식이 변경됐습니다. 기준 평가 ID 없이 새 평가를 시작해 주세요.")
        snapshots = {**snapshots, "proposalVersion": version, "brief": brief}
        snapshots.setdefault("asOf", accepted_at)
        evaluation_id = f"eval-{uuid4().hex}"
        receipt = {
            "evaluationId": evaluation_id, "proposalId": proposal_id, "proposalVersion": version,
            "status": "queued", "pollUrl": _url(proposal_id, evaluation_id), "acceptedAt": accepted_at,
        }
        report = {k: v for k, v in receipt.items() if k != "pollUrl"}
        report.update({"snapshots": snapshots, "finishedAt": None, "panel": None, "trend": None,
                       "totalScore": None, "evidence": [], "explanations": [], "improvements": [],
                       "insufficiencyReasons": [], "failure": None})
        with self._transaction(write=True) as con:
            proposal = self._proposal_row(con, brand_id, proposal_id, lock=True)
            saved = self._receipt(con, brand_id, path, key, digest)
            if saved is not None:
                return saved
            # Another request could have edited or started this version during snapshot collection.
            self._check_runnable(con, proposal, version)
            self._sql(con, """INSERT INTO cmo_evaluations
                (evaluation_id,brand_id,proposal_id,version,status,accepted_at,report,inputs,baseline_id)
                VALUES (?,?,?,?,'queued',?,?,?,?)""",
                (evaluation_id, brand_id, proposal_id, version, accepted_at, _json(report), _json(inputs), baseline_id))
            self._save_receipt(con, brand_id, path, key, digest, receipt)
            return receipt

    def get_evaluation(self, brand_id, proposal_id, evaluation_id):
        with self._transaction() as con:
            row = self._sql(con, """SELECT status,report FROM cmo_evaluations
                WHERE brand_id=? AND proposal_id=? AND evaluation_id=?""",
                (brand_id, proposal_id, evaluation_id)).fetchone()
            if row is None:
                raise _missing()
            return {**json.loads(row["report"]), "status": row["status"]}

    def claim_job(self, lease_seconds=120):
        if lease_seconds <= 0:
            raise ValueError("lease_seconds must be positive")
        now = time.time()
        sql = """SELECT * FROM cmo_evaluations WHERE status='queued'
            OR (status='running' AND lease_until<=?) ORDER BY accepted_at,evaluation_id LIMIT 1"""
        if self._dsn:
            sql += " FOR UPDATE SKIP LOCKED"
        with self._transaction(write=True) as con:
            row = self._sql(con, sql, (now,)).fetchone()
            if row is None:
                return None
            evaluation_id = row["evaluation_id"]
            token = uuid4().hex
            self._sql(con, """UPDATE cmo_evaluations SET status='running',lease_token=?,lease_until=?
                WHERE evaluation_id=?""", (token, now + lease_seconds, evaluation_id))
            baseline = None
            if row["baseline_id"] is not None:
                original = self._sql(con, """SELECT report,private_result FROM cmo_evaluations
                    WHERE brand_id=? AND proposal_id=? AND evaluation_id=?""",
                    (row["brand_id"], row["proposal_id"], row["baseline_id"])).fetchone()
                baseline = {
                    "evaluationId": row["baseline_id"], "report": json.loads(original["report"]),
                    "privateResult": json.loads(original["private_result"]) if original["private_result"] else None,
                }
            return {"evaluationId": evaluation_id, "leaseToken": token, "inputs": json.loads(row["inputs"]),
                    "report": {**json.loads(row["report"]), "status": "running"}, "baseline": baseline}

    def finish_job(self, evaluation_id, lease_token, report, private_result=None):
        """Commit one terminal result only if this worker still owns the job."""
        status = report["status"]
        if report["evaluationId"] != evaluation_id or status not in ("completed", "insufficient_data", "failed"):
            raise ValueError("A matching terminal evaluation report is required")
        with self._transaction(write=True) as con:
            updated = self._sql(con, """UPDATE cmo_evaluations SET status=?,report=?,private_result=?,
                lease_token=NULL,lease_until=NULL WHERE evaluation_id=? AND status='running' AND lease_token=?""",
                (status, _json(report), _json(private_result) if private_result is not None else None,
                 evaluation_id, lease_token))
            return updated.rowcount == 1
