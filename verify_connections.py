"""
Phase 0 — Connection Verification
Run this script after filling in .env to confirm every Azure service is reachable.
Usage: python verify_connections.py
"""

import os
import sys
from dotenv import load_dotenv

load_dotenv()

results = {}


def check(name: str):
    def decorator(fn):
        def wrapper():
            try:
                fn()
                results[name] = ("OK", None)
                print(f"  [PASS] {name}")
            except Exception as e:
                results[name] = ("FAIL", str(e))
                print(f"  [FAIL] {name}: {e}")
        return wrapper
    return decorator


@check("Azure OpenAI")
def test_openai():
    from openai import AzureOpenAI
    client = AzureOpenAI(
        azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
        api_key=os.environ["AZURE_OPENAI_API_KEY"],
        api_version=os.environ["AZURE_OPENAI_API_VERSION"],
    )
    response = client.chat.completions.create(
        model=os.environ["AZURE_OPENAI_DEPLOYMENT_NAME"],
        messages=[{"role": "user", "content": "Say OK"}],
        max_tokens=5,
    )
    assert response.choices[0].message.content is not None


@check("Azure Cosmos DB")
def test_cosmos():
    from azure.cosmos import CosmosClient
    client = CosmosClient(
        url=os.environ["COSMOS_ENDPOINT"],
        credential=os.environ["COSMOS_KEY"],
    )
    list(client.list_databases())


@check("Azure Translator")
def test_translator():
    import requests
    endpoint = os.environ["AZURE_TRANSLATOR_ENDPOINT"].rstrip("/")
    key = os.environ["AZURE_TRANSLATOR_KEY"]
    region = os.environ["AZURE_TRANSLATOR_REGION"]
    response = requests.post(
        f"{endpoint}/translate",
        params={"api-version": "3.0", "to": "es"},
        headers={
            "Ocp-Apim-Subscription-Key": key,
            "Ocp-Apim-Subscription-Region": region,
            "Content-Type": "application/json",
        },
        json=[{"text": "Hello"}],
        timeout=10,
    )
    response.raise_for_status()
    assert response.json()[0]["translations"][0]["text"]


@check("Azure Maps")
def test_maps():
    import requests
    key = os.environ["AZURE_MAPS_SUBSCRIPTION_KEY"]
    response = requests.get(
        "https://atlas.microsoft.com/search/address/json",
        params={
            "api-version": "1.0",
            "subscription-key": key,
            "query": "Houston",
        },
        timeout=10,
    )
    response.raise_for_status()
    assert response.json()["results"]


@check("Azure AI Search")
def test_search():
    endpoint = os.environ.get("AZURE_SEARCH_ENDPOINT", "").strip()
    key = os.environ.get("AZURE_SEARCH_ADMIN_KEY", "").strip()
    index_name = os.environ.get("AZURE_SEARCH_INDEX_NAME", "terrasignal-knowledge").strip()

    if not endpoint or not key:
        raise RuntimeError("Missing AZURE_SEARCH_ENDPOINT or AZURE_SEARCH_ADMIN_KEY")

    from azure.core.credentials import AzureKeyCredential
    from azure.search.documents.indexes import SearchIndexClient

    client = SearchIndexClient(endpoint, AzureKeyCredential(key))
    names = [idx.name for idx in client.list_indexes()]
    assert index_name in names, f"Index '{index_name}' not found"


if __name__ == "__main__":
    print("\nTerraSignal — Connection Verification")
    print("=" * 55)

    test_openai()
    test_cosmos()
    test_translator()
    test_maps()
    test_search()

    print("=" * 55)
    passed = sum(1 for v in results.values() if v[0] == "OK")
    total = len(results)
    print(f"\nResult: {passed}/{total} services reachable")

    if passed < total:
        print("\nFailed services — check your .env values:")
        for name, (status, err) in results.items():
            if status == "FAIL":
                print(f"  - {name}: {err}")
        sys.exit(1)
    else:
        print("All services connected. Ready to build!\n")
