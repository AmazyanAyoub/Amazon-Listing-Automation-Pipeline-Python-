"""
Flat File Writer

- Reads product structure from catalog.get_products(market)
- Takes ai_content {base_sku: {name, description, bullets, generic_keyword}}
- Takes url_map {placeholder_url: real_s3_url} from s3_uploader
- Opens each marketplace XLSM template, keeps header rows 1-5 untouched
- Writes 1 parent + 16 child rows per product starting at row 6
- Saves AMZ_US_filled.xlsm and AMZ_UK_filled.xlsm
"""

from __future__ import annotations
from logging import config
import os
from datetime import date

import openpyxl

from catalog import get_products, BRAND, CONSTANTS

# ── Config ────────────────────────────────────────────────────────────────────

DATA_ROW = 8

CA_CONTACT = (
    "Rory Callan\n"
    "Ballymakellett\n"
    "Ravensdale, Dundalk\n"
    "Co. Louth\n"
    "Ireland\n"
    "A91 C840\n"
    "Tel. 00353-858723684"
)

MARKETPLACES = {
    "US": {
        "template":       "Templates/AMZ_US FLAT FILE.xlsm",
        "output_pattern": "Output/{base_sku}/{base_sku}_US_filled.xlsm",
        "sheet":          "Template",
        "mid":            "ATVPDKIKX0DER",
        "lang":           "en_US",
        "list_price_suffix": "value",
        "size_suffix":       "inches",
    },
    "CA": {
        "template":          "Templates/AMZ_CA FLAT FILE.xlsm",
        "output_pattern":    "Output/{base_sku}/{base_sku}_CA_filled.xlsm",
        "sheet":             "Template",
        "mid":               "A2EUQ1WTGCTBG2",
        "lang":              "en_CA",
        "list_price_suffix": "value",
        "size_suffix":       "inches",
        "sku_field":         "contribution_sku#1.value",
        "product_id_type_field": "amzn1.volt.ca.product_id_type",
        "data_row":           7,
    },
    "UK": {
        "template":       "Templates/AMZ_UK FLAT FILE.xlsm",
        "output_pattern": "Output/{base_sku}/{base_sku}_UK_filled.xlsm",
        "sheet":          "Template",
        "mid":            "A1F83G8C2ARO7P",
        "lang":           "en_GB",
        "list_price_suffix": "value_with_tax",
        "size_suffix":       "cm",
        "theme_index": 5,
    },
    "DE": {
        "template":       "Templates/AMZ_DE FLAT FILE.xlsm",
        "output_pattern": "Output/{base_sku}/{base_sku}_DE_filled.xlsm",
        "sheet":          "Vorlage",
        "mid":            "A1PA6795UKMFR9",
        "lang":           "de_DE",
        "list_price_suffix": "value_with_tax",
        "size_suffix":       "cm",
    },
    "IT": {
        "template":       "Templates/AMZ_IT FLAT FILE.xlsm",
        "output_pattern": "Output/{base_sku}/{base_sku}_IT_filled.xlsm",
        "sheet":          "Modello",
        "mid":            "APJ6JRA9NG5V4",
        "lang":           "it_IT",
        "list_price_suffix": "value_with_tax",
        "size_suffix":       "cm",
        "data_row":        7,
    },
    "FR": {
        "template":       "Templates/AMZ_FR FLAT FILE.xlsm",
        "output_pattern": "Output/{base_sku}/{base_sku}_FR_filled.xlsm",
        "sheet":          "Modèle",
        "mid":            "A13V1IB3VIYZZH",
        "lang":           "fr_FR",
        "list_price_suffix": "value_with_tax",
        "size_suffix":       "cm",
    },
    "ES": {
        "template":       "Templates/AMZ_ES FLAT FILE.xlsm",
        "output_pattern": "Output/{base_sku}/{base_sku}_ES_filled.xlsm",
        "sheet":          "Plantilla",
        "mid":            "A1RKKUPIHCS9HS",
        "lang":           "es_ES",
        "list_price_suffix": "value_with_tax",
        "size_suffix":       "cm",
        "data_row":        7,
    },
    # "NL": {"template": "Templates/AMZ_NL FLAT FILE.xlsm", 
    #        "output_pattern": "Output/{base_sku}_NL_filled.xlsm",
    #         "sheet": "Sjabloon", 
    #         "mid": "A1805IZSGTT6HS", 
    #         "lang": "nl_NL",
    #         "list_price_suffix": "value_with_tax", 
    #         "size_suffix": "cm", 
    #         "data_row": 7
    # },
    # "SE": {"template": "Templates/AMZ_SE FLAT FILE.xlsm", "output_pattern": "Output/{base_sku}_SE_filled.xlsm",
    #     "sheet": "Mall", "mid": "A2NODRKZP88ZB9", "lang": "sv_SE",
    #     "list_price_suffix": "value_with_tax", "size_suffix": "cm", "data_row": 7},
    # "PL": {"template": "Templates/AMZ_PL FLAT FILE.xlsm", "output_pattern": "Output/{base_sku}_PL_filled.xlsm",
    #     "sheet": "Szablon", "mid": "A1C3SOZRARQ6R3", "lang": "pl_PL",
    #     "list_price_suffix": "value_with_tax", "size_suffix": "cm", "data_row": 7},
    # "BE": {"template": "Templates/AMZ_BE FLAT FILE.xlsm", "output_pattern": "Output/{base_sku}_BE_filled.xlsm",
    #     "sheet": "Modèle", "mid": "AMEN7PMS3EDWL", "lang": "fr_BE",
    #     "list_price_suffix": "value_with_tax", "size_suffix": "cm", "data_row": 7},
}


