from __future__ import annotations

import socket
import unittest

import main


class MainTests(unittest.TestCase):
    def test_find_available_port_skips_busy_port(self) -> None:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen(1)
            busy_port = listener.getsockname()[1]
            selected = main._find_available_port("127.0.0.1", busy_port, max_attempts=3)
            self.assertNotEqual(selected, busy_port)


if __name__ == "__main__":
    unittest.main()
