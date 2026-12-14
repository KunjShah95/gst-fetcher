import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
from validation import checksum_char, validate


def test_known_real_gstins_pass_checksum():
    assert validate("33AAACC1206D1ZN")["valid_checksum"] is True
    assert validate("27AAACR5055K1Z7")["valid_checksum"] is True


def test_typo_fails_checksum_before_any_network_call():
    v = validate("33AAACC1206D1ZM")  # last char changed N -> M
    assert v["valid_format"] is True
    assert v["valid_checksum"] is False
    assert v["decoded"] is None


def test_sandbox_gstin_is_allowed():
    v = validate("00AAAAA0000A1ZT")
    assert v["valid_checksum"] is True
    assert v["decoded"]["is_sandbox_test_gstin"] is True


def test_format_and_decoding():
    assert validate("123")["valid_format"] is False
    v = validate("33aaacc1206d1zn")  # case/space tolerant via normalize
    assert v["gstin"] == "33AAACC1206D1ZN"
    assert v["decoded"]["pan"] == "AAACC1206D"
    assert v["decoded"]["pan_holder_type"] == "Company"
    assert v["decoded"]["state_name"] == "Tamil Nadu"
    assert checksum_char("33AAACC1206D1Z") == "N"
