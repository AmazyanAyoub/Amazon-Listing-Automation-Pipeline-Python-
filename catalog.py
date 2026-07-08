"""
Product catalog — constants + auto-generation from Input/ folder.

How it works:
    - Drop an image into Input/ (e.g. AMAZON_0001.jpg)
    - get_products("US") scans Input/ and returns one product per image
    - Each product gets 1 parent + 16 children (4 sizes × 4 frames, lettered A-P)
    - SKU pattern: parent = {base_sku}-parent, children = {base_sku}-{size}-{type}
    - Market controls country code, size unit, shipping group
"""

from __future__ import annotations
import os
from PIL import Image  
from urllib.parse import quote



# ── S3 / placeholder ──────────────────────────────────────────────────────────
PLACEHOLDER = "amazon-amz-testing-714196736005-eu-north-1-an"
REGION      = "eu-north-1"
INPUT_DIR   = "Input"


# ── Brand ─────────────────────────────────────────────────────────────────────
BRAND = "Wallbuddy"


# ── Variations: 4 frames × 4 sizes = 16 children (A-P) ───────────────────────
FRAMES = ["Unframed Print", "Black Framed", "Oak Framed", "Wrapped Canvas"]
FRAME_TYPE = {
    "Unframed Print": "P",
    "Black Framed":   "BF",
    "Oak Framed":     "OF",
    "Wrapped Canvas": "C",
}



# Per-size pricing (frame doesn't change price)
# Per-size pricing (frame doesn't change price)
# Price per (size, finish) combination — from client's pricing spec
PRICE_TABLE_INCH = {  # US + UK
    "12 x 16": {"Unframed Print": "19.99", "Black Framed": "69.00", "Oak Framed": "69.00", "Wrapped Canvas": "59.99"},
    "16 x 20": {"Unframed Print": "29.99", "Black Framed": "89.99", "Oak Framed": "89.99", "Wrapped Canvas": "69.99"},
    "18 x 24": {"Unframed Print": "39.99", "Black Framed": "109.99", "Oak Framed": "109.99", "Wrapped Canvas": "79.99"},
    "24 x 36": {"Unframed Print": "49.99", "Black Framed": "149.99", "Oak Framed": "149.99", "Wrapped Canvas": "99.99"},
}

PRICE_TABLE_UK = {  # US + UK
    "30 x 40": {"Unframed Print": "19.99", "Black Framed": "69.00", "Oak Framed": "69.00", "Wrapped Canvas": "59.99"},
    "40 x 50": {"Unframed Print": "29.99", "Black Framed": "89.99", "Oak Framed": "89.99", "Wrapped Canvas": "69.99"},
    "50 x 70": {"Unframed Print": "39.99", "Black Framed": "109.99", "Oak Framed": "109.99", "Wrapped Canvas": "79.99"},
    "60 x 90": {"Unframed Print": "49.99", "Black Framed": "149.99", "Oak Framed": "149.99", "Wrapped Canvas": "99.99"},
}

PRICE_TABLE_CA = {  # Canada (CAD)
    "12 x 16": {"Unframed Print": "34.99", "Black Framed": "111.49", "Oak Framed": "111.49", "Wrapped Canvas": "111.49"},
    "16 x 20": {"Unframed Print": "48.99", "Black Framed": "139.99", "Oak Framed": "139.99", "Wrapped Canvas": "139.99"},
    "18 x 24": {"Unframed Print": "62.99", "Black Framed": "167.99", "Oak Framed": "167.99", "Wrapped Canvas": "139.99"},
    "24 x 36": {"Unframed Print": "76.99", "Black Framed": "222.99", "Oak Framed": "222.99", "Wrapped Canvas": "167.99"},
}

PRICE_TABLE_DE = {
    "30 x 40": {"Unframed Print": "29.99", "Black Framed": "59.99", "Oak Framed": "59.99", "Wrapped Canvas": "79.99"},
    "40 x 50": {"Unframed Print": "39.99", "Black Framed": "89.99", "Oak Framed": "89.99", "Wrapped Canvas": "99.99"},
    "50 x 70": {"Unframed Print": "49.99", "Black Framed": "109.99", "Oak Framed": "109.99", "Wrapped Canvas": "109.99"},
    "60 x 90": {"Unframed Print": "59.99", "Black Framed": "139.99", "Oak Framed": "139.99", "Wrapped Canvas": "139.99"},
}

PRICE_TABLE_FR = {
    "30 x 40": {"Unframed Print": "34.99", "Black Framed": "69.99", "Oak Framed": "69.99", "Wrapped Canvas": "99.99"},
    "40 x 50": {"Unframed Print": "44.99", "Black Framed": "109.99", "Oak Framed": "109.99", "Wrapped Canvas": "129.99"},
    "50 x 70": {"Unframed Print": "54.99", "Black Framed": "129.99", "Oak Framed": "129.99", "Wrapped Canvas": "139.99"},
    "60 x 90": {"Unframed Print": "64.99", "Black Framed": "169.99", "Oak Framed": "169.99", "Wrapped Canvas": "189.99"},
}