# ── Field name builder ───────────────────────────────────────────────────────

# ADD this helper function
def get_const(key: str, market_cfg: dict):
    lc = market_cfg.get("localized_constants", {})
    if key in lc:
        return lc[key]
    if key in market_cfg:
        return market_cfg[key]
    return CONSTANTS.get(key, "")

def build_fields(mid: str, lang: str, list_price_suffix: str, theme_index: int = 1, config: dict = {}) -> dict[str, str]:
    """All Amazon machine-readable field names for a given marketplace."""
    return {
        # ── Identity ─────────────────────────────────────────────────────────
        "sku": "contribution_sku#1.value",
        "ptype":       "product_type#1.value",
        "action":      "::record_action",
        "parentage":   f"parentage_level[marketplace_id={mid}]#1.value",
        "parent_sku":  f"child_parent_sku_relationship[marketplace_id={mid}]#1.parent_sku",
        "variation":   "variation_theme#1.name",
        "name":        f"item_name[marketplace_id={mid}][language_tag={lang}]#1.value",
        "brand":       f"brand[marketplace_id={mid}][language_tag={lang}]#1.value",
        "manufacturer": f"manufacturer[marketplace_id={mid}][language_tag={lang}]#1.value",
        "product_id_type": config.get("product_id_type_field", "amzn1.volt.ca.product_id_type"),
        "item_type_keyword":  f"item_type_keyword[marketplace_id={mid}]#1.value",
        "browse_node":        f"recommended_browse_nodes[marketplace_id={mid}]#1.value",
        "package_level":     f"package_level[marketplace_id={mid}]#1.value",
        "finish_type": f"finish_type[marketplace_id={mid}][language_tag={lang}]#1.value",

        # ── Images ───────────────────────────────────────────────────────────
        "main_img":    f"main_product_image_locator[marketplace_id={mid}]#1.media_location",
        **{f"img{n}":  f"other_product_image_locator_{n}[marketplace_id={mid}]#1.media_location"
           for n in range(1, 9)},

        # ── Content (title/description/bullets/keywords) ─────────────────────
        "description": f"product_description[marketplace_id={mid}][language_tag={lang}]#1.value",
        **{f"bullet{n}": f"bullet_point[marketplace_id={mid}][language_tag={lang}]#{n}.value"
           for n in range(1, 6)},
        **{f"keyword{n}": f"generic_keyword[marketplace_id={mid}][language_tag={lang}]#{n}.value"
           for n in range(1, 6)},

        # ── Attributes ───────────────────────────────────────────────────────
        "color":        f"color[marketplace_id={mid}][language_tag={lang}]#1.value",
        "color_family": f"color_family[marketplace_id={mid}][language_tag={lang}]#1.value",
        "size":         f"size[marketplace_id={mid}][language_tag={lang}]#1.value",
        "style":        f"style[marketplace_id={mid}][language_tag={lang}]#1.value",
        "orientation":  f"orientation[marketplace_id={mid}][language_tag={lang}]#1.value",
        "material":     f"material[marketplace_id={mid}][language_tag={lang}]#1.value",
        "paper_finish": f"paper_finish[marketplace_id={mid}]#1.value",
        "wall_art_form": f"wall_art_form[marketplace_id={mid}]#1.value",
        "item_shape":   f"item_shape[marketplace_id={mid}][language_tag={lang}]#1.value",
        "frame_type":   f"frame[marketplace_id={mid}]#1.type[language_tag={lang}]#1.value",
        "frame_material": f"frame[marketplace_id={mid}]#1.material[language_tag={lang}]#1.value",
        "is_framed":    f"is_framed[marketplace_id={mid}]#1.value",
        "is_customizable": f"is_customizable[marketplace_id={mid}]#1.value",
        "special_feature": f"special_feature[marketplace_id={mid}][language_tag={lang}]#1.value",
        "mounting_type": f"mounting_type[marketplace_id={mid}][language_tag={lang}]#1.value",
        "customer_package_type": f"customer_package_type[marketplace_id={mid}][language_tag={lang}]#1.value",
        "age_range_description": f"age_range_description[marketplace_id={mid}][language_tag={lang}]#1.value",
        "recommended_uses_for_product": f"recommended_uses_for_product[marketplace_id={mid}][language_tag={lang}]#1.value",
        "number_of_items": f"number_of_items[marketplace_id={mid}]#1.value",

        # ── Dimensions ───────────────────────────────────────────────────────
        "item_length":      f"item_length_width[marketplace_id={mid}]#1.length.value",
        "item_length_unit": f"item_length_width[marketplace_id={mid}]#1.length.unit",
        "item_width":       f"item_length_width[marketplace_id={mid}]#1.width.value",
        "item_width_unit":  f"item_length_width[marketplace_id={mid}]#1.width.unit",
        "pkg_length":      f"item_package_dimensions[marketplace_id={mid}]#1.length.value",
        "pkg_length_unit": f"item_package_dimensions[marketplace_id={mid}]#1.length.unit",
        "pkg_width":       f"item_package_dimensions[marketplace_id={mid}]#1.width.value",
        "pkg_width_unit":  f"item_package_dimensions[marketplace_id={mid}]#1.width.unit",
        "pkg_height":      f"item_package_dimensions[marketplace_id={mid}]#1.height.value",
        "pkg_height_unit": f"item_package_dimensions[marketplace_id={mid}]#1.height.unit",
        "pkg_weight":      f"item_package_weight[marketplace_id={mid}]#1.value",
        "pkg_weight_unit": f"item_package_weight[marketplace_id={mid}]#1.unit",
        "item_weight":      f"item_weight[marketplace_id={mid}]#1.value",
        "item_weight_unit": f"item_weight[marketplace_id={mid}]#1.unit",

        # ── Offer / fulfillment ──────────────────────────────────────────────
        "condition":   f"condition_type[marketplace_id={mid}]#1.value",
        "price":       f"purchasable_offer[marketplace_id={mid}][audience=ALL]#1.our_price#1.schedule#1.value_with_tax",
        "list_price":  f"list_price[marketplace_id={mid}]#1.{list_price_suffix}",
        "channel":     "fulfillment_availability#1.fulfillment_channel_code",
        "quantity":    "fulfillment_availability#1.quantity",
        "lead_time":   "fulfillment_availability#1.lead_time_to_ship_max_days",
        "mfr_contact": f"manufacturer_contact_information[marketplace_id={mid}][language_tag={lang}]#1.value",
        "list_currency": f"list_price[marketplace_id={mid}]#1.currency",
        "shipping_group": f"merchant_shipping_group[marketplace_id={mid}]#1.value",
        "release_date":   f"merchant_release_date[marketplace_id={mid}]#1.value",

        # ── Logistics ────────────────────────────────────────────────────────
        "country_of_origin":  f"country_of_origin[marketplace_id={mid}]#1.value",
        "batteries_required": f"batteries_required[marketplace_id={mid}]#1.value",
        "theme": f"theme[marketplace_id={mid}][language_tag={lang}]#{theme_index}.value",
        "gpsr_email": f"gpsr_manufacturer_reference[marketplace_id={mid}]#1.gpsr_manufacturer_email_address",
        "dsa_email": f"dsa_responsible_party_address[marketplace_id={mid}]#1.value",
        "safety_info": f"compliance_media[marketplace_id={mid}][content_language={lang}][content_type=safety_information]#1.source_location",
        "gpsr_attestation": f"gpsr_safety_attestation[marketplace_id={mid}]#1.value",
    }


