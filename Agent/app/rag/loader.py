
from pathlib import Path


def load_markdown_documents(knowledge_base_path):
    """
    Load all Markdown documents recursively.

    Returns a list containing each document's
    filename, path, and content.
    """

    knowledge_base_path = Path(knowledge_base_path)

    documents = []

    for file_path in knowledge_base_path.rglob("*.md"):

        content = file_path.read_text(encoding="utf-8")

        documents.append({
            "filename": file_path.name,
            "path": str(file_path),
            "content": content
        })

    return documents