PRICE_TABLE_IT = {
    "30 x 40": {"Unframed Print": "34.99", "Black Framed": "74.99", "Oak Framed": "74.99", "Wrapped Canvas": "99.99"},
    "40 x 50": {"Unframed Print": "49.99", "Black Framed": "129.99", "Oak Framed": "129.99", "Wrapped Canvas": "129.99"},
    "50 x 70": {"Unframed Print": "59.99", "Black Framed": "144.99", "Oak Framed": "144.99", "Wrapped Canvas": "139.99"},
    "60 x 90": {"Unframed Print": "69.99", "Black Framed": "199.99", "Oak Framed": "199.99", "Wrapped Canvas": "189.99"},
}

PRICE_TABLE_ES = {
    "30 x 40": {"Unframed Print": "29.99", "Black Framed": "69.99", "Oak Framed": "69.99", "Wrapped Canvas": "99.99"},
    "40 x 50": {"Unframed Print": "44.99", "Black Framed": "109.99", "Oak Framed": "109.99", "Wrapped Canvas": "129.99"},
    "50 x 70": {"Unframed Print": "54.99", "Black Framed": "129.99", "Oak Framed": "129.99", "Wrapped Canvas": "149.99"},
    "60 x 90": {"Unframed Print": "64.99", "Black Framed": "174.99", "Oak Framed": "174.99", "Wrapped Canvas": "199.99"},
}

# ADD this new table near the other ITEM_DIMS tables
ITEM_DIMS_CA = {
    "12 x 16": {"length": 40, "width": 30},
    "16 x 20": {"length": 50, "width": 40},
    "18 x 24": {"length": 70, "width": 50},
    "24 x 36": {"length": 90, "width": 60},
}

PACKAGE_INFO_CA = {
    "12 x 16": {"length": 46, "width": 36, "height": 1.3, "weight": 0.5},
    "16 x 20": {"length": 56, "width": 46, "height": 1.3, "weight": 0.7},
    "18 x 24": {"length": 76, "width": 56, "height": 1.3, "weight": 0.9},
    "24 x 36": {"length": 96, "width": 66, "height": 1.3, "weight": 1.2},
}


SIZES_INCH = ["12 x 16", "16 x 20", "18 x 24", "24 x 36"]
SIZES_CM = ["30 x 40", "40 x 50", "50 x 70", "60 x 90"]

# Item dimensions (longer edge × shorter edge), in INCHES
ITEM_DIMS_INCH = {
    "12 x 16": {"length": 16, "width": 12},
    "16 x 20": {"length": 20, "width": 16},
    "18 x 24": {"length": 24, "width": 18},
    "24 x 36": {"length": 36, "width": 24},
}

# Item dimensions in CENTIMETERS (for DE/FR/etc. later)
ITEM_DIMS_CM = {
    "30 x 40": {"length": 40, "width": 30},
    "40 x 50": {"length": 50, "width": 40},
    "50 x 70": {"length": 70, "width": 50},
    "60 x 90": {"length": 90, "width": 60},
}

# Package dimensions (L × W × H) and weight, INCHES + POUNDS
PACKAGE_INFO_INCH = {
    "12 x 16": {"length": 18, "width": 14, "height": 0.5, "weight": 0.65},
    "16 x 20": {"length": 22, "width": 18, "height": 0.5, "weight": 0.85},
    "18 x 24": {"length": 26, "width": 20, "height": 0.5, "weight": 1.10},
    "24 x 36": {"length": 38, "width": 26, "height": 0.5, "weight": 1.80},
}

# Weights in POUNDS (matches PACKAGE_INFO_INCH values, per client spec)
PACKAGE_INFO_CM = {
    "30 x 40": {"length": 46, "width": 36, "height": 1.3, "weight": 0.65},
    "40 x 50": {"length": 56, "width": 46, "height": 1.3, "weight": 0.85},
    "50 x 70": {"length": 76, "width": 56, "height": 1.3, "weight": 1.10},
    "60 x 90": {"length": 96, "width": 66, "height": 1.3, "weight": 1.80},
}

ITEM_DIMS_UK = {
    "12 x 16": {"length": 40, "width": 30},
    "16 x 20": {"length": 50, "width": 40},
    "18 x 24": {"length": 60, "width": 45},
    "24 x 36": {"length": 90, "width": 60},
}

PACKAGE_INFO_UK = {
    "12 x 16": {"length": 46, "width": 36, "height": 1.3, "weight": 0.65},
    "16 x 20": {"length": 56, "width": 46, "height": 1.3, "weight": 0.85},
    "18 x 24": {"length": 66, "width": 51, "height": 1.3, "weight": 1.10},
    "24 x 36": {"length": 96, "width": 66, "height": 1.3, "weight": 1.80},
}

CA_SIZE_TAB = {
    "12 x 16": "30.5 x 40.6 cm",
    "16 x 20": "40.6 x 50.8 cm",
    "18 x 24": "45.7 x 61 cm",
    "24 x 36": "61 x 91 cm",
}

