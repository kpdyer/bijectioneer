"""Exercise the public provider interface of the installed libfte release."""

import importlib.util
import os
import unittest

from bijectioneer import Regex
from bijectioneer.formats import FinitePrefix, card_number_syntax, get_format


def prefix(name: str, size: int) -> FinitePrefix[str]:
    return FinitePrefix(get_format(name, version=1), cardinality=size)


@unittest.skipUnless(importlib.util.find_spec("fte"), "requires the 'fte' extra")
class TestLibfte(unittest.TestCase):
    def test_authenticated_bytes_use_custom_regex_capacity(self) -> None:
        import fte

        key = os.urandom(32)
        with self.assertRaises(fte.FormatCapacityError):
            fte.FTE(output_format=Regex("[ab]{1,2}"), key=key)

        words = Regex("[a-z]{128}")
        cipher = fte.FTE(output_format=words, key=key)
        message = bytes(cipher.max_plaintext_bytes)
        text = cipher.encrypt(message)
        self.assertRegex(text, r"^[a-z]{128}$")
        self.assertEqual(cipher.decrypt(text), message)
        with self.assertRaises(fte.FormatCapacityError):
            cipher.encrypt(message + b"x")

    def test_authenticated_bytes_with_independent_providers(self) -> None:
        import fte

        for name in ("email_address", "cpp"):
            with self.subTest(format=name):
                key = os.urandom(32)
                sender: fte.FTE[bytes, str] = fte.FTE(
                    output_format=prefix(name, 2**512), key=key
                )
                receiver: fte.FTE[bytes, str] = fte.FTE(
                    output_format=prefix(name, 2**512), key=key
                )
                self.assertEqual(sender.max_plaintext_bytes, 35)
                for message in (b"", b"\x00hello", bytes(range(35))):
                    text = sender.encrypt(message)
                    self.assertIsInstance(text, str)
                    self.assertEqual(receiver.decrypt(text), message)
                with self.assertRaises(fte.FormatCapacityError):
                    sender.encrypt(bytes(36))
                with self.assertRaises(fte.InvalidCovertextError):
                    receiver.decrypt("")

    def test_card_output_cannot_hold_an_authenticated_frame(self) -> None:
        import fte

        for fmt in (card_number_syntax, get_format("card_number_syntax", version=1)):
            with self.subTest(format=fmt), self.assertRaises(fte.FormatCapacityError):
                fte.FTE(output_format=fmt, key=os.urandom(32))

    def test_ff1_catalog_boundaries(self) -> None:
        import fte

        for name in ("card_number_syntax", "cpp", "email_address"):
            with self.subTest(format=name):
                fmt = prefix(name, 1_000_000)
                cipher = fte.FTE(
                    input_format=fmt, output_format=fmt, cipher="ff1", key=os.urandom(16)
                )
                for index in (0, fmt.cardinality - 1):
                    value = fmt.unrank(index)
                    protected = cipher.encrypt(value, tweak=b"example")
                    self.assertEqual(cipher.decrypt(protected, tweak=b"example"), value)

    def test_ff1_known_answers_with_libfte_0_4(self) -> None:
        import fte

        # Fixtures generated with fte 0.4.0 and libffx 2.0.1. A same-process
        # round trip alone would miss changes to the prefix fingerprint.
        cards = prefix("card_number_syntax", 10**12)
        for output, tweak, expected in (
            (cards, b"cards.number", "4526776826132"),
            (prefix("email_address", 10**13), b"export-token", "bZ1l{@f.te"),
        ):
            with self.subTest(format=output.identity):
                cipher = fte.FTE(
                    input_format=cards, output_format=output,
                    cipher="ff1", key=bytes(range(16)),
                )
                self.assertEqual(cipher.encrypt("4111111111111", tweak=tweak), expected)
                self.assertEqual(cipher.decrypt(expected, tweak=tweak), "4111111111111")
