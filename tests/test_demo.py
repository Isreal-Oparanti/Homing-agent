"""Layer 5: the demo's own folder, and replays filing the files an export includes."""

import asyncio
import zipfile

from homing.agent.replay_run import run_replay
from homing.commands.demo import MARKER, _fresh_home
from homing.config import load_settings
from homing.reading.pdf_writer import write_pdf
from homing.store.repo import Store
from homing.tools.library import stage_attachment


def test_the_demo_never_wipes_a_folder_it_did_not_make(tmp_path):
    mine = tmp_path / "real-homing"
    mine.mkdir()
    (mine / "homing.db").write_text("the student's real data")
    assert "isn't a demo folder" in _fresh_home(mine)
    assert (mine / "homing.db").exists()
    demo = tmp_path / "demo-home"
    assert _fresh_home(demo) is None and (demo / MARKER).exists()
    (demo / "old.txt").write_text("from the last demo")
    assert _fresh_home(demo) is None and not (demo / "old.txt").exists()


def test_a_replay_files_and_reads_the_files_an_export_includes(tmp_path):
    group = tmp_path / "export" / "Class Chat"
    group.mkdir(parents=True)
    write_pdf(group / "CSC505 Week 3 slides.pdf", ["Process scheduling", "Round robin"])
    (group / "Class Chat.txt").write_text(
        "17/11/2026, 14:02 - Kemi: CSC505 Week 3 slides.pdf (file attached)\nHere are the CSC 505 slides\n"
        "17/11/2026, 14:05 - Bayo: Ch4 notes.pdf (file attached)\nnot in this export\n"
        "18/11/2026, 09:00 - Bayo: thanks\n",
        encoding="utf-8",
    )
    settings = load_settings(None, environ={"HOMING_HOME": str(tmp_path / ".homing")})
    result = asyncio.run(run_replay(settings, [str(group)]))
    assert result.status == "finished"
    store = Store.open(settings.db_path)
    rows = store.all_materials()
    assert [(r["display_name"], r["course"], r["read_status"], r["page_count"]) for r in rows] == [
        ("CSC505 Week 3 slides.pdf", "CSC 505", "read", 2)]  # the left-out file isn't invented


def test_files_inside_a_zip_export_are_copied_out_under_their_own_name_only(tmp_path):
    archive = tmp_path / "export.zip"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr("../../evil/notes.pdf", b"%PDF-1.4 made up")
    staged = stage_attachment(f"{archive}::../../evil/notes.pdf", tmp_path / "staging")
    assert staged == tmp_path / "staging" / "notes.pdf" and staged.read_bytes() == b"%PDF-1.4 made up"