COUNTS = {
    "Unframed Print": 3,
    "Black Framed":   {"PORTRAIT": 4, "LANDSCAPE": 4},
    "Oak Framed":     {"PORTRAIT": 4, "LANDSCAPE": 4},
    "Wrapped Canvas": 3,
}

# marketplace -> its country infographic
MARKET_INFO = {
    "US": "USA", "UK": "UK", "DE": "GERMANY", "FR": "FRANCE",
    "IT": "ITALY", "ES": "SPAIN", "CA": "USA",
}

MARKET_INFO = {
    "US": "USA", "UK": "UK",
    "DE": "NO TAG", "FR": "NO TAG", "IT": "NO TAG", "ES": "NO TAG",
    "CA": "NO TAG",
    # "NL": "NO TAG", "SE": "NO TAG", "PL": "NO TAG", "BE": "NO TAG",
}

# infographic order after the mockups, per frame type
INFO_ORDER_FRAMED   = ["USA","UK","FRANCE","GERMANY","ITALY","SPAIN","NO TAG"]   # Black/Oak
INFO_ORDER_UNFRAMED = ["USA","UK","FRANCE","ITALY","GERMANY","SPAIN","NO TAG"]   # Unframed/Gallery

MOCK_ARTBOARDS = {
    "Black Framed":   {"PORTRAIT": ["2", "3", "4", "5"], "LANDSCAPE": ["1", "2", "3", "4"]},
    "Oak Framed":     {"PORTRAIT": ["1", "2", "3", "4"], "LANDSCAPE": ["1", "2", "3", "4"]},
    "Unframed Print": {"PORTRAIT": ["1", "2", "3"],      "LANDSCAPE": ["1", "2", "3"]},
    "Wrapped Canvas": {"PORTRAIT": ["1", "2", "3"],      "LANDSCAPE": ["1", "2", "3"]},
}

