#!/usr/bin/env python3
"""
Enhanced document to markdown converter using markitdown package.

This program converts various document formats (PDF, DOCX, PPTX, XLSX) to markdown
while properly handling images and ensuring correct table formatting.

Features:
- Uses Microsoft's MarkItDown library for high-quality conversion
- Extracts and saves images to the output directory
- Ensures proper image linking in markdown
- Corrects table formatting
- Supports multiple document formats
"""

import argparse
import re
import shutil
import zipfile
from pathlib import Path

from markitdown import MarkItDown

from leettools.common import exceptions
from leettools.common.logging import logger


class EnhancedMarkdownConverter:
    """Enhanced markdown converter with image handling and table formatting."""

    def __init__(self) -> None:
        """Initialize the enhanced converter."""
        try:
            self.converter = MarkItDown(enable_plugins=False)
        except TypeError:
            # Fallback for older versions
            self.converter = MarkItDown()

    def convert_document(
        self,
        input_path: Path,
        output_path: Path,
        extract_images: bool = True,
        fix_tables: bool = True,
    ) -> str:
        """Convert a document to markdown with enhanced features.

        Args:
            input_path: Path to the input document
            output_path: Path to save the output markdown
            extract_images: Whether to extract and link images
            fix_tables: Whether to fix table formatting

        Returns:
            The converted markdown content

        Raises:
            exceptions.FileNotExistsException: If input file doesn't exist
            exceptions.ConversionError: If conversion fails
        """
        if not input_path.exists():
            raise exceptions.FileNotExistsException(f"Input file not found: {input_path}")

        # Create output directory if it doesn't exist
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Convert document using markitdown
        result = self.converter.convert(str(input_path))
        markdown_content = result.text_content

        # Extract images if requested
        if extract_images:
            markdown_content = self._extract_and_link_images(
                input_path, output_path, markdown_content
            )

        # Fix table formatting if requested
        if fix_tables:
            markdown_content = self._fix_table_formatting(markdown_content)

        # Save the markdown content
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(markdown_content)

        logger().info(f"Successfully converted {input_path} to {output_path}")
        return markdown_content

    def _extract_and_link_images(
        self, input_path: Path, output_path: Path, markdown_content: str
    ) -> str:
        """Extract images from document and update markdown links.

        Args:
            input_path: Path to the input document
            output_path: Path to the output markdown file
            markdown_content: The markdown content to process

        Returns:
            Updated markdown content with proper image links
        """
        output_dir = output_path.parent
        doc_name = input_path.stem
        images_dir = output_dir / f"{doc_name}_images"

        # Handle different document types
        if input_path.suffix.lower() in [".docx", ".pptx"]:
            return self._extract_from_office_document(
                input_path, images_dir, markdown_content, doc_name
            )
        elif input_path.suffix.lower() == ".pdf":
            # For PDF, markitdown may already handle images
            # We'll check if there are image references and try to extract them
            return self._handle_pdf_images(input_path, images_dir, markdown_content, doc_name)
        else:
            # For other formats, return as-is
            return markdown_content

    def _extract_from_office_document(
        self, input_path: Path, images_dir: Path, markdown_content: str, doc_name: str
    ) -> str:
        """Extract images from Office documents (DOCX, PPTX).

        Args:
            input_path: Path to the input document
            images_dir: Directory to save extracted images
            markdown_content: The markdown content to process
            doc_name: Name of the document (without extension)

        Returns:
            Updated markdown content with image links
        """
        try:
            # Office documents are ZIP files
            with zipfile.ZipFile(input_path, "r") as zip_file:
                # Find image files in the archive
                image_files = [
                    f
                    for f in zip_file.namelist()
                    if f.startswith("word/media/") or f.startswith("ppt/media/")
                ]

                if not image_files:
                    return markdown_content

                # Create images directory
                images_dir.mkdir(parents=True, exist_ok=True)

                # Extract images
                image_mapping = {}
                for i, image_file in enumerate(image_files):
                    # Get the original filename
                    original_name = Path(image_file).name
                    # Create a new filename with document name prefix
                    new_name = f"{doc_name}_image_{i + 1}_{original_name}"

                    # Extract the image
                    with zip_file.open(image_file) as source:
                        with open(images_dir / new_name, "wb") as target:
                            shutil.copyfileobj(source, target)

                    # Store mapping for later replacement
                    image_mapping[original_name] = f"{images_dir.name}/{new_name}"

                # Update image references in markdown
                updated_content = self._update_image_references(markdown_content, image_mapping)

                return updated_content

        except Exception as e:
            logger().warning(f"Failed to extract images from {input_path}: {e}")
            return markdown_content

    def _handle_pdf_images(
        self, input_path: Path, images_dir: Path, markdown_content: str, doc_name: str
    ) -> str:
        """Handle images in PDF documents.

        Args:
            input_path: Path to the input PDF
            images_dir: Directory to save extracted images
            markdown_content: The markdown content to process
            doc_name: Name of the document (without extension)

        Returns:
            Updated markdown content
        """
        # For PDF, markitdown may already handle images or provide references
        # We'll check if there are any image references and try to fix them
        return markdown_content

    def _update_image_references(self, markdown_content: str, image_mapping: dict[str, str]) -> str:
        """Update image references in markdown content.

        Args:
            markdown_content: The markdown content to process
            image_mapping: Mapping of original names to new paths

        Returns:
            Updated markdown content with correct image references
        """
        # Look for image references in markdown
        # Common patterns: ![alt](path), <img src="path">, etc.

        # Pattern for markdown image syntax
        img_pattern = r"!\[([^\]]*)\]\(([^)]+)\)"

        def replace_image_ref(match):
            alt_text = match.group(1)
            original_src = match.group(2)

            # Check if we have a mapping for this image
            for original_name, new_path in image_mapping.items():
                if original_name in original_src:
                    return f"![{alt_text}]({new_path})"

            # If no mapping found, return original
            return match.group(0)

        updated_content = re.sub(img_pattern, replace_image_ref, markdown_content)

        # Also handle HTML img tags
        html_img_pattern = r'<img\s+[^>]*src=["\']([^"\']+)["\'][^>]*>'

        def replace_html_img(match):
            original_src = match.group(1)

            for original_name, new_path in image_mapping.items():
                if original_name in original_src:
                    return f'<img src="{new_path}" alt="Image">'

            return match.group(0)

        updated_content = re.sub(html_img_pattern, replace_html_img, updated_content)

        return updated_content

    def _fix_table_formatting(self, markdown_content: str) -> str:
        """Fix table formatting issues in markdown.

        Args:
            markdown_content: The markdown content to process

        Returns:
            Updated markdown content with fixed table formatting
        """
        lines = markdown_content.split("\n")
        fixed_lines = []
        i = 0

        while i < len(lines):
            line = lines[i]

            # Check if this line contains table separators
            if "|" in line and line.strip():
                # Look for table rows
                table_lines = []

                # Collect all consecutive table lines
                while i < len(lines) and "|" in lines[i] and lines[i].strip():
                    current_line = lines[i].strip()

                    # Skip separator lines that are just dashes (but keep the first one)
                    if re.match(r"^\|[\s\-\|:]+\|$", current_line):
                        if not table_lines or not any(
                            re.match(r"^\|[\s\-\|:]+\|$", tl) for tl in table_lines
                        ):
                            # Keep the first separator line we encounter
                            table_lines.append(current_line)
                        # Skip additional separator lines
                        i += 1
                        continue

                    table_lines.append(current_line)
                    i += 1

                # Process the collected table lines
                if table_lines:
                    # Check if we have a header and separator
                    has_separator = any(re.match(r"^\|[\s\-\|:]+\|$", line) for line in table_lines)

                    if not has_separator and len(table_lines) > 1:
                        # Add header
                        fixed_lines.append(table_lines[0])

                        # Create separator based on header
                        columns = table_lines[0].count("|") - 1
                        if columns > 0:
                            separator = "|" + "---|" * columns
                            fixed_lines.append(separator)

                        # Add remaining rows
                        for row in table_lines[1:]:
                            fixed_lines.append(row)
                    else:
                        # Add all lines as they are (separator already exists)
                        for row in table_lines:
                            fixed_lines.append(row)

                continue
            else:
                # Regular line
                fixed_lines.append(line)
                i += 1

        return "\n".join(fixed_lines)

    def _fix_table_alignment(self, markdown_content: str) -> str:
        """Fix table alignment and formatting issues.

        Args:
            markdown_content: The markdown content to process

        Returns:
            Updated markdown content with improved table formatting
        """
        lines = markdown_content.split("\n")
        fixed_lines = []

        i = 0
        while i < len(lines):
            line = lines[i]

            # Check if this is a table header line
            if "|" in line and line.strip():
                # Check if the next line is a separator line
                if i + 1 < len(lines) and re.match(r"^\s*\|[\s\-\|:]*\|\s*$", lines[i + 1]):
                    # This is a proper table with header and separator
                    fixed_lines.append(line)
                    i += 1
                    continue
                elif i + 1 < len(lines) and "|" in lines[i + 1]:
                    # This might be a table without proper separator
                    # Add a separator line
                    fixed_lines.append(line)

                    # Count columns to create proper separator
                    columns = line.count("|") - 1
                    if columns > 0:
                        separator = "|" + "---|" * columns
                        fixed_lines.append(separator)

                    i += 1
                    continue
                else:
                    # Single line with pipes - treat as regular line
                    fixed_lines.append(line)
                    i += 1
                    continue
            else:
                fixed_lines.append(line)
                i += 1

        return "\n".join(fixed_lines)


