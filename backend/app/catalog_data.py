"""The SAMPLE catalogue: 32 garments with printed designs, drawn by catalog_art.

Each entry: (category slug, name, garment type, print, description, price, details,
             [(variant name, swatch hex, palette)], fabric keys offered for re-texturing)

Printed garments offer no fabric swaps (the print *is* the design); plain ones keep the fabric options.
Sarees and lehengas are not included: a flat drawing cannot show their drape. Stores add real photos for those.
A sleeveless Nehru jacket was tried and dropped: the AI renders it with bare arms (it has no shirt to keep underneath).
"""
from __future__ import annotations

SAMPLE_COLLECTION = "Signature Prints"  # change this name to roll out a new sample set to existing stores

# palette keys: bg (ground), c1..c4 (motif colours), leaf, trim (collar/rib/borders), border_*, thread, button
P = dict

GARMENTS = [
    # ------------------------------------------------------------------ T-shirts
    ("t-shirts", "Garden Bloom Tee", "tee", "floral", "Soft cotton tee printed with an all-over garden bloom.", "1,199",
     {"Fit": "Regular", "Material": "Cotton jersey", "Print": "All-over floral"},
     [("Ivory", "#f1ebdf", P(bg="#f1ebdf", c1="#c8414f", c2="#e98b3a", c3="#f2cf5b", leaf="#4f7d5a", trim="#f1ebdf")),
      ("Midnight", "#1d2a44", P(bg="#1d2a44", c1="#e46a7a", c2="#f0b44c", c3="#f7e3a3", leaf="#4f8f6a", trim="#1d2a44"))], []),
    ("t-shirts", "Riviera Stripe Tee", "tee", "breton", "Breton-stripe crew neck in heavyweight jersey.", "1,099",
     {"Fit": "Relaxed", "Material": "Cotton jersey", "Print": "Breton stripe"},
     [("Navy / Ecru", "#f4efe4", P(bg="#f4efe4", c1="#1f2f55", trim="#1f2f55")),
      ("Red / White", "#f7f5f0", P(bg="#f7f5f0", c1="#b5262f", trim="#b5262f"))], []),
    ("t-shirts", "Palm Shade Tee", "tee", "tropical", "Washed tee with a tropical palm-leaf print.", "1,299",
     {"Fit": "Relaxed", "Material": "Cotton jersey", "Print": "Tropical leaf"},
     [("Sand", "#efe3cb", P(bg="#efe3cb", leaf="#2f6b4f", leaf2="#6a9a5b", c1="#e2574c", c3="#f2d16b", trim="#efe3cb")),
      ("Black", "#1c1c1e", P(bg="#1c1c1e", leaf="#2f7d5a", leaf2="#8fbf6a", c1="#f07a5a", c3="#f2d16b", trim="#1c1c1e"))], []),
    ("t-shirts", "Essential Crew Tee", "tee", "solid", "Plain cotton-jersey crew neck. Pick a fabric to try it in a print.", "899",
     {"Fit": "Regular", "Material": "100% cotton jersey"},
     [("White", "#f2f0ec", P(bg="#f2f0ec", trim="#f2f0ec")), ("Black", "#1d1d1f", P(bg="#1d1d1f", trim="#1d1d1f")),
      ("Olive", "#5d6a45", P(bg="#5d6a45", trim="#5d6a45"))], ["linen", "gingham", "floral"]),

    # ------------------------------------------------------------------ Shirts
    ("shirts", "Heritage Paisley Shirt", "shirt", "paisley", "Full-sleeve cotton shirt with a classic paisley print.", "2,699",
     {"Fit": "Regular", "Material": "Cotton poplin", "Print": "Paisley"},
     [("Cream / Maroon", "#f3ead8", P(bg="#f3ead8", c1="#9c2f3a", c2="#2c5d63", c3="#d39b3a")),
      ("Navy / Gold", "#1f2b47", P(bg="#1f2b47", c1="#c8963e", c2="#a8324a", c3="#e9d7a8"))], []),
    ("shirts", "Madras Check Shirt", "shirt", "madras", "Bright madras check in breathable cotton.", "2,399",
     {"Fit": "Regular", "Material": "Cotton madras", "Print": "Madras check"},
     [("Sunset", "#f1d9a6", P(bg="#f1d9a6", c1="#c8432f", c2="#2d5aa0", c3="#e59b2e", c4="#1e5e3c")),
      ("Ocean", "#d6e4ef", P(bg="#d6e4ef", c1="#2c4f8a", c2="#c8432f", c3="#4f8fb8", c4="#f2c14e"))], []),
    ("shirts", "Hawaiian Camp Shirt", "shirt_short", "tropical", "Short-sleeve camp-collar shirt with a hibiscus-and-palm print.", "2,199",
     {"Fit": "Relaxed", "Material": "Rayon", "Print": "Tropical"},
     [("Teal", "#1f5f63", P(bg="#1f5f63", leaf="#2d8a5f", leaf2="#9cc77a", c1="#f2785c", c3="#f6d36b")),
      ("Ecru", "#efe6d2", P(bg="#efe6d2", leaf="#2f6b4f", leaf2="#77a35f", c1="#d9434f", c3="#f2c94c"))], []),
    ("shirts", "Pinstripe Office Shirt", "shirt", "pinstripe", "Crisp formal shirt in a fine pinstripe.", "2,299",
     {"Fit": "Slim", "Material": "Cotton twill", "Print": "Pinstripe"},
     [("White / Blue", "#f6f6f3", P(bg="#f6f6f3", c1="#3a5ea8")), ("Sky / Navy", "#c9daf0", P(bg="#c9daf0", c1="#1f2f55"))], []),
    ("shirts", "Oxford Button-Down", "shirt", "solid", "Plain oxford shirt. Pick a fabric to try it in a check or print.", "2,499",
     {"Fit": "Tailored", "Material": "Oxford cotton"},
     [("White", "#f4f3ef", P(bg="#f4f3ef")), ("Sky Blue", "#a9c4e2", P(bg="#a9c4e2"))], ["linen", "gingham", "tartan", "floral"]),

    # ------------------------------------------------------------------ Trousers / jeans
    ("trousers", "Tailored Chinos", "trousers", "solid", "Flat-front chinos with a pressed crease.", "2,199",
     {"Fit": "Slim taper", "Material": "Stretch cotton twill"},
     [("Khaki", "#b9a27a", P(bg="#b9a27a")), ("Navy", "#26324f", P(bg="#26324f")), ("Stone", "#d8d0c0", P(bg="#d8d0c0"))], ["linen", "tartan"]),
    ("trousers", "Glen Check Trousers", "trousers", "glen", "Smart trousers in a subtle glen check.", "2,999",
     {"Fit": "Tailored", "Material": "Wool blend", "Print": "Glen check"},
     [("Grey", "#8d8f94", P(bg="#8d8f94", c1="#4a4c52", c2="#8b3a3a")), ("Brown", "#8a7058", P(bg="#8a7058", c1="#4b3a2c", c2="#3d5a80"))], []),
    ("jeans", "Straight Jeans", "jeans", "denim", "Five-pocket straight-leg jeans with a faded wash.", "2,799",
     {"Fit": "Straight", "Material": "Denim"},
     [("Indigo", "#2c3f66", P(bg="#2c3f66", thread="#d39b3a")), ("Light Wash", "#7f9cc2", P(bg="#7f9cc2", thread="#d39b3a"))], ["denim"]),
    ("jeans", "Black Slim Jeans", "jeans", "denim", "Slim jeans in washed black denim.", "2,999",
     {"Fit": "Slim", "Material": "Stretch denim"},
     [("Washed Black", "#2b2b30", P(bg="#2b2b30", thread="#8a8a90")), ("Grey", "#5d6068", P(bg="#5d6068", thread="#c9c9cc"))], []),

    # ------------------------------------------------------------------ Jackets / blazers / suits
    ("jackets", "Chikan Bomber Jacket", "bomber", "chikan", "Bomber jacket with tone-on-tone chikankari-style embroidery.", "4,499",
     {"Fit": "Regular", "Material": "Cotton blend", "Print": "Embroidered vine"},
     [("Navy", "#22304f", P(bg="#22304f", trim="#c9a24a")), ("Olive", "#4e5a3a", P(bg="#4e5a3a", trim="#2b2b2b"))], []),
    ("jackets", "Ikat Bomber Jacket", "bomber", "ikat", "Statement bomber in a handwoven-look ikat.", "4,999",
     {"Fit": "Regular", "Material": "Cotton ikat", "Print": "Ikat"},
     [("Indigo", "#25365e", P(bg="#25365e", c1="#e9dfc9", c2="#c8432f", trim="#1b2440")),
      ("Rust", "#a3472d", P(bg="#a3472d", c1="#f1e3c6", c2="#2a3a5f", trim="#3a2a22"))], []),
    ("blazers", "Single-Breasted Blazer", "blazer", "solid", "Two-button blazer with notch lapels.", "6,999",
     {"Fit": "Tailored", "Material": "Wool blend"},
     [("Charcoal", "#3b3d42", P(bg="#3b3d42")), ("Camel", "#b08a5a", P(bg="#b08a5a"))], ["tartan", "linen"]),
    ("blazers", "Madras Summer Blazer", "blazer", "madras", "Unstructured cotton blazer in a muted madras check.", "7,499",
     {"Fit": "Relaxed", "Material": "Cotton madras", "Print": "Madras check"},
     [("Navy", "#2a3557", P(bg="#2a3557", c1="#5a6b9a", c2="#a33a3a", c3="#3e6b5a", c4="#d9b25a")),
      ("Olive", "#5d6145", P(bg="#5d6145", c1="#8a8b5f", c2="#a8563a", c3="#3e4f6b", c4="#e0c47a"))], []),
    ("suits", "Pinstripe Suit Jacket", "blazer", "pinstripe", "Suit jacket in a classic chalk pinstripe.", "9,999",
     {"Fit": "Tailored", "Material": "Wool", "Print": "Chalk stripe"},
     [("Navy", "#1f2a44", P(bg="#1f2a44", c1="#b9c0cf")), ("Charcoal", "#36383d", P(bg="#36383d", c1="#c9c9cc"))], []),

    # ------------------------------------------------------------------ Kurtas / sherwanis
    ("kurtas", "Jaipur Block-Print Kurta", "kurta", "block", "Hand-block-print style cotton kurta.", "1,999",
     {"Fit": "Straight", "Material": "Cotton", "Print": "Block print"},
     [("Ivory / Indigo", "#f1ebdf", P(bg="#f1ebdf", c1="#2a4a7f", c2="#b5372f", trim="#2a4a7f", border_bg="#2a4a7f", border_c1="#f1ebdf", border_c2="#b5372f")),
      ("Saffron / Maroon", "#e8a849", P(bg="#e8a849", c1="#7a1f2b", c2="#2d4a33", trim="#7a1f2b", border_bg="#7a1f2b", border_c1="#e8a849", border_c2="#f1ebdf"))], []),
    ("kurtas", "Ikat Weave Kurta", "kurta", "ikat", "Straight kurta in an ikat-style weave with a contrast placket.", "2,299",
     {"Fit": "Straight", "Material": "Cotton ikat", "Print": "Ikat"},
     [("Indigo", "#26385f", P(bg="#26385f", c1="#efe4cc", c2="#c8432f", trim="#efe4cc", border_print="ikat", border_bg="#efe4cc", border_c1="#26385f", border_c2="#c8432f")),
      ("Black / Red", "#1d1d20", P(bg="#1d1d20", c1="#d23a3a", c2="#f1e3c6", trim="#d23a3a", border_print="ikat", border_bg="#d23a3a", border_c1="#1d1d20", border_c2="#f1e3c6"))], []),
    ("kurtas", "Chikankari Kurta", "kurta", "chikan", "White-on-white chikankari-style embroidered kurta.", "2,799",
     {"Fit": "Straight", "Material": "Cotton mulmul", "Print": "Chikankari embroidery"},
     [("Mint", "#a9cdbb", P(bg="#a9cdbb", trim="#e9f1ec", border_print="chikan", border_bg="#a9cdbb")),
      ("Powder Blue", "#a7bfdc", P(bg="#a7bfdc", trim="#eef3fa", border_print="chikan", border_bg="#a7bfdc")),
      ("Blush", "#e7bfc0", P(bg="#e7bfc0", trim="#f8ecec", border_print="chikan", border_bg="#e7bfc0"))], []),
    ("kurtas", "Straight Kurta", "kurta", "solid", "Plain kurta with a mandarin collar. Pick a fabric to try it in a print.", "1,699",
     {"Fit": "Straight", "Material": "Cotton"},
     [("Ivory", "#efe8d8", P(bg="#efe8d8", trim="#efe8d8", border_print="solid", border_bg="#efe8d8")),
      ("Maroon", "#6e1f2b", P(bg="#6e1f2b", trim="#6e1f2b", border_print="solid", border_bg="#6e1f2b"))], ["linen", "floral", "brocade"]),
    ("sherwanis", "Royal Brocade Sherwani", "sherwani", "brocade", "Silk-brocade sherwani with a gold buti weave.", "14,999",
     {"Fit": "Tailored", "Material": "Silk brocade", "Print": "Zari buti"},
     [("Wine", "#5a1630", P(bg="#5a1630", c1="#d9b25a", trim="#d9b25a", border_print="brocade", border_bg="#d9b25a", border_c1="#5a1630")),
      ("Ivory", "#efe4cc", P(bg="#efe4cc", c1="#b88a3a", trim="#b88a3a", border_print="brocade", border_bg="#b88a3a", border_c1="#efe4cc"))], []),
    ("sherwanis", "Emerald Paisley Sherwani", "sherwani", "paisley", "Sherwani in a woven paisley with a zari border.", "12,999",
     {"Fit": "Tailored", "Material": "Jacquard", "Print": "Paisley"},
     [("Emerald", "#1f5a4a", P(bg="#1f5a4a", c1="#d4a94a", c2="#8a2a3a", c3="#efe0b8", trim="#d4a94a", border_print="brocade", border_bg="#d4a94a", border_c1="#1f5a4a")),
      ("Navy", "#1d2742", P(bg="#1d2742", c1="#c9a24a", c2="#7a1f2b", c3="#e9dcc0", trim="#c9a24a", border_print="brocade", border_bg="#c9a24a", border_c1="#1d2742"))], []),

    # ------------------------------------------------------------------ Kurtis
    ("kurtis", "Bandhani A-Line Kurti", "kurti", "bandhani", "Flared kurti in a tie-dye bandhani pattern.", "1,599",
     {"Fit": "A-line", "Material": "Cotton", "Print": "Bandhani"},
     [("Magenta", "#b0275e", P(bg="#b0275e", c1="#fbf1e6", c2="#f2c14e", border_print="bandhani", border_bg="#6e1840", border_c1="#f2c14e", border_c2="#fbf1e6")),
      ("Red", "#b3262e", P(bg="#b3262e", c1="#fbf1e6", c2="#f2c14e", border_print="bandhani", border_bg="#1f3f2c", border_c1="#f2c14e", border_c2="#fbf1e6"))], []),
    ("kurtis", "Floral Jaal Kurti", "kurti", "ditsy", "Everyday kurti in a small floral jaal print.", "1,399",
     {"Fit": "A-line", "Material": "Rayon", "Print": "Ditsy floral"},
     [("Mustard", "#e0b04a", P(bg="#e0b04a", c1="#9b2b3a", c2="#f6ecd8", c3="#2c4a3a", leaf="#2f5a45", border_print="block", border_bg="#9b2b3a", border_c1="#f6ecd8", border_c2="#e0b04a")),
      ("Teal", "#2b6a6c", P(bg="#2b6a6c", c1="#f2a0a8", c2="#f6ecd8", c3="#f2c14e", leaf="#9cc77a", border_print="block", border_bg="#f6ecd8", border_c1="#2b6a6c", border_c2="#d9434f"))], []),
    ("kurtis", "Anarkali Block Print", "anarkali", "block", "Floor-length anarkali with an empire waist and block print.", "3,299",
     {"Fit": "Flared", "Material": "Cotton", "Print": "Block print"},
     [("Indigo", "#26385f", P(bg="#26385f", c1="#efe4cc", c2="#e8a849", trim="#e8a849", border_print="brocade", border_bg="#e8a849", border_c1="#26385f")),
      ("Rose", "#e7b2b4", P(bg="#e7b2b4", c1="#7a1f2b", c2="#2d5a4a", trim="#7a1f2b", border_print="brocade", border_bg="#7a1f2b", border_c1="#e7b2b4"))], []),

    # ------------------------------------------------------------------ Dresses
    ("dresses", "Wildflower Midi Dress", "dress_flare", "floral", "Fit-and-flare midi with a painterly wildflower print.", "3,499",
     {"Fit": "Fit and flare", "Material": "Viscose crepe", "Print": "Floral"},
     [("Navy", "#1f2b47", P(bg="#1f2b47", c1="#e46a7a", c2="#f0b44c", c3="#fbe7b0", leaf="#5a9a6a", trim="#f0b44c")),
      ("Blush", "#efd2cf", P(bg="#efd2cf", c1="#b8324a", c2="#e9894a", c3="#f2cf5b", leaf="#4f7d5a", trim="#b8324a"))], []),
    ("dresses", "Polka Wrap Dress", "dress_wrap", "polka", "Long-sleeve wrap dress in a classic polka dot.", "3,299",
     {"Fit": "Wrap", "Material": "Georgette", "Print": "Polka dot"},
     [("Black / White", "#1c1c1e", P(bg="#1c1c1e", c1="#f4f1ea")), ("Red / White", "#b3262e", P(bg="#b3262e", c1="#f7f2ea"))], []),
    ("dresses", "Gingham Shirt Dress", "dress_shirt", "madras", "Belted shirt dress in a soft check.", "2,999",
     {"Fit": "Belted", "Material": "Cotton", "Print": "Check"},
     [("Sage", "#cfdcc6", P(bg="#cfdcc6", c1="#5a7d5a", c2="#2f4a3a", c3="#87a37f", c4="#f4f1ea", trim="#2f4a3a")),
      ("Blue", "#d3e0f0", P(bg="#d3e0f0", c1="#4a6fa8", c2="#2a3f6a", c3="#7f9cc2", c4="#f4f1ea", trim="#2a3f6a"))], []),
    ("dresses", "Geometric Sundress", "dress_sun", "geo", "Strappy cotton sundress in a bold geometric print.", "2,799",
     {"Fit": "Flared", "Material": "Cotton", "Print": "Geometric"},
     [("Terracotta", "#d0714a", P(bg="#f2e6d2", c1="#d0714a", c2="#2d4a5f", c3="#e9b949", line="#f7efe2")),
      ("Cobalt", "#2f55a4", P(bg="#f1eee6", c1="#2f55a4", c2="#e2574c", c3="#f2c14e", line="#f7f3ea"))], []),

    # ------------------------------------------------------------------ Other ethnic wear
    ("trousers", "Block-Print Palazzo", "palazzo", "block", "Wide-leg palazzo pants in a hand-block style print.", "1,499",
     {"Fit": "Wide leg", "Material": "Cotton", "Print": "Block print"},
     [("Ivory / Red", "#f1ebdf", P(bg="#f1ebdf", c1="#b5372f", c2="#2a4a7f", trim="#b5372f")),
      ("Indigo", "#26385f", P(bg="#26385f", c1="#efe4cc", c2="#e8a849", trim="#efe4cc"))], []),
]