# ── Per-market settings ──────────────────────────────────────────────────────
MARKETS = {
    "US": {
        "country_code":     "US",
        "sizes":            SIZES_INCH,
        "item_dims":        ITEM_DIMS_INCH,
        "package_info":     PACKAGE_INFO_INCH,
        "prices":           PRICE_TABLE_INCH,
        "size_unit":        "Inches",
        "weight_unit":      "Pounds",
        "shipping_group":   "US Template",
        "browse_node":      "Home & Kitchen > Wall Art > Posters & Prints (prints)",
        "country_of_origin": "United States",
        "finish_translations": {
            "Unframed Print": "Unframed Print",
            "Black Framed":   "Black Framed",
            "Oak Framed":     "Oak Framed",
            "Wrapped Canvas": "Wrapped Canvas",
        },
        "localized_constants": {
            "parentage_parent": "parent",
            "parentage_child":  "child",
        },
    },
    "CA": {
        "country_code":      "CA",
        "sizes":             SIZES_INCH,
        "item_dims":         ITEM_DIMS_CA,     # inch values
        "package_info":      PACKAGE_INFO_CA,  # inch values
        "prices":            PRICE_TABLE_CA,
        "size_unit":         "Centimeters",
        "weight_unit":       "Pounds",
        "shipping_group":    "Canadian Shipping Apr2019",
        "browse_node":       "Home & Kitchen > Artwork > Posters & Prints (2223982011)",
        "country_of_origin": "United States",
        "finish_translations": {
            "Unframed Print": "Unframed Print",
            "Black Framed":   "Black Framed",
            "Oak Framed":     "Oak Framed",
            "Wrapped Canvas": "Wrapped Canvas",
        },
    },
    "UK": {
        "country_code":     "UK",
        "sizes":            SIZES_CM,            # titles say "12 x 16 inches"
        "item_dims":        ITEM_DIMS_CM,          # but dim values are cm
        "package_info":     PACKAGE_INFO_CM,
        "prices":           PRICE_TABLE_UK,
        "size_unit":        "Centimetres",
        "item_size_unit": "Centimeters",
        "weight_unit":      "Pounds",
        "shipping_group":   "Migrated Template",
        "browse_node":      "Home & Kitchen > Artwork > Posters & Prints (331991011)",
        "country_of_origin": "UK",
        "finish_translations": {
            "Unframed Print": "Unframed Print",
            "Black Framed":   "Black Framed",
            "Oak Framed":     "Oak Framed",
            "Wrapped Canvas": "Wrapped Canvas",
        },
        "localized_constants": { 
            "parentage_parent": "parent",
            "parentage_child":  "child",
        },
    },
    "DE": {
        "country_code":     "DE",
        "sizes":            SIZES_CM,
        "item_dims":        ITEM_DIMS_CM,
        "package_info":     PACKAGE_INFO_CM,
        "prices":           PRICE_TABLE_DE,
        "size_unit":        "Zentimeter",
        "weight_unit":      "Pfund",
        "shipping_group":   "AMZ DE Shipping",
        "browse_node":      "Home & Kitchen > Artwork > Posters & Prints (372854011)",
        "country_of_origin": "Deutschland",
        "gpsr_email": "rorycallan@wall-buddy.com",
        "safety_info": "Dekorative Wandkunst nur für den Innenbereich. Von offenen Flammen und Wärmequellen fernhalten. Vor der Verwendung sicher an der Wand befestigen.",
        "gpsr_attestation": "Nein",
        "dsa_email": "rorycallan@wall-buddy.com",
        "finish_translations": {
            "Unframed Print": "Ungerahmt",
            "Black Framed":   "Schwarz gerahmt",
            "Oak Framed":     "Eichenrahmen",
            "Wrapped Canvas": "Leinwandbild",
        },
        "localized_constants": {
            "listing_action":                "Erstellen oder Ersetzen (Vollständige Aktualisierung)",
            "product_id_type":               "GTIN-Freistellung",
            "package_level":                 "Einheit",
            "age_range_description":         "Erwachsener",
            "item_shape":                    "Rechteckig",
            "frame_material":                "Holz",
            "is_customizable":               "Nein",
            "orientation":                   "Hochformat",
            "mounting_type":                 "Wandmontage",
            "recommended_uses_for_product":  "Wanddekoration",
            "color":                         "Mehrfarbig",
            "color_family":                  "Mehrfarbig",
            "batteries_required":            "Nein",
            "condition":                     "Neu",
            "is_framed_no": "Nein",
            "is_framed_yes": "Ja",
            "parentage_parent": "Eltern",
            "parentage_child":  "Kind",
        },
    },
    "FR": {
        "country_code":     "FR",
        "sizes":            SIZES_CM,
        "item_dims":        ITEM_DIMS_CM,
        "package_info":     PACKAGE_INFO_CM,
        "prices":           PRICE_TABLE_FR,
        "size_unit":        "Centimètres",
        "weight_unit":      "Livres",
        "shipping_group":   "Modèle par défaut Amazon",
        "browse_node":      "Cuisine et Maison > Tableaux, posters et arts décoratifs > Affiches et reproductions (52254145031)",
        "country_of_origin": "France",
        "gpsr_email": "rorycallan@wall-buddy.com",
        "dsa_email": "rorycallan@wall-buddy.com",
        "safety_info": "Décoration murale à usage intérieur uniquement. Tenir éloigné des flammes nues et des sources de chaleur. Fixer solidement au mur avant utilisation.",
        "gpsr_attestation": "Non",
        "finish_translations": {
            "Unframed Print": "Impression sans cadre",
            "Black Framed":   "Cadre noir",
            "Oak Framed":     "Encadrement en chêne",
            "Wrapped Canvas": "Toile tendue",
        },
        "localized_constants": {
            "listing_action":       "Créer ou remplacer (actualisation complète)",
            "product_id_type":      "Exemption du GTIN",
            "package_level":        "Unité",
            "item_shape":           "Rectangulaire",
            "is_customizable":      "Non",
            "mounting_type":        "Montage mural",
            "condition":            "Nouveau",
            "channel":              "Expédié par le vendeur (par défaut)",
            "batteries_required":   "Non",
            "is_framed_yes":        "Oui",
            "is_framed_no":         "Non",
            "product_id_type": "Exemption du GTIN",
            "is_customizable":  "Non",
            "batteries_required": "Non",
            "condition":        "Nouveau",
        },
    },
    "IT": {
        "country_code":     "IT",
        "sizes":            SIZES_CM,
        "item_dims":        ITEM_DIMS_CM,
        "package_info":     PACKAGE_INFO_CM,
        "prices":           PRICE_TABLE_IT,
        "size_unit":        "Centimetri",
        "weight_unit":      "Libbre",
        "shipping_group":   "Modello Amazon predefinito",
        "browse_node":      "Casa e cucina > Decorazioni per interni > Arte > Poster e stampe (20690426031)",
        "country_of_origin": "Italia",
        "gpsr_email": "rorycallan@wall-buddy.com",
        "dsa_email": "rorycallan@wall-buddy.com",
        "safety_info": "Decorazione murale solo per uso interno. Tenere lontano da fiamme libere e fonti di calore. Fissare saldamente al muro prima dell'uso.",
        "gpsr_attestation": "No",
        "finish_translations": {
            "Unframed Print": "Senza cornice",
            "Black Framed":   "Cornice nera",
            "Oak Framed":     "Cornice in rovere",
            "Wrapped Canvas": "Tela su telaio",
        },
        "localized_constants": {
            "listing_action":               "Crea o sostituisci (aggiornamento completo)",
            "product_id_type":              "Esenzione GTIN",
            "package_level":                "Unità",
            "item_shape":                   "Rettangolare",
            "frame_material":               "Legna",
            "orientation":                  "Ritratto",
            "mounting_type":                "A parete",
            "recommended_uses_for_product": "Decorazione murale",
            "condition":                    "Nuovo",
            "channel":                      "Gestito dal venditore (default)",
            "is_framed_yes":                "Sì",
            "product_id_type": "Esenzione GTIN",
            "package_level":   "Unità",
            "condition":       "Nuovo",
        },
    },
    "ES": {
        "country_code":     "ES",
        "sizes":            SIZES_CM,
        "item_dims":        ITEM_DIMS_CM,
        "package_info":     PACKAGE_INFO_CM,
        "prices":           PRICE_TABLE_ES,
        "size_unit":        "Centímetros",
        "weight_unit":      "Libras",
        "shipping_group":   "Amazon_Spain_Shipping",
        "browse_node":      "Hogar y cocina > Obras de arte y material decorativo > Pósteres y grabados (56171440031)",
        "country_of_origin": "Spain",
        "gpsr_email": "rorycallan@wall-buddy.com",
        "dsa_email": "rorycallan@wall-buddy.com",
        "safety_info": "Arte decorativo de pared para uso exclusivo en interiores. Mantener alejado de llamas abiertas y fuentes de calor. Fijar firmemente a la pared antes de usar.",
        "gpsr_attestation": "No",
        "finish_translations": {
            "Unframed Print": "Sin marco",
            "Black Framed":   "Marco Black",
            "Oak Framed":     "Marco de Roble",
            "Wrapped Canvas": "Lienzo Estirado",
        },
        "localized_constants": {
            "listing_action":       "Crear o reemplazar (actualización completa)",
            "product_id_type":      "Exento de GTIN",
            "package_level":        "Unidad",
            "orientation":          "Retrato",
            "mounting_type":        "Montaje en pared",
            "condition":            "Nuevo",
            "channel":              "Logística por parte del vendedor (predeterminado)",
            "country_of_origin":    "España",
            "is_framed_yes":        "Sí",
            "is_framed_no":         "No",
            "product_id_type": "Exento de GTIN",
            "package_level":   "Unidad",
            "condition":       "Nuevo",
        },
    },
    # "NL": {
    #     "country_code":     "NL",
    #     "sizes":            SIZES_CM,
    #     "item_dims":        ITEM_DIMS_CM,
    #     "package_info":     PACKAGE_INFO_CM,
    #     "prices":           PRICE_TABLE_FR,
    #     "size_unit":        "Centimeter",
    #     "weight_unit":      "Pond",
    #     "shipping_group":   "Migrated Template",
    #     "browse_node":      "Home & Kitchen > Artwork > Posters & Prints (16473777031)",
    #     "country_of_origin": "Nederland",
    #     "gpsr_email": "rorycallan@wall-buddy.com",
    #     "dsa_email": "rorycallan@wall-buddy.com",
    #     "safety_info": "Decoratieve wandkunst uitsluitend voor gebruik binnenshuis. Uit de buurt van open vuur en warmtebronnen houden. Vóór gebruik stevig aan de muur bevestigen.",
    #     "gpsr_attestation": "Nee",
    #     "finish_translations": {
    #         "Unframed Print": "Ongelijst",
    #         "Black Framed":   "Zwart ingelijst",
    #         "Oak Framed":     "Eiken lijst",
    #         "Wrapped Canvas": "Canvas op spieraam",
    #     },
    #     "localized_constants": {
    #         "listing_action":       "Aanmaken of vervangen (volledige update)",
    #         "product_id_type":      "GTIN-vrijstelling",
    #         "package_level":        "Eenheid",
    #         "item_shape":           "Rechthoekig",
    #         "is_customizable":      "Nee",
    #         "mounting_type":        "Wandmontage",
    #         "condition":            "Nieuw",
    #         "channel":              "Fulfillment by Merchant (standaard)",
    #         "batteries_required":   "Nee",
    #         "is_framed_yes":        "Ja",
    #         "is_framed_no":         "Nee",
    #     },
    # },
    # "SE": {
    #     "country_code":     "SE",
    #     "sizes":            SIZES_CM,
    #     "item_dims":        ITEM_DIMS_CM,
    #     "package_info":     PACKAGE_INFO_CM,
    #     "prices":           PRICE_TABLE_DE,
    #     "size_unit":        "Centimeter",
    #     "weight_unit":      "Pund",
    #     "shipping_group":   "Migrated Template",
    #     "browse_node":      "Home & Kitchen > Artwork > Posters & Prints (20650243031)",
    #     "country_of_origin": "Sverige",
    #     "gpsr_email": "rorycallan@wall-buddy.com",
    #     "dsa_email": "rorycallan@wall-buddy.com",
    #     "safety_info": "Dekorativ väggkonst endast för inomhusbruk. Håll borta från öppen eld och värmekällor. Fäst ordentligt på väggen före användning.",
    #     "gpsr_attestation": "Nej",
    #     "finish_translations": {
    #         "Unframed Print": "Oramad",
    #         "Black Framed":   "Svart ram",
    #         "Oak Framed":     "Ekram",
    #         "Wrapped Canvas": "Uppspänd canvas",
    #     },
    #     "localized_constants": {
    #         "listing_action":       "Skapa eller ersätt (fullständig uppdatering)",
    #         "product_id_type":      "GTIN-undantag",
    #         "package_level":        "Enhet",
    #         "item_shape":           "Rektangulär",
    #         "is_customizable":      "Nej",
    #         "mounting_type":        "Väggmontering",
    #         "condition":            "Ny",
    #         "channel":              "Fulfillment by Merchant (Standard)",
    #         "batteries_required":   "Nej",
    #         "is_framed_yes":        "Ja",
    #         "is_framed_no":         "Nej",
    #     },
    # },
    # "PL": {
    #     "country_code":     "PL",
    #     "sizes":            SIZES_CM,
    #     "item_dims":        ITEM_DIMS_CM,
    #     "package_info":     PACKAGE_INFO_CM,
    #     "prices":           PRICE_TABLE_DE,
    #     "size_unit":        "Centymetry",
    #     "weight_unit":      "Funty",
    #     "shipping_group":   "Migrated Template",
    #     "browse_node":      "Dom i kuchnia > Sztuka > Plakaty (20853018031)",
    #     "country_of_origin": "Polska",
    #     "gpsr_email": "rorycallan@wall-buddy.com",
    #     "dsa_email": "rorycallan@wall-buddy.com",
    #     "safety_info": "Dekoracyjna sztuka ścienna wyłącznie do użytku wewnętrznego. Trzymać z dala od otwartego ognia i źródeł ciepła. Przed użyciem bezpiecznie zamocować na ścianie.",
    #     "gpsr_attestation": "Nie",
    #     "finish_translations": {
    #         "Unframed Print": "Bez ramy",
    #         "Black Framed":   "Czarna rama",
    #         "Oak Framed":     "Rama dębowa",
    #         "Wrapped Canvas": "Płótno na ramie",
    #     },
    #     "localized_constants": {
    #         "listing_action":       "Utwórz lub zastąp (pełna aktualizacja)",
    #         "product_id_type":      "Zwolnienie z GTIN",
    #         "package_level":        "Jednostka",
    #         "item_shape":           "Prostokątny",
    #         "is_customizable":      "Nie",
    #         "mounting_type":        "Montaż na ścianie",
    #         "condition":            "Nowy",
    #         "channel":              "Realizacja przez sprzedawcę (domyślne)",
    #         "batteries_required":   "Nie",
    #         "is_framed_yes":        "Tak",
    #         "is_framed_no":         "Nie",
    #     },
    # },
    # "BE": {
    #     "country_code":     "BE",
    #     "sizes":            SIZES_CM,
    #     "item_dims":        ITEM_DIMS_CM,
    #     "package_info":     PACKAGE_INFO_CM,
    #     "prices":           PRICE_TABLE_FR,
    #     "size_unit":        "Centimètres",
    #     "weight_unit":      "Livres",
    #     "shipping_group":   "Migrated Template",
    #     "browse_node":      "Cuisine et maison > Tableaux, posters et arts décoratifs > Affiches et estampes (27897854031)",
    #     "country_of_origin": "Belgique",
    #     "gpsr_email": "rorycallan@wall-buddy.com",
    #     "dsa_email": "rorycallan@wall-buddy.com",
    #     "safety_info": "Décoration murale à usage intérieur uniquement. Tenir éloigné des flammes nues et des sources de chaleur. Fixer solidement au mur avant utilisation.",
    #     "gpsr_attestation": "Non",
    #     "finish_translations": {
    #         "Unframed Print": "Impression sans cadre",
    #         "Black Framed":   "Cadre noir",
    #         "Oak Framed":     "Encadrement en chêne",
    #         "Wrapped Canvas": "Toile tendue",
    #     },
    #     "localized_constants": {
    #         "listing_action":       "Créer ou remplacer (actualisation complète)",
    #         "product_id_type":      "Exemption du GTIN",
    #         "package_level":        "Unité",
    #         "item_shape":           "Rectangulaire",
    #         "is_customizable":      "Non",
    #         "mounting_type":        "Montage mural",
    #         "condition":            "Nouveau",
    #         "channel":              "Expédié par le vendeur (par défaut)",
    #         "batteries_required":   "Non",
    #         "is_framed_yes":        "Oui",
    #         "is_framed_no":         "Non",
    #     },
    # },
}
    # DE will be added later (uses SIZES_CM + ITEM_DIMS_CM + PACKAGE_INFO_CM