def main() -> None:
    """Main function for the enhanced document converter."""
    parser = argparse.ArgumentParser(
        description="Convert documents to markdown with enhanced image and table handling"
    )
    parser.add_argument("input_path", type=Path, help="Path to the input document")
    parser.add_argument("output_path", type=Path, help="Path to save the output markdown file")
    parser.add_argument(
        "--no-images", action="store_true", help="Skip image extraction and linking"
    )
    parser.add_argument("--no-table-fix", action="store_true", help="Skip table formatting fixes")
    parser.add_argument("--force", action="store_true", help="Overwrite output file if it exists")

    args = parser.parse_args()

    # Check if input file exists
    if not args.input_path.exists():
        print(f"Error: Input file not found: {args.input_path}")
        return 1

    # Check if output file exists
    if args.output_path.exists() and not args.force:
        print(f"Error: Output file already exists: {args.output_path}")
        print("Use --force to overwrite")
        return 1

    # Create converter and convert document
    converter = EnhancedMarkdownConverter()

    try:
        result = converter.convert_document(
            input_path=args.input_path,
            output_path=args.output_path,
            extract_images=not args.no_images,
            fix_tables=not args.no_table_fix,
        )

        print(f"Successfully converted {args.input_path} to {args.output_path}")
        print(f"Generated {len(result)} characters of markdown content")

        return 0

    except Exception as e:
        print(f"Error: {e}")
        return 1


if __name__ == "__main__":
    exit(main())
