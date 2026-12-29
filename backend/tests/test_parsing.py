from datetime import date

from app.parsing import (
    format_german_money, iban_is_valid, make_german_iban,
    parse_german_date, parse_german_number,
)


def test_german_numbers():
    assert parse_german_number("1.234,56") == 1234.56
    assert parse_german_number("234,56") == 234.56
    assert parse_german_number("1.234") == 1234.0
    assert parse_german_number("19") == 19.0
    assert parse_german_number("-66,94 €") == -66.94
    assert parse_german_number("kein Betrag") is None


def test_format_german_money():
    assert format_german_money(1234.5) == "1.234,50 €"
    assert format_german_money(0.19) == "0,19 €"


def test_german_dates():
    assert parse_german_date("12.01.2026") == date(2026, 1, 12)
    assert parse_german_date("fällig am 3. März 2026") == date(2026, 3, 3)
    assert parse_german_date("32.13.2026") is None
    assert parse_german_date("kein Datum") is None


def test_iban_checksum():
    iban = make_german_iban("37040044", "532013000")
    assert iban_is_valid(iban)
    assert iban_is_valid("DE89 3704 0044 0532 0130 00")  # known-valid example
    broken = iban[:-1] + str((int(iban[-1]) + 1) % 10)
    assert not iban_is_valid(broken)
    assert not iban_is_valid("DE123")
    assert not iban_is_valid("")