# ── Listing constants (same for every listing) ───────────────────────────────
CONSTANTS = {
    "product_type":                 "WALL_ART",
    "product_id_type":              "GTIN Exempt",
    "item_type_keyword":            "Home & Kitchen > Wall Art > Posters & Prints (prints)",
    "package_level":                "Unit",
    "material":                     "Paper",
    "paper_finish":                 "Semi-Gloss",
    "wall_art_form":                "Poster",
    "frame_material":               "Wood",
    "item_shape":                   "Rectangular",
    "color":                        "Multicolored",
    "color_family":                 "Multicolor",
    "number_of_items":              1,
    "is_customizable":              "No",
    "is_framed_default":            "No",   # overridden per child (Yes for framed, No for unframed)
    "special_feature":              "Ready To Hang",
    "mounting_type":                "Wall Mount",
    "customer_package_type":        "Flat Pack",
    "age_range_description":        "Adult",
    "recommended_uses_for_product": "Wall Decoration",
    "country_of_origin":            "United States",
    "batteries_required":           "No",
    "condition":                    "New",
    "channel":                      "DEFAULT",
    "quantity":                     100,
    "lead_time":                    5,
    "variation_theme":              "FINISH_TYPE/SIZE",
    "listing_action":               "Create or Replace (Full Update)",
    "orientation":                  "Portrait",   # default for all listings
    "theme":                        "Animal",
}

