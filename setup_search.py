"""
setup_search.py — Run once to create the Azure AI Search index and upload all knowledge docs.
Usage: python setup_search.py
"""

import json
import os
import uuid
from dotenv import load_dotenv
from azure.core.credentials import AzureKeyCredential
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchIndex,
    SimpleField,
    SearchableField,
    SearchFieldDataType,
)
from azure.search.documents import SearchClient

load_dotenv()

ENDPOINT  = os.environ["AZURE_SEARCH_ENDPOINT"]
ADMIN_KEY = os.environ["AZURE_SEARCH_ADMIN_KEY"]
INDEX     = os.environ.get("AZURE_SEARCH_INDEX_NAME", "terrasignal-knowledge")

DOCS_PATHS = [
    os.path.join(os.path.dirname(__file__), "knowledge", "flood_response_protocols.json"),
    os.path.join(os.path.dirname(__file__), "knowledge", "terrasignal_protocols.json"),
]


def create_index():
    client = SearchIndexClient(ENDPOINT, AzureKeyCredential(ADMIN_KEY))

    fields = [
        SimpleField(name="id",       type=SearchFieldDataType.String, key=True),
        SearchableField(name="title",    type=SearchFieldDataType.String),
        SearchableField(name="category", type=SearchFieldDataType.String, filterable=True),
        SearchableField(name="content",  type=SearchFieldDataType.String),
        SimpleField(name="source",   type=SearchFieldDataType.String, retrievable=True),
    ]

    index = SearchIndex(name=INDEX, fields=fields)

    try:
        client.delete_index(INDEX)
        print(f"Deleted existing index '{INDEX}'.")
    except Exception:
        pass

    client.create_index(index)
    print(f"Created index '{INDEX}'.")


def upload_docs():
    docs = []
    for path in DOCS_PATHS:
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as f:
            payload = json.load(f)
            if isinstance(payload, list):
                docs.extend(payload)

    if not docs:
        raise RuntimeError("No knowledge documents found to upload.")

    normalized = []
    for d in docs:
        doc = dict(d)
        if not doc.get("id"):
            doc["id"] = str(uuid.uuid4())
        if not doc.get("title"):
            doc["title"] = "Untitled synthetic protocol"
        if not doc.get("content"):
            doc["content"] = ""
        if not doc.get("source"):
            doc["source"] = "synthetic"
        if not doc.get("category"):
            doc["category"] = "operations"
        normalized.append(doc)

    client = SearchClient(ENDPOINT, INDEX, AzureKeyCredential(ADMIN_KEY))
    result = client.upload_documents(documents=normalized)
    succeeded = sum(1 for r in result if r.succeeded)
    print(f"Uploaded {succeeded}/{len(normalized)} documents to index '{INDEX}'.")


if __name__ == "__main__":
    print("=== Azure AI Search Setup ===")
    create_index()
    upload_docs()
    print("Done. Knowledge base is ready.")
