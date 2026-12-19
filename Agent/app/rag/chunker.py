
import re
import yaml


def extract_frontmatter(markdown_text):
    """
    Extract YAML metadata from the beginning of a Markdown document.
    Returns metadata and the remaining Markdown content.
    """

    pattern = r"\A---\s*\n(.*?)\n---\s*\n"

    match = re.match(pattern, markdown_text, re.DOTALL)

    if not match:
        return {}, markdown_text

    metadata_text = match.group(1)
    content = markdown_text[match.end():]

    metadata = yaml.safe_load(metadata_text) or {}

    return metadata, content


def extract_document_title(markdown_text):
    """
    Extract the first H1 heading from the document.
    """

    match = re.search(r"^#\s+(.+)$", markdown_text, re.MULTILINE)

    if match:
        return match.group(1).strip()

    return "Untitled Document"


def split_into_sections(markdown_text):
    """
    Split Markdown content using H2 headings.

    Each H2 heading and its complete content become one section.
    """

    heading_pattern = r"^##\s+(.+)$"

    matches = list(
        re.finditer(heading_pattern, markdown_text, re.MULTILINE)
    )

    sections = []

    for index, match in enumerate(matches):

        section_title = match.group(1).strip()

        start = match.end()
        end = (
            matches[index + 1].start()
            if index + 1 < len(matches)
            else len(markdown_text)
        )

        section_content = markdown_text[start:end].strip()

        sections.append({
            "section": section_title,
            "content": section_content
        })

    return sections


def chunk_markdown_document(markdown_text):
    """
    Convert a structured Markdown document into point-wise chunks.
    """

    document_metadata, content = extract_frontmatter(markdown_text)

    document_title = extract_document_title(content)

    sections = split_into_sections(content)

    chunks = []

    for index, section in enumerate(sections):

        section_title = section["section"]
        section_content = section["content"]

        # Preserve the document and section context.
        chunk_text = (
            f"Document: {document_title}\n"
            f"Section: {section_title}\n\n"
            f"{section_content}"
        )

        chunk_metadata = {
            "document": document_metadata.get(
                "document_id", "unknown"
            ),
            "category": document_metadata.get(
                "category", "general"
            ),
            "policy_type": document_metadata.get(
                "policy_type", "general"
            ),
            "version": document_metadata.get("version", 1),
            "status": document_metadata.get("status", "draft"),
            "section": section_title,
            "chunk_index": index + 1
        }

        chunks.append({
            "content": chunk_text,
            "metadata": chunk_metadata
        })

    return chunks
