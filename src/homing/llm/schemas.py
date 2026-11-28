"""Checking a model's JSON against the schema we asked for.

A small validator for the subset of JSON Schema we use: type (one or a list), enum,
properties, required, additionalProperties: false, and items. Models can return JSON
that parses but doesn't match; this catches it before any code relies on the shape.
"""

from __future__ import annotations

from typing import Any

KINDS = ["material", "deadline", "change", "class_update", "detail", "noise"]
BASES = ["first_hand", "passed_on", "document", "unknown"]
DIRECTIONS = ["more_work", "less_work", "neutral"]

SORT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "n": {"type": "integer"},
                    "kind": {"type": "string", "enum": KINDS},
                    "course": {"type": "string"},
                    "quote": {"type": "string"},
                    "due_text": {"type": "string"},
                    "basis": {"type": "string", "enum": BASES},
                    "direction": {"type": "string", "enum": DIRECTIONS},
                },
                "required": ["n", "kind", "course", "quote", "due_text", "basis", "direction"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["items"],
    "additionalProperties": False,
}

TIMETABLE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "classes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "day": {"type": "string"},
                    "start": {"type": "string"},
                    "end": {"type": "string"},
                    "course": {"type": "string"},
                    "venue": {"type": "string"},
                },
                "required": ["day", "start", "end", "course", "venue"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["classes"],
    "additionalProperties": False,
}

_TYPES: dict[str, tuple[type, ...]] = {
    "object": (dict,),
    "array": (list,),
    "string": (str,),
    "integer": (int,),
    "number": (int, float),
    "boolean": (bool,),
    "null": (type(None),),
}


def _is(value: Any, name: str) -> bool:
    if name in ("integer", "number") and isinstance(value, bool):
        return False
    return isinstance(value, _TYPES.get(name, (object,)))


def validate(value: Any, schema: dict[str, Any], path: str = "$") -> list[str]:
    """Returns a list of problems; an empty list means the value matches."""
    declared = schema.get("type")
    names = declared if isinstance(declared, list) else [declared] if declared else []
    if names and not any(_is(value, name) for name in names):
        return [f"{path}: expected {'/'.join(names)}, got {type(value).__name__}"]

    errors: list[str] = []
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: {value!r} is not one of {schema['enum']}")

    if isinstance(value, dict):
        properties = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{path}: missing {key!r}")
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in properties:
                    errors.append(f"{path}: unexpected {key!r}")
        for key, item in value.items():
            if key in properties:
                errors.extend(validate(item, properties[key], f"{path}.{key}"))

    if isinstance(value, list) and isinstance(schema.get("items"), dict):
        for index, item in enumerate(value):
            errors.extend(validate(item, schema["items"], f"{path}[{index}]"))
    return errors


FILE_KINDS = ["lecture_notes", "slides", "past_questions", "course_outline", "handout", "assignment", "textbook", "other"]

NOTES_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "kind": {"type": "string", "enum": FILE_KINDS},
        "topics": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "pages": {"type": "array", "items": {"type": "integer"}},
                    "quote": {"type": "string"},
                },
                "required": ["name", "pages", "quote"],
                "additionalProperties": False,
            },
        },
        "key_terms": {"type": "array", "items": {"type": "string"}},
        "stressed": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"page": {"type": "integer"}, "quote": {"type": "string"}},
                "required": ["page", "quote"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["kind", "topics", "key_terms", "stressed"],
    "additionalProperties": False,
}


CASE_TOOLS = ["search_messages", "search_library", "read_pages", "note", "add_evidence", "finish", "give_up"]
NOTE_KINDS = ["scope", "format", "venue", "hint", "read", "past_question", "file_elsewhere", "missing", "none"]

CASE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "plan": {"type": "array", "items": {"type": "string"}},
        "thought": {"type": "string"},
        "action": {
            "type": "object",
            "properties": {
                "tool": {"type": "string", "enum": CASE_TOOLS},
                "query": {"type": "string"},
                "material_id": {"type": "integer"},
                "pages": {"type": "array", "items": {"type": "integer"}},
                "message_id": {"type": "string"},
                "note_kind": {"type": "string", "enum": NOTE_KINDS},
                "text": {"type": "string"},
                "quote": {"type": "string"},
                "due_text": {"type": "string"},
                "direction": {"type": "string", "enum": DIRECTIONS},
            },
            "required": ["tool", "query", "material_id", "pages", "message_id", "note_kind", "text", "quote",
                         "due_text", "direction"],
            "additionalProperties": False,
        },
    },
    "required": ["plan", "thought", "action"],
    "additionalProperties": False,
}
