import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

NOTES = ROOT / "data" / "notes"
QUESTIONS = ROOT / "data" / "questions.jsonl"

SAMPLE_MD = """# Data Structures

<!-- page 1 -->
## 1 Arrays

An array stores elements in contiguous memory so any index can be read in constant time.

### 1.1 Dynamic Arrays

A dynamic array doubles its capacity when full, which gives amortised constant time appends.

<!-- page 2 -->
## 2 Linked Lists

A linked list stores each element in a node with a pointer to the next node.

### 2.1 Doubly Linked Lists

Each node also points to the previous node, so deletion of a known node takes constant time.

<!-- page 3 -->
### 2.2 Circular Lists

The last node points back to the first node, which is handy for round robin queues.

## 3 Hash Tables

A hash table maps keys to buckets with a hash function and resolves collisions by chaining or open addressing.
"""


@pytest.fixture
def sample_md() -> str:
    return SAMPLE_MD


@pytest.fixture
def sample_tree():
    from vectorless_rag.parsers import parse_markdown

    return parse_markdown(SAMPLE_MD, source="sample.md")


@pytest.fixture
def os_tree():
    from vectorless_rag.parsers import parse_path

    return parse_path(NOTES / "operating-systems.md")
