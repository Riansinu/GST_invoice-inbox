"""GST state and territory codes used in GSTINs and place-of-supply fields."""

STATE_CODES: dict[str, str] = {
    "01": "Jammu and Kashmir",
    "02": "Himachal Pradesh",
    "03": "Punjab",
    "04": "Chandigarh",
    "05": "Uttarakhand",
    "06": "Haryana",
    "07": "Delhi",
    "08": "Rajasthan",
    "09": "Uttar Pradesh",
    "10": "Bihar",
    "11": "Sikkim",
    "12": "Arunachal Pradesh",
    "13": "Nagaland",
    "14": "Manipur",
    "15": "Mizoram",
    "16": "Tripura",
    "17": "Meghalaya",
    "18": "Assam",
    "19": "West Bengal",
    "20": "Jharkhand",
    "21": "Odisha",
    "22": "Chhattisgarh",
    "23": "Madhya Pradesh",
    "24": "Gujarat",
    "25": "Daman and Diu",
    "26": "Dadra and Nagar Haveli",
    "27": "Maharashtra",
    "28": "Andhra Pradesh (old code)",
    "29": "Karnataka",
    "30": "Goa",
    "31": "Lakshadweep",
    "32": "Kerala",
    "33": "Tamil Nadu",
    "34": "Puducherry",
    "35": "Andaman and Nicobar Islands",
    "36": "Telangana",
    "37": "Andhra Pradesh",
    "38": "Ladakh",
    "97": "Other Territory",
    "99": "Centre",
}


def state_name_for_code(code: str | None) -> str | None:
    """Look up a GST state or territory name by a whitespace-tolerant code."""
    if code is None:
        return None
    return STATE_CODES.get("".join(code.split()))


def state_code_for_name(name: str | None) -> str | None:
    """Look up a GST code by a case-insensitive, whitespace-normalized name."""
    if name is None:
        return None
    normalized = " ".join(name.split()).casefold()
    return next(
        (code for code, state_name in STATE_CODES.items()
         if " ".join(state_name.split()).casefold() == normalized),
        None,
    )