# ── Helpers ───────────────────────────────────────────────────────────────────

def build_col_map(sheet) -> dict[str, int]:
    """Map row-5 field names → column index."""
    col_map = {}
    for c in range(1, sheet.max_column + 1):
        val = sheet.cell(5, c).value
        if val:
            col_map[str(val)] = c
    return col_map


def write_cell(sheet, col_map: dict, row: int, field: str, value) -> None:
    """Write a cell only if value is non-None and the column exists."""
    if value is None or value == "":
        return
    if field not in col_map:
        return
    sheet.cell(row, col_map[field]).value = value


# ── Title builder ─────────────────────────────────────────────────────────────

def build_child_title(base_title: str, size: str, size_unit_word: str, frame_localized: str) -> str:
    suffix = f" ({size} {size_unit_word}, {frame_localized})"
    full   = f"{base_title}{suffix}"
    if len(full) > 75:
        max_base = 75 - len(suffix)
        full = f"{base_title[:max_base].rstrip()}{suffix}"
    return full


# ── Per-marketplace writer ────────────────────────────────────────────────────

def write_marketplace(
    market: str,
    config: dict,
    ai_content: dict[str, dict],
    url_map: dict[str, str],
    only_sku: str | None = None,
) -> None:
    from catalog import MARKETS   # local import to avoid circular issues if any
    market_cfg = MARKETS[market]

    F = build_fields(config["mid"], config["lang"], config["list_price_suffix"], config.get("theme_index", 1), config)
    size_unit_word = config["size_suffix"]   # "inches" or "cm" — used in title text only

    products = get_products(market)
    if only_sku:
        products = [p for p in products if p["base_sku"] == only_sku]
    today    = date.today().isoformat()

    def resolve(url: str) -> str:
        return url_map.get(url, url)

    # One file per product
    for product in products:
        base_sku   = product["base_sku"]
        parent_sku = product["sku"]
        lang_code    = config["lang"][:2]   # "en_US" → "en", "de_DE" → "de", etc.
        ai_by_lang   = ai_content.get(base_sku, {})
        ai           = ai_by_lang.get(lang_code, ai_by_lang.get("en", {}))
        title        = ai.get("name", "")
        description  = ai.get("description", "")
        bullets      = ai.get("bullets", [])
        keyword_sets = ai.get("keyword_sets", [])

        # Fresh template per product
        wb      = openpyxl.load_workbook(config["template"], keep_vba=True)
        sheet   = wb[config["sheet"]]
        col_map = build_col_map(sheet)

        # Clear example data rows
        for row in sheet.iter_rows(min_row=config.get("data_row", DATA_ROW) - 1, max_row=sheet.max_row):
            for cell in row:
                cell.value = None

        def wc(row_idx: int, key: str, value) -> None:
            write_cell(sheet, col_map, row_idx, F[key], value)

        r = config.get("data_row", DATA_ROW)

        start_row = r

        # ── PARENT ROW ────────────────────────────────────────────────────────
        wc(r, "sku",       parent_sku)
        wc(r, "ptype",     CONSTANTS["product_type"])
        wc(r, "action",    get_const("listing_action", market_cfg))
        wc(r, "parentage", market_cfg.get("localized_constants", {}).get("parentage_parent", "Parent"))
        wc(r, "variation", CONSTANTS["variation_theme"])
        wc(r, "name",      title)
        wc(r, "brand",     product["brand"])
        wc(r, "gpsr_email", get_const("gpsr_email", market_cfg))
        if market in ("DE", "FR", "IT", "ES"):
            wc(r, "dsa_email",        get_const("gpsr_email", market_cfg))
            wc(r, "safety_info",      get_const("safety_info", market_cfg))
            wc(r, "gpsr_attestation", get_const("gpsr_attestation", market_cfg))
        wc(r, "manufacturer", product["brand"])
        wc(r, "product_id_type",   get_const("product_id_type",    market_cfg))
        wc(r, "item_type_keyword", market_cfg["browse_node"])
        wc(r, "browse_node",       market_cfg["browse_node"])
        wc(r, "package_level",     get_const("package_level",      market_cfg))
        wc(r, "theme", ai.get("theme", ""))
        wc(r, "description", description)
        for n, bullet in enumerate(bullets[:5], 1):
            wc(r, f"bullet{n}", bullet)

        row_index = r - start_row
        row_kws = keyword_sets[row_index * 5 : (row_index + 1) * 5]
        for n, kw in enumerate(row_kws, 1):
            wc(r, f"keyword{n}", kw)

        wc(r, "main_img", resolve(product["main_image"]))
        for n, img_url in enumerate(product["other_images"][:8], 1):
            wc(r, f"img{n}", resolve(img_url))

        if market == "CA":
            wc(r, "mfr_contact", "County Louth")
            wc(r, "list_currency", "CAD")
            if product["variations"]:
                wc(r, "list_price", product["variations"][0]["list_price"])

        wc(r, "color",         CONSTANTS["color"])
        wc(r, "color_family",  CONSTANTS["color_family"])
        wc(r, "orientation",   CONSTANTS["orientation"])
        if market != "DE":
            wc(r, "material",      CONSTANTS["material"])
        if market not in ("UK", "DE", "IT", "FR", "ES"):
            wc(r, "paper_finish",  CONSTANTS["paper_finish"])
        if market not in ("DE", "IT", "FR", "ES"):
            wc(r, "wall_art_form", CONSTANTS["wall_art_form"])
        wc(r, "item_shape", get_const("item_shape", market_cfg))
        if market != "DE":
            wc(r, "frame_material", CONSTANTS["frame_material"])
        wc(r, "is_customizable",   get_const("is_customizable",    market_cfg))
        wc(r, "special_feature", CONSTANTS["special_feature"])
        wc(r, "mounting_type",   CONSTANTS["mounting_type"])
        if market != "DE":
            wc(r, "customer_package_type", CONSTANTS["customer_package_type"])
        if market != "IT":
            wc(r, "age_range_description", CONSTANTS["age_range_description"])
        if market not in ("FR", "ES"):
            wc(r, "recommended_uses_for_product", CONSTANTS["recommended_uses_for_product"])
        wc(r, "number_of_items", CONSTANTS["number_of_items"])
        wc(r, "country_of_origin", get_const("country_of_origin", market_cfg))
        wc(r, "batteries_required",get_const("batteries_required", market_cfg))
        r += 1

        # ── CHILD ROWS (16) ───────────────────────────────────────────────────
        for var in product["variations"]:
            child_title = build_child_title(title, var["size"], size_unit_word, var["frame_localized"])

            wc(r, "sku",        var["sku"])
            wc(r, "ptype",      CONSTANTS["product_type"])
            wc(r, "action", get_const("listing_action", market_cfg))
            wc(r, "parentage", market_cfg.get("localized_constants", {}).get("parentage_child", "Child"))
            wc(r, "parent_sku", parent_sku)
            wc(r, "variation",  CONSTANTS["variation_theme"])
            wc(r, "name",       child_title)
            wc(r, "brand",      product["brand"])
            wc(r, "manufacturer", product["brand"])
            wc(r, "product_id_type",   get_const("product_id_type",    market_cfg))
            wc(r, "item_type_keyword", market_cfg["browse_node"])
            wc(r, "browse_node",       market_cfg["browse_node"])
            wc(r, "package_level",     get_const("package_level",      market_cfg))
            wc(r, "theme", ai.get("theme", ""))
            wc(r, "finish_type",    var["frame_localized"])

            wc(r, "description", description)   
            for n, bullet in enumerate(bullets[:5], 1):
                wc(r, f"bullet{n}", bullet)

            row_index = r - start_row
            row_kws = keyword_sets[row_index * 5 : (row_index + 1) * 5]
            for n, kw in enumerate(row_kws, 1):
                wc(r, f"keyword{n}", kw)

            wc(r, "color",        var["color"])
            wc(r, "color_family", CONSTANTS["color_family"])
            if market == "CA":
                from catalog import CA_SIZE_TAB
                wc(r, "size", CA_SIZE_TAB.get(var["size"], var["size"]))
            else:
                wc(r, "size", var["size"])
            wc(r, "style",        var["frame_localized"])
            wc(r, "orientation",  var["orientation"])
            wc(r, "frame_type",   var["frame_localized"])
            if market != "DE":
                wc(r, "frame_material", CONSTANTS["frame_material"])
            is_framed_val = var["is_framed"]
            lc = market_cfg.get("localized_constants", {})
            if is_framed_val == "Yes":
                is_framed_val = lc.get("is_framed_yes", "Yes")
            elif is_framed_val == "No":
                is_framed_val = lc.get("is_framed_no", "No")
            wc(r, "is_framed", is_framed_val)

            if market != "DE":
                wc(r, "material",      CONSTANTS["material"])
            if market not in ("UK", "DE", "IT", "FR", "ES"):
                wc(r, "paper_finish", CONSTANTS["paper_finish"])
            if market not in ("DE", "IT", "FR", "ES"):
                wc(r, "wall_art_form", CONSTANTS["wall_art_form"])
            wc(r, "item_shape", get_const("item_shape", market_cfg))
            wc(r, "is_customizable",   get_const("is_customizable",    market_cfg))
            wc(r, "special_feature", CONSTANTS["special_feature"])
            wc(r, "mounting_type",   CONSTANTS["mounting_type"])
            if market != "DE":
                wc(r, "customer_package_type", CONSTANTS["customer_package_type"])
            if market not in ("IT", "DE"):
                wc(r, "age_range_description", CONSTANTS["age_range_description"])
            if market not in ("FR", "ES"):
                wc(r, "recommended_uses_for_product", CONSTANTS["recommended_uses_for_product"])
            wc(r, "number_of_items", CONSTANTS["number_of_items"])

            dims = var["item_dims"]
            pkg  = var["package"]
            wc(r, "item_length",      dims["length"])
            wc(r, "item_length_unit", var.get("item_size_unit", var["size_unit"]))
            wc(r, "item_width",       dims["width"])
            wc(r, "item_width_unit",  var.get("item_size_unit", var["size_unit"]))
            wc(r, "pkg_length",       pkg["length"])
            wc(r, "pkg_length_unit",  var["size_unit"])
            wc(r, "pkg_width",        pkg["width"])
            wc(r, "pkg_width_unit",   var["size_unit"])
            wc(r, "pkg_height",       pkg["height"])
            wc(r, "pkg_height_unit",  var["size_unit"])
            wc(r, "pkg_weight",       pkg["weight"])
            wc(r, "pkg_weight_unit",  var["weight_unit"])
            wc(r, "item_weight",      pkg["weight"])
            wc(r, "item_weight_unit", var["weight_unit"])

            wc(r, "condition",         get_const("condition",          market_cfg))
            wc(r, "price",       var["price"])
            wc(r, "list_price",  var["list_price"])
            wc(r, "channel",     CONSTANTS["channel"])
            if market == "CA":
                wc(r, "mfr_contact", "County Louth")
                wc(r, "list_currency", "CAD")
                
            wc(r, "quantity",    var["qty"])
            wc(r, "lead_time",   CONSTANTS["lead_time"])
            wc(r, "shipping_group", market_cfg["shipping_group"])
            wc(r, "release_date",   today)

            wc(r, "country_of_origin", get_const("country_of_origin", market_cfg))
            wc(r, "batteries_required",get_const("batteries_required", market_cfg))
            if market in ("DE", "FR", "IT", "ES", "NL", "SE", "PL", "BE"):
                wc(r, "gpsr_email",       get_const("gpsr_email",       market_cfg))
                wc(r, "dsa_email",        get_const("gpsr_email",       market_cfg))
                wc(r, "safety_info",      get_const("safety_info",      market_cfg))
                wc(r, "gpsr_attestation", get_const("gpsr_attestation", market_cfg))

            imgs = [resolve(u) for u in var["images"]]
            if imgs:
                wc(r, "main_img", imgs[0])
                for n, img_url in enumerate(imgs[1:9], 1):
                    wc(r, f"img{n}", img_url)

            r += 1

        # Save this product's file
        output_path = config["output_pattern"].format(base_sku=base_sku)
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        wb.save(output_path)
        print(f"  Saved: {output_path}  ({r - start_row} rows)")


# ── Main ──────────────────────────────────────────────────────────────────────

def write_flat_files(
    ai_content: dict[str, dict] | None = None,
    url_map: dict[str, str] | None = None,
    only_sku: str | None = None,
) -> None:
    ai_content = ai_content or {}
    url_map    = url_map    or {}

    for market, config in MARKETPLACES.items():
        print(f"\nWriting {market} flat files (one per product)...")
        write_marketplace(market, config, ai_content, url_map, only_sku=only_sku)

    print("\nAll flat files written.")


if __name__ == "__main__":
    write_flat_files()