"""edisearch.net: the one throttled GET."""

import unittest

from edisearch import net


class AsciiUrlTests(unittest.TestCase):
    def test_non_ascii_is_percent_encoded_and_the_rest_left_alone(self):
        self.assertEqual(net.ascii_url("https://x.org/a/Peña.pdf?q=1&r=b c"),
                         "https://x.org/a/Pe%C3%B1a.pdf?q=1&r=b%20c")
        plain = "https://journals.plos.org/plosone/article/file?id=10.1371/journal.pone.1&type=printable"
        self.assertEqual(net.ascii_url(plain), plain)
        self.assertEqual(net.ascii_url("https://x.org/a%20b.pdf"), "https://x.org/a%20b.pdf")
        self.assertTrue(net.ascii_url("https://münchen.de/x").isascii())


if __name__ == "__main__":
    unittest.main()