# Letter sequence for 16 children
LETTERS = "ABCDEFGHIJKLMNOP"


# ── Helpers ──────────────────────────────────────────────────────────────────

def _url(sku: str, *path: str) -> str:
    encoded_sku  = quote(sku)
    encoded_path = "/".join(quote(p) for p in path)
    return f"https://{PLACEHOLDER}.s3.{REGION}.amazonaws.com/{encoded_sku}/{encoded_path}"


def _scan_input_skus() -> list[str]:
    """Read Input/ and return sorted base SKUs (filename without extension)."""
    if not os.path.isdir(INPUT_DIR):
        return []
    files = sorted(
        f for f in os.listdir(INPUT_DIR)
        if f.lower().endswith((".png", ".jpg", ".jpeg"))
    )
    return [os.path.splitext(f)[0] for f in files]

def _detect_orientation(base_sku: str) -> str:
    """Return 'PORTRAIT' or 'LANDSCAPE' based on the image's dimensions."""
    for ext in (".png", ".jpg", ".jpeg"):
        p = os.path.join(INPUT_DIR, base_sku + ext)
        if os.path.isfile(p):
            with Image.open(p) as im:
                w, h = im.size
            return "LANDSCAPE" if w > h else "PORTRAIT"
    return "PORTRAIT"   # fallback

