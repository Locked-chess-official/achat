# achat

A small tool that translates between normal text and "only-a text" — a string made
entirely of `a` characters.

It encodes any text into a sequence of `a`-words (separated by spaces), for example
`hello` becomes something like `aaaaaaa a a a ...`; decoding turns that run of `a`s
back into the original text.

## How it works

Encoding uses **adaptive Huffman coding (the FGK algorithm — Fall–Gallager–Knuth)**:

1. Split the text into a sequence of Unicode code points.
2. Use a dynamically maintained Huffman tree (`FGK`) to encode characters that have
   already been seen.
3. The first occurrence of a character outputs the path to the current NYT
   (not-yet-transmitted) node, followed by that character's **literal encoding**
   (a UTF-8-like segmentation: 1/2/3/4 bytes, chosen by code point size).
4. The result is a stream of bits; a header is prepended, and every 4 bits are packed
   into one run of consecutive `a`s.

### Data format

- **Header**: 3 bits of padding length + 21 bits of total character count.
- **Each token**: a run of consecutive `a`s; a run length of `n` represents the binary
  value `n - 1`, i.e. 4 bits.
- **Literal encoding** (first occurrence of a character):
  - `0` + 7 bits → code point < `0x80`
  - `10` + 11 bits → code point < `0x800`
  - `110` + 16 bits → code point < `0x10000`
  - `111` + 21 bits → code point ≤ `0x10FFFF`

## Installation

No third-party dependencies — pure standard library (Python 3 only).

## Usage

### As a command-line tool

Encode (normal text → only-a text):

```bash
python3 -m achat -e "hello world"
```

Decode (only-a text → normal text):

```bash
python3 -m achat -d aaaaa a a a aaaaaaa ...
```

### As a module

```python
import achat

encoded = achat.encode("你好, world! 😀")
print(encoded)          # a string made of only 'a's

decoded = achat.decode(encoded)
assert decoded == "你好, world! 😀"
```

## API

### `encode(text: str) -> str`

Encode arbitrary text into an only-a string.

### `decode(s: str) -> str`

Decode an only-a string back into normal text. Raises `DecodeError` on failure.

### `huffman_bits(text: str)`

Returns `(bits, owner, count)`:

- `bits`: the full bit list (including the header).
- `owner`: which character each bit belongs to (for debugging/analysis).
- `count`: total number of characters.

### `to_segments(text: str)`

Returns `(segments, seg_owner, bit_count)` — the segmented `a`-runs plus each segment's
owning character.

### `bits_of(v: int, n: int) -> list[int]`

Expand integer `v` into an `n`-bit list (most significant bit first).

### `literal_bits(cp: int) -> list[int]`

Generate the literal-encoding bit list for a code point.

### `DecodeError`

Exception raised on decode failure.

## Error messages

Decoding invalid input raises `DecodeError`. Common cases:

| Scenario | Message |
| --- | --- |
| Empty input | `no content` |
| Contains a non-`a` character | `contains a non-'a' character: ... (only 'a' is accepted)` |
| A single `a`-run is too long | `one fragment of the 'a' is too long to be recognized (len ...)` |
| Incomplete content | `the only-a text is incomplete` |
| Invalid header | `the filled-in information is invalid. This is not a valid only-a text` |
| Bad tail padding (possibly edited) | `the tail filling anomaly, which means that the only-a text may have been edited` |
| Decoded invalid character (possibly edited) | `the result has invalid character, which means that the only-a text may have been edited` |
| Extra content at the end | `there is extra content at the end of the only-a text` |

## Limitations

- When decoding, each `a`-run is limited to a maximum length of 16 (a single token can
  contain at most 16 `a`s).
- Encoded output is a space-separated sequence of `a`-runs; the spaces between runs are
  required (decoding splits on them).
