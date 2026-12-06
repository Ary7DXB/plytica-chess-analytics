"""
The following module is responsible for reading Zstandard-compressed
PGN files and extracting chess game metadata using python-chess.
"""

from collections.abc import Iterator
import io
from pathlib import Path


# The following class reads and decompresses successive Zstandard frames.

class _FrameReader(io.RawIOBase):

    """Read successive Zstandard frames and detect incomplete final frames.

    Small compressed chunks keep decompression bounded. A decompression object
    exposes its end-of-frame flag, which a plain stream reader does not expose.
    """


    # The following constructor initialises a reader over the compressed file.

    def __init__(self, source, zstandard):

        """Initialise frame state.

        :param source: Open binary input stream (owned by the caller).
        :param zstandard: Imported zstandard module.
        """

        # Initialise the parent class.

        super().__init__()

        # Store the compressed input stream and decompression module.

        self._source = source
        self._zstd = zstandard

        # Initialise the decompression state and pending compressed data.

        self._decoder = None
        self._pending = b""

        # Initialise the buffer used to store decompressed data.

        self._buffer = memoryview(b"")

        # Track whether at least one complete Zstandard frame has been read.

        self._seen_frame = False


    # The following method declares support for reading.

    def readable(self) -> bool:

        """Return whether the stream supports reading.

        :return: True.
        """

        return True


    # The following method supplies decompressed bytes to the buffered reader.

    def readinto(self, target) -> int:

        """Read bytes while checking frame completion.

        :param target: Writable buffer.
        :return: Number of bytes copied, or zero at a verified end of file.
        :raises ValueError: If the input contains no frame or ends mid-frame.
        """

        # Return immediately if the target buffer cannot hold any data.

        if not len(target):
            return 0

        # Continue reading until decompressed data is available.

        while not len(self._buffer):

            # Use any remaining compressed data or read the next 4096 bytes.

            chunk = self._pending or self._source.read(4096)
            self._pending = b""

            # Check whether the end of the compressed file has been reached.

            if not chunk:

                # Reject empty files or files containing an incomplete frame.

                if self._decoder is not None or not self._seen_frame:
                    raise ValueError("Empty or truncated Zstandard frame.")

                return 0

            # Create a decompression object when starting a new frame.

            if self._decoder is None:
                self._decoder = self._zstd.ZstdDecompressor().decompressobj()

            # Decompress the current chunk of compressed data.

            output = self._decoder.decompress(chunk)

            # Check whether the current Zstandard frame has been completed.

            if self._decoder.eof:

                # Preserve compressed data belonging to the next frame.

                self._pending = self._decoder.unused_data

                # Reset the decoder and record the completed frame.

                self._decoder = None
                self._seen_frame = True

            # Make the decompressed data available through the buffer.

            self._buffer = memoryview(output)

        # Determine how many bytes can be copied into the target buffer.

        size = min(len(target), len(self._buffer))

        # Copy the decompressed bytes into the target buffer.

        target[:size] = self._buffer[:size]

        # Retain any remaining bytes for the next read operation.

        self._buffer = self._buffer[size:]

        return size


# The following function yields the metadata of each successive game.

def read_headers(path: str | Path) -> Iterator[dict[str, str]]:

    """Yield PGN headers from a Zstandard-compressed file in source order.

    :param path: Path to the compressed PGN file.
    :return: Iterator of header dictionaries.
    :raises OSError: If the input cannot be opened/read.
    :raises ValueError: If decompression or text decoding fails.
    """

    # Import the required libraries when the function is used.

    import chess.pgn
    import zstandard

    try:

        # Open the compressed PGN file in binary reading mode.

        with open(path, "rb") as source:

            # Decompress the binary data and convert it into readable text.

            with io.TextIOWrapper(io.BufferedReader(_FrameReader(source, zstandard)),
                                  encoding="utf-8-sig", errors="strict") as text:

                # Read the metadata of each game until the end of the file.

                while True:

                    # Header skimming avoids constructing the chess move tree.

                    headers = chess.pgn.read_headers(text)

                    # Stop reading when no further game headers are available.

                    if headers is None:
                        break

                    # The following validation rejects unrecognisable game records.
                    if not headers:
                        raise ValueError("No PGN headers found in the game record.")

                    # Yield the current game's metadata as a dictionary.

                    yield dict(headers)

    # Handle errors encountered when opening or reading the compressed file.

    except OSError as exc:
        raise OSError(f"Cannot read raw dataset {path}: {exc}") from exc

    # Handle invalid compressed data, incomplete frames or text decoding errors.
    
    except (zstandard.ZstdError, UnicodeError, ValueError) as exc:
        raise ValueError(f"Invalid compressed PGN dataset {path}: {exc}") from exc