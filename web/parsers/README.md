# Google Custom Search API Response Parser

This module provides a utility class to parse Google Custom Search API responses into structured Pydantic models with automatic detection and validation.

## Overview

The `GoogleSearchResponseParser` class automatically parses Google Custom Search JSON responses into strongly-typed Python objects, providing:

- **Automatic Detection**: Detects response type (results vs empty vs error)
- **Rich Data Extraction**: Extracts structured metadata from pagemap
- **Backward Compatibility**: Converts to existing `SearchResult` format
- **Robust Error Handling**: Gracefully handles malformed responses
- **Comprehensive Testing**: Validated against real API responses

## Quick Start

```python
from leettools.common.web.parsers.google_search_parser import GoogleSearchResponseParser

# Initialize parser
parser = GoogleSearchResponseParser()

# Parse a response (dict or JSON string)
response_data = {...}  # Your Google API response
parsed_response = parser.parse_response(response_data)

# Check if it has results
if parsed_response.has_results():
    print(f"Found {parsed_response.get_total_results_int()} total results")

    # Get search items
    items = parser.get_search_items()
    for item in items:
        print(f"Title: {item.title}")
        print(f"URL: {item.link}")
        print(f"Snippet: {item.snippet}")

    # Extract rich data from first result
    rich_data = parser.extract_rich_data(0)
    if rich_data:
        print(f"Rich data available: {list(rich_data.keys())}")
```

## Key Features

### Response Types

- **With Results**: Contains `items` array with search results
- **Empty Results**: Valid response but no search items
- **Error Response**: Contains error information (handled gracefully)

### Rich Data Extraction

Extracts structured metadata from pagemap including:

- **Person Information**: Author details, usernames, identifiers
- **Social Media Stats**: Likes, retweets, comments, view counts
- **Media Content**: Video objects, thumbnails, images
- **Meta Information**: Open Graph tags, app links, etc.

### Backward Compatibility

```python
# Convert to existing SearchResult format
legacy_results = parser.to_legacy_search_results()
for result in legacy_results:
    print(f"{result.title}: {result.href}")
```

### Metadata Access

```python
# Get comprehensive search metadata
metadata = parser.get_search_metadata()
print(f"Search took {metadata['search_time']} seconds")
print(f"Query: {metadata['search_terms']}")
```

## Usage in google.py

The parser is designed as a standalone utility that can be integrated into the existing `google.py` retriever:

```python
from leettools.common.web.parsers.google_search_parser import GoogleSearchResponseParser

# In your existing code:
def _process_url(self, url: str, redacted_url: str, display_logger: EventLogger):
    resp = requests.get(url)

    # Parse with the new parser
    parser = GoogleSearchResponseParser()
    try:
        parsed_response = parser.parse_response(resp.text)

        # Use rich data if needed
        if parsed_response.has_results():
            # Convert to existing format for backward compatibility
            return parser.to_legacy_search_results()
        else:
            return []

    except Exception as e:
        display_logger.error(f"Failed to parse Google response: {e}")
        return None
```

## Testing

Comprehensive test suite covers:

- Empty responses
- Rich responses with social media data
- Error responses
- Invalid JSON handling
- Legacy format conversion
- Rich data extraction

Run tests with:

```bash
PYTHONPATH=src python -m pytest tests/leettools/web/parsers/test_google_search_parser.py -v
```

## Models

The parser uses detailed Pydantic models in `google_search_models.py`:

- `GoogleCustomSearchResponse`: Main response container
- `GoogleSearchItem`: Individual search result
- `GooglePageMap`: Rich structured data container
- Various nested models for specific data types

All models handle the variability of Google API responses gracefully with appropriate optional fields.
