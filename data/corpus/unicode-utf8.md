# Unicode and UTF-8

Unicode assigns a number, called a code point, to every character in nearly all writing systems. Code points are written in the form U+0041, which is the Latin capital letter A. An encoding defines how code points are turned into bytes.

## UTF-8

UTF-8 is a variable-length encoding that uses one to four bytes per code point. Code points from U+0000 to U+007F use a single byte identical to ASCII, so every ASCII file is also valid UTF-8. Characters such as é use two bytes, most Chinese, Japanese and Korean characters use three bytes, and emoji outside the Basic Multilingual Plane use four bytes. UTF-8 is the dominant encoding on the web and the default in most modern languages and tools.

## UTF-16

UTF-16 uses two or four bytes per code point. Characters beyond U+FFFF are represented by a surrogate pair of two 16-bit code units. JavaScript strings and the Windows API use UTF-16 internally, which is why the length of an emoji string in JavaScript can be 2 instead of 1.

## Byte order mark

A byte order mark (BOM) is the character U+FEFF placed at the start of a file. It is needed in UTF-16 to signal endianness, but is unnecessary in UTF-8 and can break tools that do not expect it.

## Normalization

Some characters can be written in more than one way: é can be a single precomposed code point or the letter e followed by a combining acute accent. Unicode normalization forms such as NFC and NFD convert text to a consistent representation so that string comparison and searching behave correctly.

## Mojibake

Mojibake is garbled text that appears when bytes are decoded with the wrong encoding, for example reading UTF-8 bytes as Latin-1.
