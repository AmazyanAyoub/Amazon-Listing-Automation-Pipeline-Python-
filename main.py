"""
Per-image pipeline with per-step resume.
Each step is skipped if its output already exists.
"""

import os
import json
from mockup_generator import generate_mockups, INPUT_DIR
from description_generator import generate_descriptions
from s3_uploader import upload_mockups
from flat_file_writer import write_flat_files, MARKETPLACES

OUTPUT_DIR = "Output"


def mockups_done(base_sku: str) -> bool:
    folder = os.path.join(OUTPUT_DIR, base_sku)
    return os.path.isdir(os.path.join(folder, "PORTRAIT")) or \
           os.path.isdir(os.path.join(folder, "LANDSCAPE"))


def descriptions_done(base_sku: str) -> bool:
    return os.path.exists(os.path.join(OUTPUT_DIR, base_sku, f"{base_sku}_ai_content.json"))


def flatfiles_done(base_sku: str) -> bool:
    folder = os.path.join(OUTPUT_DIR, base_sku)
    return all(
        os.path.exists(os.path.join(folder, f"{base_sku}_{m}_filled.xlsm"))
        for m in MARKETPLACES
    )


def load_ai_content(base_sku: str) -> dict:
    json_path = os.path.join(OUTPUT_DIR, base_sku, f"{base_sku}_ai_content.json")
    with open(json_path, encoding="utf-8") as f:
        return json.load(f)


def main():
    image_files = sorted(
        f for f in os.listdir(INPUT_DIR)
        if f.lower().endswith((".png", ".jpg", ".jpeg"))
    )
    if not image_files:
        print(f"No images found in {INPUT_DIR}")
        return

    print(f"Found {len(image_files)} image(s).\n")

    for idx, img_file in enumerate(image_files, 1):
        base_sku = os.path.splitext(img_file)[0]
        print("=" * 55)
        print(f"IMAGE {idx}/{len(image_files)}: {img_file}")
        print("=" * 55)

        # Fully done? skip entirely
        if mockups_done(base_sku) and descriptions_done(base_sku) and flatfiles_done(base_sku):
            print(f"⏭️  {base_sku} already fully processed — skipping.\n")
            continue

        # STEP 1 — Mockups
        if mockups_done(base_sku):
            print("\n-- STEP 1: Mockups — already done, skipping --")
        else:
            print("\n-- STEP 1: Mockups --")
            generate_mockups(only_image=img_file)

        # STEP 2 — Descriptions
        if descriptions_done(base_sku):
            print("\n-- STEP 2: Descriptions — already done, loading from disk --")
            ai_content = load_ai_content(base_sku)
        else:
            print("\n-- STEP 2: Descriptions --")
            ai_content = generate_descriptions(only_image=img_file)

        # STEP 3 — S3 Upload (always run; cheap and ensures URLs are fresh)
        print("\n-- STEP 3: S3 Upload --")
        url_map = upload_mockups(only_sku=base_sku)

        # STEP 4 — Flat Files
        if flatfiles_done(base_sku):
            print("\n-- STEP 4: Flat Files — already done, skipping --")
        else:
            print("\n-- STEP 4: Flat Files --")
            write_flat_files(ai_content, url_map, only_sku=base_sku)

        print(f"\n✅ DONE: {base_sku}\n")

    print("=" * 55)
    print("ALL IMAGES COMPLETE")
    print("=" * 55)


if __name__ == "__main__":
    main()