def _n(frame, orient):
    c = COUNTS[frame]
    return c[orient] if isinstance(c, dict) else c

# def _info_number(frame, orient, market):
#     """Return the __N image number of this market's infographic, or None."""
#     country = MARKET_INFO.get(market)
#     if country is None:
#         return None
#     order = INFO_ORDER_FRAMED if frame in ("Black Framed", "Oak Framed") else INFO_ORDER_UNFRAMED
#     if country not in order:
#         return None
#     mocks = _n(frame, orient)
#     return mocks + 1 + order.index(country)   # mockups first, then infographics

# NEW
def _mock_names(frame, orient):
    return MOCK_ARTBOARDS[frame][orient]

def _info_name(market):
    """Return the infographic artboard name for this market, or None."""
    name = MARKET_INFO.get(market)
    if name is None:
        return None
    return name.replace(" ", "_")

# def _child_images(base_sku, orient_folder, frame, market):
#     suffix = "_Landscape" if orient_folder == "LANDSCAPE" else ""
#     folder_map = {
#         "Unframed Print":  ("Unframed",               "AMZ_Unframed"),
#         "Black Framed":    ("Black Framed",           "AMZ_BlackFramed"),
#         "Oak Framed":      ("Oak Framed",             "AMZ_OakFramed"),
#         "Wrapped Canvas":  ("Gallery Wrapped Canvas", "AMZ_GalleryWrappedCanvas"),
#     }
#     folder, prefix = folder_map[frame]
#     prefix += suffix
#     n = _n(frame, orient_folder)
#     urls = [_url(base_sku, market, orient_folder, folder, f"{prefix}__main.jpg")]
#     urls += [_url(base_sku, market, orient_folder, folder, f"{prefix}__{i}.jpg") for i in range(1, n + 1)]
#     info_n = _info_number(frame, orient_folder, market)
#     if info_n is not None:
#         urls.append(_url(base_sku, market, orient_folder, folder, f"{prefix}__{info_n}.jpg"))
    # return urls

# NEW
def _child_images(base_sku, orient_folder, frame, market):
    suffix = "_Landscape" if orient_folder == "LANDSCAPE" else ""
    folder_map = {
        "Unframed Print":  ("Unframed",               "AMZ_Unframed"),
        "Black Framed":    ("Black Framed",           "AMZ_BlackFramed"),
        "Oak Framed":      ("Oak Framed",             "AMZ_OakFramed"),
        "Wrapped Canvas":  ("Gallery Wrapped Canvas", "AMZ_GalleryWrappedCanvas"),
    }
    folder, prefix = folder_map[frame]
    prefix += suffix
    urls = [_url(base_sku, orient_folder, folder, f"{prefix}__main.jpg")]
    urls += [_url(base_sku, orient_folder, folder, f"{prefix}__{n}.jpg")
             for n in _mock_names(frame, orient_folder)]
    info_name = _info_name(market)
    if info_name is not None:
        urls.append(_url(base_sku, orient_folder, folder, f"{prefix}__{info_name}.jpg"))
    return urls
