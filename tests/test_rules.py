"""Unit tests for digihunter.rules (pure logic, no network)."""

import pytest

from digihunter.rules import (
    find_codes,
    find_near_misses,
    is_valid_code,
    scan_text,
)


class TestIsValidCode:
    @pytest.mark.parametrize("code", ["DKABC", "DKABCD", "dkabcd", "DkAbC", "DKWXYZ"])
    def test_valid(self, code):
        assert is_valid_code(code)

    @pytest.mark.parametrize(
        "code",
        [
            "DKAB",        # too short (4 chars)
            "DKABCDEF",    # too long (8 chars)
            "DK123",       # digits, strict mode
            "DK1234",      # digits, strict mode
            "DK#ABC",      # forbidden symbol
            "DKA+BC",      # forbidden symbol
            "DKA?BC",
            "DKA%BC",
            "XXABC",       # wrong prefix
            "",            # empty
        ],
    )
    def test_invalid_strict(self, code):
        assert not is_valid_code(code)

    def test_relaxed_allows_digits(self):
        assert is_valid_code("DK1234", relaxed=True)
        assert is_valid_code("DKA1B", relaxed=True)
        assert not is_valid_code("DK12", relaxed=True)     # too short
        assert not is_valid_code("DK#ABC", relaxed=True)   # symbols never ok


class TestFindCodes:
    def test_extracts_from_sentence(self):
        text = "use DKABCD today for a discount"
        assert find_codes(text) == ["DKABCD"]

    def test_multiple_codes(self):
        text = "DKABCDE and dk7xYz and DKQ"
        assert find_codes(text) == ["DKABCDE"]           # dk7xYz has a digit, DKQ too short

    def test_relaxed(self):
        text = "DK7X4Z here"
        assert find_codes(text, relaxed=True) == ["DK7X4Z"]

    def test_no_match_inside_longer_token(self):
        assert find_codes("XDKABCDE") == []
        assert find_codes("DKABCDEF") == []              # 8 letters -> no match

    def test_case_normalized(self):
        assert find_codes("x dkabcd y") == ["DKABCD"]

    def test_empty(self):
        assert find_codes("") == []
        assert find_codes(None) == []


class TestNearMisses:
    def test_symbol_code_is_near_miss(self):
        found = find_near_misses("promo DK#ABCD today")
        assert any(k == "DK#ABCD" for k, _ in found)
        assert any("symbols" in reason for _, reason in found)

    def test_valid_code_is_not_near_miss(self):
        assert find_near_misses("DKABCDE") == []

    def test_too_short(self):
        found = dict(find_near_misses("code DK12 end"))
        assert any("short" in r for r in found.values())


class TestScanText:
    def test_both(self):
        codes, near = scan_text("DKABCDE then DK#FFF")
        assert codes == ["DKABCDE"]
        assert any(k == "DK#FFF" for k, _ in near)
