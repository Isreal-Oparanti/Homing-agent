"""The library tool: course folders, kept once, versions, and its limits."""

import pytest

from homing.audit.trace import Trace, read_trace
from homing.clock import RealClock
from homing.store.repo import Store
from homing.tools.library import Library, clean_name, course_from_name, version_key
from homing.verify.policy import GuardBlocked


def make(tmp_path):
    store = Store.open(tmp_path / "homing.db")
    trace = Trace(tmp_path / "t.jsonl", "r_test", RealClock())
    return Library(tmp_path / "library", store, trace), store, trace


def write(tmp_path, name, content=b"%PDF-1.4 made up"):
    path = tmp_path / "in" / name
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(content)
    return path


def test_course_from_name():
    assert course_from_name("CPE517 Module 1-2026-Hand-out version.pdf") == "CPE 517"
    assert course_from_name("TPD_501_Engr_Economy_Note_2026.pptx") == "TPD 501"
    assert course_from_name("TPD 501 Practice Questions_2023.docx") == "TPD 501"
    assert course_from_name("Appendix_C_CITables.pdf") == ""


def test_version_key_tells_versions_from_different_documents():
    assert version_key("Notes v2 (final).pdf") == version_key("Notes.pdf")
    assert version_key("CSC 505 slides updated.pptx") == version_key("CSC 505 slides.pptx")
    assert version_key("Module 1.pdf") != version_key("Module 2.pdf")
    assert version_key("PQ 2023.docx") != version_key("PQ 2024.docx")


def test_clean_name_strips_folders_and_odd_characters():
    assert clean_name("../../etc/passwd.pdf") == "passwd.pdf"
    assert clean_name("..\\..\\evil<>name?.pdf") == "evil__name.pdf"
    assert clean_name(".hidden.pdf") == "hidden.pdf"


def test_the_same_file_posted_three_times_is_kept_once(tmp_path):
    library, store, trace = make(tmp_path)
    first = library.file(write(tmp_path, "CSC509 Week 6.pdf"))
    again = library.file(write(tmp_path, "copy of slides.pdf"))  # same bytes, different name
    third = library.file(write(tmp_path, "CSC509 Week 6.pdf"))
    assert first.status == "new" and first.course == "CSC 509"
    assert again.status == third.status == "repeat"
    assert third.times_posted == 3
    assert len(store.all_materials()) == 1
    assert first.path.parent.name == "CSC 509"


def test_a_newer_version_replaces_the_old_one(tmp_path):
    library, store, _ = make(tmp_path)
    library.file(write(tmp_path, "CSC 505 notes.pdf", b"old"))
    newer = library.file(write(tmp_path, "CSC 505 notes (corrected).pdf", b"new"))
    other = library.file(write(tmp_path, "CSC 505 notes week 2.pdf", b"week two"))
    assert newer.status == "new_version" and newer.replaces == "CSC 505 notes.pdf"
    assert other.status == "new"
    rows = store.materials_in_course("CSC 505")
    assert [bool(r["replaced_by"]) for r in rows] == [True, False, False]


def test_files_without_a_course_go_to_unsorted_unless_told(tmp_path):
    library, _, _ = make(tmp_path)
    assert library.file(write(tmp_path, "Appendix_C_CITables.pdf", b"a")).course == "Unsorted"
    assert library.file(write(tmp_path, "tables.pdf", b"b"), course="TPD 501").course == "TPD 501"


def test_refuses_programs_and_huge_files(tmp_path, monkeypatch):
    library, _, trace = make(tmp_path)
    with pytest.raises(GuardBlocked):
        library.file(write(tmp_path, "notes.pdf.exe"))
    import homing.tools.library as module

    monkeypatch.setattr(module, "MAX_BYTES", 5)
    with pytest.raises(GuardBlocked):
        library.file(write(tmp_path, "big.pdf", b"0123456789"))
    trace.close()
    assert [e["type"] for e in read_trace(tmp_path / "t.jsonl")].count("guard_blocked") == 2
