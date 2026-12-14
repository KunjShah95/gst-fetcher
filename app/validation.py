"""Offline GSTIN validation + decoding. No network, no credits spent."""
import re

CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
SANDBOX_GSTIN = "00AAAAA0000A1ZT"  # gstinapi.in free test GSTIN (provider special-cases it)

STATES = {
    "01": "Jammu & Kashmir", "02": "Himachal Pradesh", "03": "Punjab",
    "04": "Chandigarh", "05": "Uttarakhand", "06": "Haryana", "07": "Delhi",
    "08": "Rajasthan", "09": "Uttar Pradesh", "10": "Bihar", "11": "Sikkim",
    "12": "Arunachal Pradesh", "13": "Nagaland", "14": "Manipur",
    "15": "Mizoram", "16": "Tripura", "17": "Meghalaya", "18": "Assam",
    "19": "West Bengal", "20": "Jharkhand", "21": "Odisha",
    "22": "Chhattisgarh", "23": "Madhya Pradesh", "24": "Gujarat",
    "25": "Daman & Diu", "26": "Dadra & Nagar Haveli", "27": "Maharashtra",
    "28": "Andhra Pradesh (old code)", "29": "Karnataka", "30": "Goa",
    "31": "Lakshadweep", "32": "Kerala", "33": "Tamil Nadu",
    "34": "Puducherry", "35": "Andaman & Nicobar Islands", "36": "Telangana",
    "37": "Andhra Pradesh", "38": "Ladakh", "99": "Centre / Others",
}
PAN_TYPES = {
    "P": "Individual", "C": "Company", "F": "Firm / LLP", "A": "AOP",
    "T": "Trust", "B": "BOI", "L": "Local Authority",
    "J": "Artificial Juridical Person", "G": "Government", "H": "HUF",
}


def checksum_char(first14):
    # Mod-36 Luhn: weights 1,2,1,2... starting with 1 for the 1st character.
    # Verified against real GSTINs: 33AAACC1206D1ZN, 27AAACR5055K1Z7.
    total, factor = 0, 1
    for ch in first14:
        digit = factor * CHARS.index(ch)
        total += digit % 36 + digit // 36
        factor = 1 if factor == 2 else 2
    return CHARS[(36 - (total % 36)) % 36]


def normalize(raw):
    return re.sub(r"[^A-Za-z0-9]", "", raw or "").upper()


def validate(raw):
    gstin = normalize(raw)
    result = {"gstin": gstin, "valid_format": False, "valid_checksum": False,
              "errors": [], "decoded": None}
    if len(gstin) != 15:
        result["errors"].append("GSTIN must be 15 characters, got %d." % len(gstin))
        return result
    if not GSTIN_RE.match(gstin):
        result["errors"].append(
            "Format must be: 2-digit state + 10-char PAN + entity code + Z + check digit "
            "(e.g. 33AAACC1206D1ZN).")
        return result
    result["valid_format"] = True
    expected = checksum_char(gstin[:14])
    result["valid_checksum"] = gstin[14] == expected
    # Sandbox GSTIN is special-cased by the provider; its check char breaks the formula.
    if gstin == SANDBOX_GSTIN:
        result["valid_checksum"] = True
    if not result["valid_checksum"]:
        result["errors"].append(
            "Check-digit mismatch: last character should be '%s', got '%s'. This GSTIN has a typo - no API credit was spent." % (expected, gstin[14]))
        return result
    pan = gstin[2:12]
    result["decoded"] = {
        "state_code": gstin[:2],
        "state_name": STATES.get(gstin[:2], "Unknown / sandbox (00)"),
        "pan": pan,
        "pan_holder_type": PAN_TYPES.get(pan[3], "Unknown"),
        "entity_code": gstin[12],
        "is_sandbox_test_gstin": gstin == SANDBOX_GSTIN,
    }
    return result
