import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core import Base
from app.models import Application, ApplicationDraft, MockInterview, Resume, User
from app.routers.candidate import delete_resume


@pytest.mark.parametrize("file_present", [False, True])
def test_delete_linked_resume(tmp_path, file_present, monkeypatch):
    engine = create_engine("sqlite://")
    with engine.connect() as conn:
        conn.exec_driver_sql("PRAGMA foreign_keys=ON")
        Base.metadata.create_all(conn)
        conn.commit()
    path = tmp_path / "test.docx"
    if file_present:
        path.write_bytes(b"sample")
    with Session(engine) as db:
        user = User(email="owner@example.com")
        db.add(user)
        db.flush()
        resume = Resume(user_id=user.id, path=str(path))
        db.add(resume)
        db.flush()
        rid = resume.id
        db.add_all([Application(candidate_id=user.id, resume_id=rid),
                    ApplicationDraft(user_id=user.id, resume_id=rid),
                    MockInterview(user_id=user.id, resume_id=rid, report={"score": 82})])
        db.commit()
        with pytest.raises(HTTPException) as err:
            delete_resume(rid, User(id=user.id+1), db)
        assert err.value.status_code == 404
        with monkeypatch.context() as patch:
            def fail():
                raise RuntimeError("commit failed")
            patch.setattr(db, "commit", fail)
            with pytest.raises(RuntimeError):
                delete_resume(rid, user, db)
            db.rollback()
        assert path.exists() == file_present
        assert db.query(MockInterview).one().resume_id == rid
        assert delete_resume(rid, user, db)["ok"]
        assert not path.exists() and db.get(Resume, rid) is None
        for model in (Application, ApplicationDraft, MockInterview):
            assert db.query(model).one().resume_id is None
        assert db.query(MockInterview).one().report == {"score": 82}