# def _parent_images(base_sku, orient_folder, market):
#     suffix = "_Landscape" if orient_folder == "LANDSCAPE" else ""
#     black = "AMZ_BlackFramed" + suffix
#     oak   = "AMZ_OakFramed" + suffix
#     nb = _n("Black Framed", orient_folder)
#     no = _n("Oak Framed", orient_folder)
#     unframed_prefix = "AMZ_Unframed" + suffix
#     main = _url(base_sku, orient_folder, "Unframed", f"{unframed_prefix}__main.jpg")
#     others  = [_url(base_sku, market, orient_folder, "Black Framed", f"{black}__{i}.jpg") for i in range(1, nb + 1)]
#     others += [_url(base_sku, market, orient_folder, "Oak Framed",   f"{oak}__{i}.jpg")   for i in range(1, no + 1)]
#     info_n = _info_number("Black Framed", orient_folder, market)
#     if info_n is not None:
#         others.append(_url(base_sku, market, orient_folder, "Black Framed", f"{black}__{info_n}.jpg"))
#     return main, others[:8]

# NEW
def _parent_images(base_sku, orient_folder, market):
    suffix = "_Landscape" if orient_folder == "LANDSCAPE" else ""
    black = "AMZ_BlackFramed" + suffix
    oak   = "AMZ_OakFramed" + suffix
    unframed_prefix = "AMZ_Unframed" + suffix
    main = _url(base_sku, orient_folder, "Unframed", f"{unframed_prefix}__main.jpg")
    others  = [_url(base_sku, orient_folder, "Black Framed", f"{black}__{n}.jpg")
               for n in _mock_names("Black Framed", orient_folder)]
    others += [_url(base_sku, orient_folder, "Oak Framed", f"{oak}__{n}.jpg")
               for n in _mock_names("Oak Framed", orient_folder)]
    info_name = _info_name(market)
    if info_name is not None:
        others.append(_url(base_sku, orient_folder, "Black Framed", f"{black}__{info_name}.jpg"))
    return main, others[:8]


# ── Public API ───────────────────────────────────────────────────────────────

def get_products(market: str) -> list[dict]:
    """
    Scan Input/ and return one product per image, each with a parent
    and 16 auto-generated children (A-P = 4 sizes × 4 frames).

    SKU pattern:
        base    = AMAZON_0001       (image filename, no extension)
        parent  = AMAZON_0001US     (base + country code)
        child   = AMAZON_0001USA    (parent + letter A-P)
    """
    if market not in MARKETS:
        raise ValueError(f"Unknown market: {market}. Choose from {list(MARKETS)}")

    cfg           = MARKETS[market]
    country       = cfg["country_code"]
    sizes         = cfg["sizes"]

    products: list[dict] = []
    for base_sku in _scan_input_skus():
        orient_folder = _detect_orientation(base_sku)                       # per-image
        orientation   = "Portrait" if orient_folder == "PORTRAIT" else "Landscape"
        parent_sku    = f"{base_sku}-parent"
        main, others = _parent_images(base_sku, orient_folder, market)

        variations = []
        letter_idx = 0
        for size in sizes:           # outer = size (A-D = size 1, E-H = size 2, ...)
            for frame in FRAMES:     # inner = frame
                # letter = LETTERS[letter_idx]
                letter_idx += 1
                size_key = size.replace(" ", "")
                variations.append({
                    "sku":              f"{base_sku}-{size_key}-{FRAME_TYPE[frame]}",
                    "frame":            frame,                                   # English (internal)
                    "frame_localized":  cfg["finish_translations"][frame],       # for title + flat file
                    "size":             size,
                    "orientation":      orientation,
                    "color":            CONSTANTS["color"],
                    "price":            cfg["prices"][size][frame],
                    "list_price":       cfg["prices"][size][frame],
                    "qty":              CONSTANTS["quantity"],
                    "item_dims":        cfg["item_dims"][size],
                    "package":          cfg["package_info"][size],
                    "size_unit":        cfg["size_unit"],
                    "item_size_unit": cfg.get("item_size_unit", cfg["size_unit"]),
                    "weight_unit":      cfg["weight_unit"],
                    "is_framed":        "No" if frame == "Unframed Print" else "Yes",
                    "images":           _child_images(base_sku, orient_folder, frame, market),
                })

        products.append({
            "sku":             parent_sku,
            "base_sku":        base_sku,
            "brand":           BRAND,
            "variation_theme": CONSTANTS["variation_theme"],
            "main_image":      main,
            "other_images":    others,
            "variations":      variations,
        })

    return products


# Default PRODUCTS export (US) — keeps backwards compatibility with anything
# still importing PRODUCTS directly. Use get_products("UK") for UK, etc.
PRODUCTS = get_products("US") if os.path.isdir(INPUT_DIR) else []


if __name__ == "__main__":
    # Quick sanity check
    for market in MARKETS:
        prods = get_products(market)
        print(f"\n{market}: {len(prods)} product(s)")
        for p in prods:
            print(f"  {p['sku']}  ({len(p['variations'])} children)")
            for v in p["variations"][:4]:
                print(f"    {v['sku']:25}  {v['frame']:25}  {v['size']}  ${v['price']}")
            if len(p['variations']) > 4:
                print(f"    ... ({len(p['variations']) - 4} more)")