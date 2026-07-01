import json
from flat_file_writer import write_marketplace, MARKETPLACES

def main():
    with open("ai_content.json", encoding="utf-8") as f:
        ai_content = json.load(f)

    url_map = {}

    for market, config in MARKETPLACES.items():
        print(f"Writing {market} flat file...")
        try:
            write_marketplace(market, config, ai_content, url_map)
            print(f"  ✓ {market} done.")
        except Exception as e:
            print(f"  ✗ {market} FAILED: {e}")

    print("\nAll markets done.")

if __name__ == "__main__":
    main()